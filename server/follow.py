"""Visit-bound permissions, independent receipt checks and local SMS delivery."""

import hmac
import logging
import secrets
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import psycopg
from cryptography.fernet import InvalidToken
from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field

from . import calendar_service as cal
from . import time_check
from .db import IST, secret_file

HELPERS = {
    "kavya": ("HP-0001", "Kavya Rao", "काव्या राव"),
    "dev": ("HP-0002", "Dev Singh", "देव सिंह"),
}
GATE = "Gate 2"
RETRIES = 3


def stamp(dt):
    return dt.astimezone(IST).isoformat()


def destination(c, db, uid):
    account = c.execute(
        "SELECT lookup FROM people WHERE id=%s AND role='patient'", (uid,)
    ).fetchone()
    # Synthetic verified endpoints. The application never stores or contacts a real number.
    if account:
        for code, mask in (
            ("MV-1042", "•••• 4218"),
            ("MV-2086", "•••• 6852"),
            ("MV-3010", "•••• 1037"),
        ):
            if db.tag("id", code) == account["lookup"]:
                return mask
    return None


def helper_id(c, db, alias):
    if alias in HELPERS:
        row = c.execute(
            "SELECT id FROM people WHERE lookup=%s AND role='helper'",
            (db.tag("id", HELPERS[alias][0]),),
        ).fetchone()
        if row:
            return row["id"]


def details(c, db, uid, v, kind, lead=None, helper=None):
    start = datetime.fromisoformat(v["starts"])
    if kind == "pickup":
        if not helper_id(c, db, helper):
            return None
        due = start + timedelta(minutes=v["duration"])
        return {
            "helper": helper,
            "gate": GATE,
            "due": stamp(due),
            "expires": stamp(due + timedelta(minutes=30)),
        }
    target = destination(c, db, uid)
    if not target or not lead or not 1 <= lead <= 1440:
        return None
    due = start - timedelta(minutes=lead)
    if due <= cal.now():
        return None
    return {
        "channel": "SMS",
        "target": target,
        "lead": lead,
        "due": stamp(due),
        "expires": stamp(start),
    }


def expire(c):
    c.execute("""UPDATE followups SET state=CASE WHEN kind='pickup' THEN 'expired' ELSE 'superseded' END,
      finished=now() WHERE state IN ('active','scheduled') AND expires<=now()""")


def current(c, uid, vid, kind):
    return c.execute(
        "SELECT * FROM followups WHERE owner=%s AND visit=%s AND kind=%s ORDER BY consented DESC LIMIT 1",
        (uid, vid, kind),
    ).fetchone()


def locked_visit(c, db, uid, vid):
    row = c.execute(
        "SELECT * FROM visits WHERE id=%s AND owner=%s FOR UPDATE", (vid, uid)
    ).fetchone()
    if (
        row
        and row["state"] == "confirmed"
        and not time_check.pending_write(c, db, uid, vid)
    ):
        return cal.view(db, row)


def receipt(row):
    # Evidence of exactly what was approved. Preserve even after the grant changes state.
    return {
        k: str(row[k])
        for k in (
            "id",
            "owner",
            "visit",
            "revision",
            "kind",
            "recipient",
            "request_id",
            "task",
            "offer_version",
            "lang",
        )
    } | {k: stamp(row[k]) for k in ("starts", "due", "expires")}


def verified(c, db, row):
    saved = c.execute(
        "SELECT payload FROM follow_receipts WHERE id=%s", (row["id"],)
    ).fetchone()
    try:
        return bool(saved and db.unpack(saved["payload"]) == receipt(row))
    except (InvalidToken, ValueError, TypeError):
        return False


def status(c, db, uid, ref):
    row = c.execute(
        "SELECT * FROM followups WHERE id=%s AND owner=%s", (ref, uid)
    ).fetchone()
    if not row:
        return {"stage": "pending"}
    item = {
        "id": str(row["id"]),
        "topic": row["kind"],
        "visit_id": str(row["visit"]),
        "stage": "pending",
    }
    if not verified(c, db, row):
        return item
    item.update(
        stage=row["state"],
        due=stamp(row["due"]),
        starts=stamp(row["starts"]),
        expires=stamp(row["expires"]),
        receipt=str(row["id"])[:8].upper(),
    )
    if row["state"] in ("active", "scheduled") and row["expires"] <= cal.now():
        item["stage"] = "expired" if row["kind"] == "pickup" else "superseded"
    if row["kind"] == "pickup":
        alias = next(
            (a for a in HELPERS if helper_id(c, db, a) == row["recipient"]), None
        )
        item.update(helper=alias, gate=GATE)
        if item["stage"] == "active" and hasattr(db, "share_pass"):
            item["demoPin"] = db.share_pass(row["id"], alias)
    else:
        item.update(
            channel="SMS",
            target=destination(c, db, uid),
            lead=int((row["starts"] - row["due"]).total_seconds() / 60),
            simulated=row["simulated"],
            attempts=row["attempts"],
        )
        if row["state"] == "delivered":
            sms = c.execute(
                "SELECT message,delivered FROM reminder_inbox WHERE id=%s", (row["id"],)
            ).fetchone()
            if sms:
                item.update(
                    sms=db.unpack(sms["message"]), delivered_at=stamp(sms["delivered"])
                )
            else:
                item["stage"] = "pending"
    return item


def approve(c, db, uid, a, body, lang):
    """Called only after checking the exact turn, explicit consent and offer expiry."""
    v = a["visit"]
    kind = a["topic"]
    locked = locked_visit(c, db, uid, v["id"])
    if locked != v or (
        not a.get("remove") and datetime.fromisoformat(v["starts"]) <= cal.now()
    ):
        return None
    old = current(c, uid, v["id"], kind)
    if (str(old["id"]) if old else None) != a.get("prior") or (
        old and old["state"] != a.get("previous_state")
    ):
        return None
    if a.get("remove"):
        if (
            not old
            or old["state"] not in ("scheduled", "active")
            or old["expires"] <= cal.now()
        ):
            return None
        new = "revoked" if kind == "pickup" else "cancelled"
        ok = c.execute(
            "UPDATE followups SET state=%s,finished=now() WHERE id=%s AND owner=%s AND state=%s RETURNING id",
            (new, old["id"], uid, old["state"]),
        ).fetchone()
        if ok:
            db.audit(c, db.tag("actor", str(uid)), kind + "_" + new)
            return str(ok["id"])
        return None
    if old and old["state"] in ("scheduled", "active"):
        return None
    checked = details(c, db, uid, v, kind, a.get("lead"), a.get("helper"))
    if not checked or any(a.get(k) != val for k, val in checked.items()):
        return None
    recipient = helper_id(c, db, a.get("helper"))
    ref = uuid4()
    row = c.execute(
        """INSERT INTO followups(id,owner,visit,revision,starts,kind,recipient,due,expires,request_id,task,offer_version,lang,state)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT DO NOTHING RETURNING *""",
        (
            ref,
            uid,
            v["id"],
            v["revision"],
            v["starts"],
            kind,
            recipient,
            a["due"],
            a["expires"],
            body.request_id,
            body.task_id,
            body.version,
            lang,
            "active" if kind == "pickup" else "scheduled",
        ),
    ).fetchone()
    if not row:
        return None
    c.execute(
        "INSERT INTO follow_receipts VALUES (%s,%s)", (ref, db.pack(receipt(row)))
    )
    db.audit(c, db.tag("actor", str(uid)), kind + "_consented")
    return str(ref)


def lock_record(c, db, ref, kind):
    # Always lock the visit before the permission, just like the calendar trigger.
    found = c.execute(
        "SELECT visit,owner FROM followups WHERE id=%s AND kind=%s", (ref, kind)
    ).fetchone()
    if not found:
        return None
    v = locked_visit(c, db, found["owner"], found["visit"])
    row = c.execute("SELECT * FROM followups WHERE id=%s FOR UPDATE", (ref,)).fetchone()
    if (
        not v
        or not row
        or row["revision"] != v["revision"]
        or stamp(row["starts"]) != v["starts"]
        or row["expires"] <= cal.now()
    ):
        return None
    return row


def compose(row):
    start = row["starts"].astimezone(IST)
    day = start.strftime("%d/%m")
    clock = start.strftime("%I:%M %p").lstrip("0")
    return {
        "en": f"Medivo · Your appointment is on {day} at {clock} IST. Sign in for directions.",
        "hi": f"मेडिवो · आपकी मुलाकात {day} को {clock} IST पर है। रास्ते के लिए साइन इन करें।",
        "mix": f"Medivo · आपकी appointment {day} को {clock} IST पर है। Directions के लिए sign in करें।",
    }[row["lang"]]


def deliver(c, db, row):
    c.execute(
        """INSERT INTO reminder_inbox(id,message) VALUES(%s,%s)
        ON CONFLICT(id) DO NOTHING""",
        (row["id"], db.pack(compose(row))),
    )


def dispatch(db, ref, transport=deliver):
    with db.connect() as c:
        row = lock_record(c, db, ref, "reminder")
        now = cal.now()
        if (
            not row
            or row["state"] != "scheduled"
            or (not row["simulated"] and row["due"] > now)
            or (row["retry_at"] and row["retry_at"] > now)
        ):
            return False
        if not verified(c, db, row):
            return False
        try:
            with c.transaction():
                transport(c, db, row)
                if not c.execute(
                    "SELECT 1 FROM reminder_inbox WHERE id=%s", (ref,)
                ).fetchone():
                    raise OSError("No delivery receipt")
        except (OSError, psycopg.Error):
            tries = row["attempts"] + 1
            fail = tries >= RETRIES
            c.execute(
                """UPDATE followups SET attempts=%s,retry_at=%s,state=%s,finished=%s WHERE id=%s""",
                (
                    tries,
                    now + timedelta(seconds=2**tries),
                    "failed" if fail else "scheduled",
                    now if fail else None,
                    ref,
                ),
            )
            return False
        c.execute(
            "UPDATE followups SET state='delivered',finished=now(),attempts=attempts+1,retry_at=NULL WHERE id=%s",
            (ref,),
        )
        return True


def tick(db, transport=deliver):
    with db.connect() as c:
        expire(c)
        refs = c.execute("""SELECT id FROM followups WHERE state='scheduled' AND (due<=now() OR simulated)
            AND (retry_at IS NULL OR retry_at<=now()) ORDER BY due""").fetchall()
    return sum(dispatch(db, r["id"], transport) for r in refs)


def worker(db, stop):
    while not stop.is_set():
        try:
            tick(db)
        except (psycopg.Error, OSError, InvalidToken, ValueError):
            logging.getLogger("medivo.worker").warning(
                "Local reminder cycle interrupted. Retrying."
            )
        stop.wait(2)


class Redeem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    helper: str = Field(max_length=20)
    pin: str = Field(pattern=r"^[0-9]{8}$")


def install(app, db, patient, client, fail):
    pins = {
        a: secret_file(
            db.folder / f"helper-{a}-pin.txt",
            lambda: f"{secrets.randbelow(10**8):08}".encode(),
        )
        for a in HELPERS
    }

    @app.get("/api/follow")
    def list_mine(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            expire(c)
            ids = c.execute(
                "SELECT id FROM followups WHERE owner=%s ORDER BY consented DESC LIMIT 100",
                (p["id"],),
            ).fetchall()
            return [status(c, db, p["id"], x["id"]) for x in ids]

    if hasattr(db, "share_pass"):

        @app.post("/api/follow/{ref}/preview")
        def preview(ref: UUID, r: Request):
            with db.connect() as c:
                p = patient(c, r)
                if not p:
                    return fail(401, "signed_out")
                row = c.execute(
                    """UPDATE followups SET simulated=true WHERE id=%s AND owner=%s
                    AND kind='reminder' AND state='scheduled' AND NOT simulated AND expires>now()
                    RETURNING id""",
                    (ref, p["id"]),
                ).fetchone()
                if not row:
                    return fail(409, "changed")
                db.audit(c, p["lookup"], "simulated_delivery_due")
            dispatch(db, ref)
            return {"ok": True}

    @app.post("/api/pickup/redeem")
    def redeem(body: Redeem, r: Request):
        # Request-scoped helper authentication. There is no role switch, patient
        # session or data-bearing GET, even for a link scanner with the full URL.
        with db.connect() as c:
            if db.throttled(c, client(r), "helper_attempt", 20, "5 minutes"):
                return fail(429, "slow")
            pin = pins.get(body.helper)
            if pin and hasattr(db, "pass_pin"):
                pin = db.pass_pin(body.id, body.helper).encode()
            if not pin or not hmac.compare_digest(pin, body.pin.encode()):
                return fail(403, "unavailable")
            helper = helper_id(c, db, body.helper)
            row = lock_record(c, db, body.id, "pickup")
            if (
                not helper
                or not row
                or row["recipient"] != helper
                or row["state"] != "active"
                or not verified(c, db, row)
            ):
                return fail(403, "unavailable")
            ok = c.execute(
                """UPDATE followups SET state='used',finished=now()
                WHERE id=%s AND state='active' AND expires>clock_timestamp() RETURNING due""",
                (body.id,),
            ).fetchone()
            if not ok:
                return fail(403, "unavailable")
            db.audit(c, db.tag("actor", str(helper)), "pickup_used")
            return {"gate": GATE, "time": stamp(ok["due"])}
