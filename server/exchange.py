"""One clinic transaction boundary. No patient sees a pair ID, member list or peer decision."""

from datetime import datetime, timedelta
from uuid import uuid4

from . import calendar_service as cal
from . import catalog

WAIT = timedelta(minutes=20)
OFFER = timedelta(minutes=5)
LIVE = ("waiting", "offered", "accepted", "pending", "review")
FINISHED = ("closed", "expired", "verified", "review")


def log(c, db, event):
    # Clinic-only, reason codes without any contact information or patient references.
    db.audit(c, "exchange", "swap_" + event)


def find(c, uid, ref=None):
    if ref:
        return c.execute(
            "SELECT * FROM swap_requests WHERE id=%s AND owner=%s", (ref, uid)
        ).fetchone()
    return c.execute(
        "SELECT * FROM swap_requests WHERE owner=%s AND state=ANY(%s) ORDER BY joined DESC LIMIT 1",
        (uid, list(LIVE)),
    ).fetchone()


def close(c, db, row, why):
    status = "expired" if why == "expired" else "closed"
    if row["pair_id"]:
        if not c.execute(
            "UPDATE swap_pairs SET state='closed' WHERE id=%s AND state='open'",
            (row["pair_id"],),
        ).rowcount:
            return
        c.execute(
            """UPDATE swap_requests SET state=%s,approved=NULL,approval_id=NULL,decision_key=NULL WHERE pair_id=%s""",
            (status, row["pair_id"]),
        )
    else:
        c.execute(
            "UPDATE swap_requests SET state=%s WHERE id=%s AND state='waiting'",
            (status, row["id"]),
        )
    log(c, db, why)


def expire(c, db):
    for row in c.execute(
        """SELECT * FROM swap_requests WHERE state=ANY(%s) AND until_at<=%s ORDER BY id FOR UPDATE""",
        (["waiting", "offered", "accepted"], cal.now()),
    ).fetchall():
        close(c, db, row, "expired")


def visit_changed(c, db, uid, visit_id):
    # Ordinary rescheduling/cancellation has acquired the same calendar lock.
    row = find(c, uid)
    if (
        row
        and str(row["visit"]) == str(visit_id)
        and row["state"] in ("waiting", "offered", "accepted")
    ):
        close(c, db, row, "visit_changed")


def current(c, db, uid, pref, policy):
    """Check the owner's record against the encrypted snapshot and staff-set flags."""
    if not policy["exchanges_enabled"]:
        return "disabled"
    if not policy["atomic_exchange"]:
        return "not_atomic"
    old = pref["old"]
    v = c.execute(
        "SELECT * FROM visits WHERE owner=%s AND id=%s FOR UPDATE", (uid, old["id"])
    ).fetchone()
    if not v or v["state"] != "confirmed" or v["starts"] <= cal.now():
        return "inactive"
    if v["waitlisted"]:
        return "waitlist"
    if v["priority"] != "routine":
        return "priority"
    if cal.view(db, v) != old:
        return "revision"
    try:
        rows = catalog.directory(c, old["service"], None)
        if not rows or rows[0]["revision"] != pref["source"]:
            return "directory"
    except catalog.SourceProblem:
        return "directory"
    return None


def accepts(pref, visits, slot, delay):
    old = pref["old"]
    if old["starts"][:10] != slot["starts"][:10] or old["starts"] == slot["starts"]:
        return False
    t = slot["starts"][11:16]
    if not pref["low"] <= t <= pref["high"]:
        return False
    if not cal.available_for_patient(slot, visits, old, delay):
        return False
    if pref.get("travel"):
        limits = cal.travel_limits(pref["travel"], visits, old, delay)
        if cal.mins(t) < cal.mins(limits["earliest"]) or cal.margin(limits, slot) < 0:
            return False
    return True


def vacant(c, db, uid, pref, policy):
    old = pref["old"]
    f = {
        "intent": "swap",
        "service": old["service"],
        "date": old["starts"][:10],
        "provider": old["clinician"],
    }
    opts, _, _ = cal.choices(c, db, uid, f, old, policy)
    visits = cal.future(c, db, uid)
    return next(
        (v for v in opts if accepts(pref, visits, v, policy["delay_minutes"])), None
    )


def compatible(c, db, owners, prefs, policy):
    a, b = [p["old"] for p in prefs]
    if owners[0] == owners[1]:
        return "same_owner"
    for field in ("clinician", "service", "duration", "room"):
        if a[field] != b[field]:
            return field
    for i, p in enumerate(prefs):
        if not accepts(
            p,
            cal.future(c, db, owners[i]),
            prefs[1 - i]["old"],
            policy["delay_minutes"],
        ):
            return "window"
    return None


def match(c, db, incoming, policy):
    # FIFO for eligible requests only. The random request ID breaks identical clock ticks.
    pref = db.unpack(incoming["preference"])
    for candidate in c.execute(
        """SELECT * FROM swap_requests WHERE state='waiting' AND owner<>%s
       AND until_at>%s ORDER BY joined,id FOR UPDATE""",
        (incoming["owner"], cal.now()),
    ).fetchall():
        other = db.unpack(candidate["preference"])
        problem = current(c, db, candidate["owner"], other, policy)
        if problem:
            close(c, db, candidate, problem)
            continue
        problem = compatible(
            c, db, [incoming["owner"], candidate["owner"]], [pref, other], policy
        )
        if problem:
            log(c, db, problem)
            continue
        if vacant(c, db, candidate["owner"], other, policy):
            close(c, db, candidate, "vacancy")
            continue
        now = cal.now()
        expiry = min(
            now + OFFER,
            incoming["until_at"],
            candidate["until_at"],
            *(datetime.fromisoformat(p["old"]["starts"]) for p in (pref, other)),
        )
        if now >= expiry:
            continue
        pair = c.execute(
            "INSERT INTO swap_pairs(created,expires,delay) VALUES (%s,%s,%s) RETURNING id",
            (now, expiry, policy["delay_minutes"]),
        ).fetchone()["id"]
        for row, source in [(incoming, other), (candidate, pref)]:
            # Only the time crosses the privacy boundary. Never copy a clinician note, ID or reason.
            c.execute(
                """UPDATE swap_requests SET state='offered', pair_id=%s,decision_key=%s,
             until_at=%s,receipt=%s WHERE id=%s AND state='waiting'""",
                (
                    pair,
                    uuid4(),
                    expiry,
                    db.pack({"starts": source["old"]["starts"]}),
                    row["id"],
                ),
            )
        log(c, db, "offered")
        return


def join(c, db, uid, pref, policy):
    problem = current(c, db, uid, pref, policy)
    if problem:
        log(c, db, problem)
        return {"kind": "swap", "stage": "blocked"}
    opening = vacant(c, db, uid, pref, policy)
    if opening:
        log(c, db, "vacancy")
        return {"kind": "swap", "stage": "vacancy", **pref, "opening": opening}
    now = cal.now()
    row = c.execute(
        """INSERT INTO swap_requests (owner,visit,preference,joined,until_at,state)
        VALUES (%s,%s,%s,%s,%s,'waiting') RETURNING *""",
        (
            uid,
            pref["old"]["id"],
            db.pack(pref),
            now,
            min(now + WAIT, datetime.fromisoformat(pref["old"]["starts"])),
        ),
    ).fetchone()
    log(c, db, "opted_in")
    match(c, db, row, policy)
    return {"kind": "swap", "ref": str(row["id"])}


def members(c, db, pair):
    rows = c.execute(
        "SELECT * FROM swap_requests WHERE pair_id=%s ORDER BY visit FOR UPDATE",
        (pair,),
    ).fetchall()
    return rows, [db.unpack(v["preference"]) for v in rows]


def validate(c, db, row, policy):
    pair = c.execute(
        "SELECT * FROM swap_pairs WHERE id=%s FOR UPDATE", (row["pair_id"],)
    ).fetchone()
    if not pair or pair["state"] != "open" or pair["expires"] <= cal.now():
        return "expired"
    if pair["delay"] != policy["delay_minutes"]:
        return "delay"
    rows, prefs = members(c, db, pair["id"])
    if len(rows) != 2:
        return "revision"
    for i, r in enumerate(rows):
        if (
            r["state"] not in ("offered", "accepted")
            or db.unpack(r["receipt"])["starts"] != prefs[1 - i]["old"]["starts"]
        ):
            return "revision"
        problem = current(c, db, r["owner"], prefs[i], policy)
        if problem:
            return problem
    problem = compatible(c, db, [r["owner"] for r in rows], prefs, policy)
    if problem:
        return problem
    if any(vacant(c, db, r["owner"], p, policy) for r, p in zip(rows, prefs)):
        return "vacancy"
    return None


class Rejected(Exception):
    pass


def retire(c, uid, old):
    previous = c.execute(
        """UPDATE visits SET state='rescheduled',revision=revision+1
       WHERE owner=%s AND id=%s AND revision=%s AND state='confirmed' AND priority='routine'
       AND NOT waitlisted RETURNING *""",
        (uid, old["id"], old["revision"]),
    ).fetchone()
    if not previous:
        raise Rejected()
    return previous


def commit_pair(c, db, rows, prefs):
    originals = [retire(c, r["owner"], p["old"]) for r, p in zip(rows, prefs)]
    for i, r in enumerate(rows):
        old = originals[i]
        # Retain original records with their original owners for history and audit.
        fresh = c.execute(
            """INSERT INTO visits(id,owner,starts,clinician,state,details)
           VALUES (gen_random_uuid(),%s,%s,%s,'confirmed',%s) RETURNING *""",
            (r["owner"], originals[1 - i]["starts"], old["clinician"], old["details"]),
        ).fetchone()
        c.execute(
            "INSERT INTO history(owner,visit,event,happened) VALUES (%s,%s,'swapped',now())",
            (r["owner"], fresh["id"]),
        )
        c.execute(
            "UPDATE swap_requests SET state='pending',replacement=%s,decision_key=NULL,receipt=%s WHERE id=%s",
            (fresh["id"], db.pack(cal.view(db, fresh)), r["id"]),
        )
    c.execute(
        "UPDATE swap_pairs SET state='pending' WHERE id=%s", (rows[0]["pair_id"],)
    )
    log(c, db, "committed")


def consent(c, db, row, body, policy):
    if (
        row["state"] != "offered"
        or not body.swap_token
        or body.swap_token != row["decision_key"]
    ):
        return "required"
    problem = validate(c, db, row, policy)
    if problem:
        close(c, db, row, problem)
        return "revoked"
    stamp = cal.now()
    if stamp >= row["until_at"]:
        close(c, db, row, "expired")
        return "revoked"
    c.execute(
        "UPDATE swap_requests SET state='accepted',approved=%s,approval_id=%s WHERE id=%s",
        (stamp, body.request_id, row["id"]),
    )
    log(c, db, "approved")
    rows, prefs = members(c, db, row["pair_id"])
    if any(
        r["state"] != "accepted" or not r["approved"] or r["approved"] >= r["until_at"]
        for r in rows
    ):
        return "accepted"
    if policy["reject_exchange"]:
        close(c, db, row, "rejected")
        return "revoked"
    # A failed second write rolls back the first, including both history events.
    from psycopg import IntegrityError

    try:
        with c.transaction():
            commit_pair(c, db, rows, prefs)
    except (Rejected, IntegrityError):
        close(c, db, row, "rejected")
        return "revoked"
    return "accepted"


def verify(c, db, pair, *, staff_review=False):
    """Always called AFTER the saving transaction. Compare both old and new records."""
    policy = cal.settings(c)
    record = c.execute(
        "SELECT state FROM swap_pairs WHERE id=%s FOR UPDATE", (pair,)
    ).fetchone()
    if record["state"] != "pending" and not (
        staff_review and record["state"] == "review"
    ):
        return record["state"] == "verified"
    rows, prefs = members(c, db, pair)
    ok = len(rows) == 2 and policy["scenario"] != "mismatch"
    for i, r in enumerate(rows):
        old = prefs[i]["old"]
        expected = {
            **old,
            "id": str(r["replacement"]),
            "revision": 1,
            "starts": prefs[1 - i]["old"]["starts"],
        }
        if (
            db.unpack(r["receipt"]) != expected
            or not r["approved"]
            or not r["approval_id"]
        ):
            ok = False
        for stamp in (
            expected,
            {**old, "state": "rescheduled", "revision": old["revision"] + 1},
        ):
            actual = c.execute(
                "SELECT * FROM visits WHERE owner=%s AND id=%s FOR UPDATE",
                (r["owner"], stamp["id"]),
            ).fetchone()
            if not actual or cal.view(db, actual) != stamp:
                ok = False
    status = "verified" if ok else "review"
    c.execute(
        "UPDATE swap_pairs SET state=%s,verified=%s WHERE id=%s",
        (status, cal.now() if ok else None, pair),
    )
    c.execute("UPDATE swap_requests SET state=%s WHERE pair_id=%s", (status, pair))
    if not ok and not staff_review:
        for r in rows:
            c.execute(
                """INSERT INTO review_cases(id,owner,reason,last_task)
             VALUES (gen_random_uuid(),%s,'exchange',%s) ON CONFLICT (owner,reason) WHERE seen IS NULL AND reason <> 'repeat_time' DO NOTHING""",
                (r["owner"], db.pack({"intent": "swap"})),
            )
    log(c, db, status)
    return ok


def project(c, db, uid, raw):
    """Render this patient's live offer, including on reload, retry, polling and playback."""
    if not raw.get("ref"):
        return raw
    policy = cal.settings(c)
    expire(c, db)
    row = find(c, uid, raw["ref"])
    if not row:
        return {"kind": "swap", "stage": "closed"}
    if row["state"] == "pending":
        verify(c, db, row["pair_id"])
        row = find(c, uid, row["id"])
    if row["state"] in ("offered", "accepted"):
        problem = validate(c, db, row, policy)
        if problem:
            close(c, db, row, problem)
            row = find(c, uid, row["id"])
    if row["state"] == "waiting":
        problem = current(c, db, uid, db.unpack(row["preference"]), policy)
        if problem:
            close(c, db, row, problem)
            row = find(c, uid, row["id"])
    status = row["state"]
    ans = {"kind": "swap", "stage": status}
    if status in ("expired", "closed", "review"):
        return ans
    pref = db.unpack(row["preference"])
    ans.update(pref)
    if status == "verified":
        receipt = db.unpack(row["receipt"])
        if receipt not in cal.future(c, db, uid):
            return {"kind": "swap", "stage": "obsolete"}
        ans["starts"] = receipt["starts"]
    else:
        ans["until"] = row["until_at"].isoformat()
        if row["decision_key"]:
            ans["token"] = str(row["decision_key"])
            ans["starts"] = db.unpack(row["receipt"])["starts"]
    if ans.get("starts") and pref.get("travel"):
        limits = cal.travel_limits(
            pref["travel"], cal.future(c, db, uid), pref["old"], policy["delay_minutes"]
        )
        ans["margin"] = cal.margin(
            limits, {"starts": ans["starts"], "duration": pref["old"]["duration"]}
        )
    return ans
