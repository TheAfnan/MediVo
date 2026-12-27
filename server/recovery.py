"""Recover a private call from its last committed turn. A return cookie never grants access."""

import secrets
from datetime import datetime
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb

from . import calendar_service as cal
from . import catalog, scheduling


def lock(c, uid):
    # A disconnect must observe the prior turn or precede it. No request replay.
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 6))", (str(uid),))


def step(c, db, row, state, answer, events, request_id):
    version = row["version"] + 1
    c.execute(
        """UPDATE intake SET version=%s,draft=%s,answer=%s,updated=now(),last_turn=%s WHERE id=%s""",
        (
            version,
            db.pack(state),
            db.pack(answer) if answer else None,
            request_id,
            row["id"],
        ),
    )
    c.execute(
        """INSERT INTO task_steps(task,version,request_id,checkpoint,events)
        VALUES(%s,%s,%s,%s,%s)""",
        (row["id"], version, request_id, db.pack(state), Jsonb(events)),
    )


def renew(c, db, uid, state, answer, Turn):
    policy = cal.settings(c)
    old = answer.get("old")
    if old and old not in cal.future(c, db, uid):
        return {"kind": "schedule", "stage": "changed"}
    f = state["fields"]
    try:
        entries = catalog.directory(c, f["service"], None)
        current = entries and entries[0]["revision"] == answer["source"]
    except catalog.SourceProblem:
        current = False
    if current and answer.get("slot"):
        options, trip, keep = cal.choices(c, db, uid, f, old, policy)
        current = answer["slot"] in options and trip == answer.get("trip") and not keep
    if current and datetime.fromisoformat(answer["until"]) > cal.now():
        return answer
    # Rebuild availability without sending any approval, even if the old slot is still open.
    body = Turn(text="check availability", mode=state["lang"], request_id=uuid4())
    result, _ = scheduling.run(c, db, uid, state, answer, body, refresh=True)
    state.update(result["draft"])
    return result["answer"]


def install(app, db, patient, key, cookie, fail, output, Turn):
    @app.post("/api/voice/disconnect")
    def disconnect(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            response = JSONResponse({"ok": True})
            if p:
                uid = p["id"]
                lock(c, uid)
                if patient(c, r):
                    task = c.execute(
                        "SELECT id FROM intake WHERE owner=%s AND active AND updated>now()-interval '30 minutes' FOR UPDATE",
                        (uid,),
                    ).fetchone()
                    if task:
                        token = secrets.token_urlsafe(32)
                        c.execute(
                            "DELETE FROM call_returns WHERE interrupted<now()-interval '30 minutes'"
                        )
                        c.execute(
                            "INSERT INTO call_returns(digest,owner,task) VALUES(%s,%s,%s)",
                            (db.tag("return", token), uid, task["id"]),
                        )
                        cookie(response, r, "return", token, 1800)
                        db.audit(c, p["lookup"], "call_interrupted")
            for kind in ("patient", "inbox"):
                c.execute("DELETE FROM sessions WHERE digest=%s", (key(r, kind),))
                cookie(response, r, kind, "", 0)
            c.execute("DELETE FROM challenges WHERE ticket=%s", (key(r, "challenge"),))
            cookie(response, r, "challenge", "", 0)
            return response

    @app.post("/api/voice/recover")
    def recover(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            uid = p["id"]
            lock(c, uid)
            if not patient(c, r):
                return fail(401, "signed_out")
            ticket = c.execute(
                """SELECT * FROM call_returns WHERE digest=%s AND owner=%s
              AND interrupted<%s AND interrupted>now()-interval '30 minutes' FOR UPDATE""",
                (key(r, "return"), uid, p["issued"]),
            ).fetchone()
            if not ticket:
                return None
            row = c.execute(
                """SELECT * FROM intake WHERE id=%s AND owner=%s AND active
              AND updated>now()-interval '30 minutes' FOR UPDATE""",
                (ticket["task"], uid),
            ).fetchone()
            if not row:
                return None
            if ticket["redeemed_by"]:
                return (
                    output(c, uid)
                    if ticket["redeemed_by"] == key(r, "patient")
                    else None
                )
            state = db.unpack(row["draft"])
            raw = db.unpack(row["answer"]) if row["answer"] else None
            events = [["identity", "verified"], ["recovery", "resumed"]]
            if raw and raw.get("stage") == "offer" and raw.get("kind") == "schedule":
                refreshed = renew(c, db, uid, state, raw, Turn)
                events.append(
                    ["availability", "checked" if refreshed == raw else "changed"]
                )
                raw = refreshed
                events.append(
                    ["approval", "required" if raw["stage"] == "offer" else "revoked"]
                )
            else:
                # Read the receipt and the current owner-specific record. Never replay the write.
                active = output(c, uid)
                view = active.get("answer", {})
                phase = view.get("stage")
                if phase in ("saved", "verified", "current"):
                    events.append(["verification", "verified"])
                elif phase in (
                    "pending",
                    "review",
                    "obsolete",
                    "expired",
                    "waiting",
                    "accepted",
                    "offered",
                    "closed",
                ):
                    events.append(["verification", phase])
                if phase == "pending" and view.get("kind") == "schedule":
                    c.execute(
                        """INSERT INTO review_cases(id,owner,reason,last_task)
                    VALUES(gen_random_uuid(),%s,'save_check',%s) ON CONFLICT (owner,reason) WHERE seen IS NULL AND reason <> 'repeat_time' DO NOTHING""",
                        (
                            uid,
                            db.pack(
                                {
                                    "intent": state["fields"]["intent"],
                                    "operation": view["operation"],
                                }
                            ),
                        ),
                    )
                    events.append(["staff", "waiting"])
            if raw and raw.get("stage") == "blocked" and not row["handoff"]:
                case = c.execute(
                    """INSERT INTO review_cases(id,owner,reason,last_task)
                 VALUES(gen_random_uuid(),%s,'calendar',%s) ON CONFLICT(owner,reason) WHERE seen IS NULL AND reason <> 'repeat_time'
                 DO UPDATE SET last_task=excluded.last_task RETURNING id""",
                    (uid, db.pack({"intent": state["fields"]["intent"]})),
                ).fetchone()
                c.execute(
                    "UPDATE intake SET handoff=%s WHERE id=%s", (case["id"], row["id"])
                )
                events.append(["staff", "waiting"])
            step(c, db, row, state, raw, events, uuid4())
            c.execute(
                "UPDATE call_returns SET redeemed_by=%s WHERE digest=%s",
                (key(r, "patient"), ticket["digest"]),
            )
            db.audit(c, p["lookup"], "call_resumed")
            return output(c, uid)
