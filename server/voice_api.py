"""Patient-only intake and an independent demo staff worklist."""

import hmac
import secrets
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from . import calendar_service as cal
from . import exchange, follow_dialog, hospitals, recovery, speech, time_check
from .answers import message
from .db import secret_file
from .intake import INTENTS, REPLIES, safety

Locale = Literal["auto", "hi", "en", "mix"]


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(default="", max_length=400)
    mode: Locale = "auto"
    action: Literal[
        "send", "miss", "reset", "staff", "new", "resume", "begin", "repeat", "hospital"
    ] = "send"
    facility_id: str = Field(default="", max_length=80)
    opd_date: str = Field(default="", max_length=10)
    opd_time: str = Field(default="", max_length=5)
    request_id: UUID
    first_dictation: bool = False
    task_id: UUID | None = None
    version: int | None = Field(default=None, ge=1)
    visit_id: UUID | None = None
    check_id: UUID | None = None
    attempt: int | None = Field(default=None, ge=0)
    swap_token: UUID | None = None


class Playback(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: UUID | None = None
    version: int | None = Field(default=None, ge=1)
    reply: str
    swap_token: UUID | None = None
    swap_stage: str | None = None
    lang: Literal["hi", "en", "mix"]


def install(
    app: FastAPI,
    db,
    patient,
    key,
    client,
    cookie,
    fail,
    Unlock,
    *,
    rehearsal=False,
    simulator=True,
):
    staff_pin = secret_file(
        db.folder / "staff-pin.txt", lambda: f"{secrets.randbelow(10**8):08}".encode()
    )

    def staff(c, r):
        return c.execute(
            """SELECT s.staff FROM staff_sessions s JOIN people p ON p.id=s.staff
            WHERE s.digest=%s AND p.role='staff' AND s.expires>now()""",
            (key(r, "staff"),),
        ).fetchone()

    def output(c, owner, recheck=True):
        data = c.execute(
            """SELECT d.*,r.seen,r.claimed,r.resolved FROM intake d LEFT JOIN review_cases r
            ON d.handoff=r.id AND r.owner=d.owner WHERE d.owner=%s AND d.active
            AND d.updated>now()-interval '30 minutes'""",
            (owner,),
        ).fetchone()
        if not data:
            return None
        state = db.unpack(data["draft"])
        if data["handoff"]:
            state["queue"] = (
                "resolved"
                if data["resolved"]
                else "claimed"
                if data["claimed"]
                else "acknowledged"
                if data["seen"]
                else "waiting"
            )
        if data["answer"]:
            from .planner import Context, fresh

            answer = db.unpack(data["answer"])
            if answer.get("kind") == "hospitals":
                state["answer"] = hospitals.project(answer)
            elif answer.get("kind") == "follow":
                state["answer"] = follow_dialog.project(c, db, owner, answer)
            elif answer.get("kind") == "swap":
                state["answer"] = exchange.project(c, db, owner, answer)
            elif answer.get("kind") == "schedule":
                if answer["stage"] == "pending":
                    cal.verify(c, db, owner, answer)
                state["answer"] = answer
            elif answer.get("kind") == "time":
                state["answer"] = time_check.manual(c, db, owner, answer)
            elif recheck and not fresh(Context(c, db, owner), state, answer):
                state["reply"] = "stale"
            else:
                state["answer"] = answer
        view = state.get("answer", {})
        check = time_check.target(c, db, owner, view)
        if check:
            state["repeat"] = time_check.public(check)
            if (
                check["staff_case"]
                and c.execute(
                    "SELECT resolved FROM review_cases WHERE id=%s AND owner=%s",
                    (check["staff_case"], owner),
                ).fetchone()["resolved"]
            ):
                state["repeat"]["status"] = "resolved"
        if check or view.get("kind") == "time":
            state["message"] = time_check.words(
                state, message(state) if view["kind"] != "time" else ""
            )
        else:
            state["message"] = message(state)
        state["task_id"] = str(data["id"])
        state["version"] = data["version"]
        return state

    recovery.install(app, db, patient, key, cookie, fail, output, Turn)

    @app.get("/api/voice")
    def summary(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            return output(c, p["id"]) if p else fail(401, "signed_out")

    @app.get("/api/hospitals")
    def directory(r: Request):
        # Browsing never creates a conversation or replaces a pending booking.
        with db.connect() as c:
            if not patient(c, r):
                return fail(401, "signed_out")
        return {
            "catalog": hospitals.project({"ids": []})["catalog"],
            "online": [
                k
                for k, route in hospitals.portals.ROUTES.items()
                if route["kind"] not in ("enquiry", "call")
            ],
        }

    @app.get("/api/voice/exchange")
    def exchange_summary(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            row = exchange.find(c, p["id"])
            if not row:
                return None
            view = exchange.project(c, db, p["id"], {"ref": str(row["id"])})
            return {"stage": view["stage"]}

    @app.get("/api/voice/tasks")
    def tasks(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            rows = c.execute(
                """SELECT id,draft,version,updated,active FROM intake WHERE owner=%s
                AND updated>now()-interval '30 minutes' ORDER BY updated DESC LIMIT 30""",
                (p["id"],),
            )
            result = []
            for row in rows:
                fields = db.unpack(row["draft"])["fields"]
                result.append(
                    {
                        "id": str(row["id"]),
                        "intent": fields.get("intent"),
                        "service": fields.get("service"),
                        "active": row["active"],
                        "version": row["version"],
                        "updated": row["updated"],
                    }
                )
            return result

    @app.get("/api/voice/tasks/{task}/trace")
    def trace(r: Request, task: UUID):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            found = c.execute(
                """SELECT id,answer FROM intake WHERE id=%s AND owner=%s AND updated>now()-interval '30 minutes'""",
                (task, p["id"]),
            ).fetchone()
            if not found:
                return fail(404, "not_found")
            steps = c.execute(
                "SELECT version,events FROM task_steps WHERE task=%s ORDER BY version DESC LIMIT 20",
                (task,),
            ).fetchall()
            if found["answer"] and steps:
                raw = db.unpack(found["answer"])
                if raw.get("kind") == "follow" and raw.get("ref"):
                    phase = follow_dialog.project(c, db, p["id"], raw)["stage"]
                    event = "reminder_cancelled" if phase == "cancelled" else phase
                    steps[0]["events"].append(["verification", event])
                if raw.get("kind") == "swap" and raw.get("ref"):
                    status = exchange.project(c, db, p["id"], raw)["stage"]
                    steps[0]["events"].append(
                        [
                            "verification"
                            if status in ("verified", "review")
                            else "matching",
                            status,
                        ]
                    )
            return steps

    @app.post("/api/voice/turn")
    def converse(body: Turn, r: Request):
        return run_turn(body, lambda c: patient(c, r))

    def run_turn(body, resolve):
        """Both entry points must recheck their own credential under the patient lock."""
        with db.connect() as c:
            p = resolve(c)
            if not p:
                return fail(401, "signed_out")
            if db.throttled(c, p["lookup"], "intake_turn", 60, "1 minute"):
                return fail(429, "slow")
            uid = p["id"]
            recovery.lock(c, uid)
            if not resolve(c):
                return fail(401, "signed_out")
            c.execute("DELETE FROM intake WHERE updated<=now()-interval '30 minutes'")
            c.execute(
                "DELETE FROM review_cases WHERE seen < now()-interval '7 days' AND id NOT IN (SELECT handoff FROM intake WHERE handoff IS NOT NULL)"
            )
            row = c.execute(
                "SELECT * FROM intake WHERE owner=%s AND active FOR UPDATE", (uid,)
            ).fetchone()
            # An automatically submitted first question must never answer an
            # offer, including one opened in another tab during recognition.
            if body.first_dictation and (
                row
                or body.action != "send"
                or body.task_id
                or body.version
                or body.swap_token
                or body.check_id
                or body.visit_id
                or body.attempt is not None
            ):
                return fail(409, "changed")
            if body.facility_id and (
                body.action != "begin"
                or body.text != "hospitals"
                or body.facility_id not in hospitals.FACILITIES
            ):
                return fail(422, "invalid")
            if body.action == "begin" and (
                body.text
                not in (
                    "hospitals",
                    "book",
                    "cancel",
                    "reschedule",
                    "trip",
                    "swap",
                    "check",
                    "reminder",
                    "pickup",
                )
                or (
                    body.visit_id
                    and body.text
                    not in (
                        "cancel",
                        "reschedule",
                        "swap",
                        "check",
                        "reminder",
                        "pickup",
                    )
                )
            ):
                return fail(422, "invalid")
            if body.action == "resume":
                dest = c.execute(
                    "SELECT id FROM intake WHERE owner=%s AND id=%s FOR UPDATE",
                    (uid, body.task_id),
                ).fetchone()
                if not dest:
                    return fail(404, "not_found")
                c.execute(
                    "UPDATE intake SET active=false WHERE owner=%s AND active", (uid,)
                )
                c.execute(
                    "UPDATE intake SET active=true WHERE id=%s AND owner=%s",
                    (dest["id"], uid),
                )
                return output(c, uid)
            if body.task_id and (not row or row["id"] != body.task_id):
                return fail(409, "changed")
            if row and (
                row["last_turn"] == body.request_id
                or c.execute(
                    "SELECT 1 FROM task_steps WHERE task=%s AND request_id=%s",
                    (row["id"], body.request_id),
                ).fetchone()
            ):
                return output(c, uid)
            if body.version and (not row or body.version != row["version"]):
                return fail(409, "changed")
            if body.action == "new":
                c.execute(
                    "UPDATE intake SET active=false WHERE owner=%s AND active", (uid,)
                )
                return None
            from . import exchange_dialog

            if body.action == "reset":
                if row and row["answer"]:
                    old_answer = db.unpack(row["answer"])
                    if old_answer.get("kind") == "swap" and old_answer.get("ref"):
                        cal.settings(c)
                        existing = exchange.find(c, uid, old_answer["ref"])
                        if existing and existing["state"] in (
                            "waiting",
                            "offered",
                            "accepted",
                        ):
                            exchange.close(c, db, existing, "withdrawn")
                c.execute("DELETE FROM intake WHERE owner=%s AND active", (uid,))
                return None
            if (
                row
                and row["handoff"]
                and body.action != "begin"
                and not (
                    body.action == "send"
                    and exchange_dialog.requested(body.text)
                    and row["answer"]
                    and db.unpack(row["answer"]).get("stage") == "blocked"
                    and db.unpack(row["answer"]).get("trip")
                )
            ):
                return output(c, uid)
            if body.action == "send" and not body.text.strip():
                return fail(422, "invalid")
            previous = db.unpack(row["draft"]) if row else {}
            prior_answer = db.unpack(row["answer"]) if row and row["answer"] else {}
            from . import scheduling

            if (
                (
                    prior_answer.get("stage") in ("offer", "portal")
                    or prior_answer.get("kind") == "swap"
                    and body.swap_token is not None
                )
                and body.action == "send"
                and (body.version is None or not body.task_id)
            ):
                return fail(409, "changed")
            if c.execute(
                "SELECT 1 FROM appointment_changes WHERE owner=%s AND request_id=%s",
                (uid, body.request_id),
            ).fetchone():
                return fail(409, "changed")
            if body.swap_token and prior_answer.get("kind") != "swap":
                return fail(409, "changed")
            if body.action == "repeat":
                if not (
                    row
                    and body.task_id
                    and body.version
                    and body.check_id
                    and body.attempt is not None
                ):
                    return fail(409, "changed")
                # Time answers have their own route. They can never approve an offer or call a scheduling operation.
                cal.settings(c)
                current = output(c, uid)
                check = time_check.target(c, db, uid, current.get("answer", {}))
                if (
                    not check
                    or check["id"] != body.check_id
                    or check["attempts"] != body.attempt
                ):
                    return fail(409, "changed")
                if body.mode != "auto":
                    previous["lang"] = body.mode
                if not safety(body.text):
                    outcome = time_check.record(
                        c, db, uid, check, body, previous["fields"]["intent"]
                    )
                    if not outcome:
                        return fail(409, "changed")
                    events = [["verification", "verified"], ["repeat", outcome]]
                    if outcome == "review":
                        events.append(["staff", "waiting"])
                    recovery.step(
                        c, db, row, previous, prior_answer, events, body.request_id
                    )
                    return output(c, uid)
                # Clinical requests or requests for a human go to the existing safety branch.
                body = body.model_copy(update={"action": "send"})
            if body.action == "hospital" and (
                not body.task_id
                or not body.version
                or prior_answer.get("kind") != "hospitals"
            ):
                return fail(409, "changed")
            planned = hospitals.run(previous, prior_answer, body)
            if not planned and body.action == "begin" and body.text == "check":
                cal.settings(c)
                v = next(
                    (
                        v
                        for v in cal.future(c, db, uid)
                        if v["id"] == str(body.visit_id)
                    ),
                    None,
                )
                if not v or time_check.pending_write(c, db, uid, v["id"]):
                    return fail(409, "changed")
                state = {
                    "fields": {"intent": "check", "service": v["service"]},
                    "lang": "en" if body.mode == "auto" else body.mode,
                    "reply": "visit_time",
                    "misses": 0,
                }
                planned = (
                    {
                        "draft": state,
                        "answer": {"kind": "time", "stage": "current", "visit": v},
                        "events": [["visits", "verified"]],
                    },
                    True,
                )
            elif not planned:
                planned = follow_dialog.run(
                    c, db, uid, previous, prior_answer, body
                ) or time_check.start(c, db, uid, previous, prior_answer, body)
            try:
                planned = planned or exchange_dialog.begin_or_continue(
                    c, db, uid, previous, prior_answer, body
                )
            except exchange_dialog.Changed:
                return fail(409, "changed")
            if not planned:
                planned = scheduling.run(c, db, uid, previous, prior_answer, body)

            from .planner import run

            result, separate = planned or run(
                c,
                db,
                uid,
                previous,
                "staff" if body.action == "staff" else body.text,
                body.mode,
                body.action == "miss",
            )
            if separate and row:
                c.execute("UPDATE intake SET active=false WHERE id=%s", (row["id"],))
                row = None
            state = result["draft"]
            events = result["events"]
            reason = result.get("reason")
            handoff = None
            if reason:
                task = previous.get("fields", {}).get("intent")
                if reason in ("guide", "directory", "calendar", "travel"):
                    task = state["fields"]["intent"]
                last_task = (
                    db.pack({"intent": task})
                    if reason
                    in ("guide", "directory", "uncertain", "calendar", "travel")
                    and task in INTENTS
                    else None
                )
                handoff = c.execute(
                    """INSERT INTO review_cases(id,owner,reason,last_task)
                 VALUES (%s,%s,%s,%s) ON CONFLICT (owner,reason) WHERE seen IS NULL AND reason <> 'repeat_time'
                 DO UPDATE SET last_task=COALESCE(excluded.last_task,review_cases.last_task) RETURNING id""",
                    (uuid4(), uid, reason, last_task),
                ).fetchone()["id"]
                events.append(["staff", "waiting"])
                db.audit(c, p["lookup"], "review_requested")
            ident = row["id"] if row else uuid4()
            version = row["version"] + 1 if row else 1
            answer = result.get("answer")
            c.execute(
                """INSERT INTO intake(id,owner,draft,last_turn,handoff,version,answer)
               VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET
               draft=excluded.draft,last_turn=excluded.last_turn,handoff=excluded.handoff,
               version=excluded.version,answer=excluded.answer,updated=now()""",
                (
                    ident,
                    uid,
                    db.pack(state),
                    body.request_id,
                    handoff,
                    version,
                    db.pack(answer) if answer else None,
                ),
            )
            next_step = (
                "staff"
                if reason
                else "clarify"
                if state["reply"] not in ("ready", "lookup")
                else "draft"
                if not answer
                else "answered"
            )
            if not any(x[0] == "approval" for x in events):
                events.append(
                    [
                        "approval",
                        "required"
                        if answer
                        and answer.get("stage") in ("offer", "offered", "preferences")
                        else "not_required",
                    ]
                )
            if answer and answer.get("kind") in ("schedule", "swap", "follow"):
                next_step = answer["stage"]
            events.append(["checkpoint", next_step])
            c.execute(
                """INSERT INTO task_steps(task,version,request_id,checkpoint,events) VALUES (%s,%s,%s,%s,%s)""",
                (ident, version, body.request_id, db.pack(state), Jsonb(events)),
            )
            if answer and answer.get("stage") == "pending":
                # Persist the ledger and checkpoint atomically. Verify through a
                # separate read transaction, including on a retried request.
                c.commit()
                if not resolve(c):
                    return fail(401, "signed_out")
            return output(c, uid, False)

    if simulator:
        from . import phone

        phone.install(app, db, patient, key, fail, run_turn, Turn)

    @app.post("/api/voice/transcribe")
    async def listen(r: Request, mode: Locale = "auto"):
        if r.headers.get("content-type") != "audio/wav":
            return fail(415, "invalid_audio")

        def check():
            with db.connect() as c:
                p = patient(c, r)
                if not p:
                    return fail(401, "signed_out")
                if db.throttled(c, p["lookup"], "audio_input", 20, "1 minute"):
                    return fail(429, "slow")
                return p["id"]

        owner = await run_in_threadpool(check)
        if isinstance(owner, Response):
            return owner
        data = bytearray()
        async for block in r.stream():
            if len(data) + len(block) > 810000:
                return fail(413, "too_long")
            data.extend(block)
        try:
            result = await run_in_threadpool(speech.transcribe, data, mode)
        except speech.SpeechError as err:
            return fail(err.status, err.reason)
        finally:
            data.clear()
        after = await run_in_threadpool(check_session, r, owner)
        return result if after else fail(401, "signed_out")

    def check_session(r, owner):
        with db.connect() as c:
            p = patient(c, r)
            return p and p["id"] == owner

    @app.post("/api/voice/speak")
    def speak(body: Playback, r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            if db.throttled(c, p["lookup"], "audio_output", 50, "1 minute"):
                return fail(429, "slow")
            current = None
            if body.task_id:
                current = output(c, p["id"])
                if (
                    not current
                    or current["task_id"] != str(body.task_id)
                    or current["version"] != body.version
                    or current["lang"] != body.lang
                    or current["reply"] != body.reply
                    or current["reply"] == "swap"
                    and (
                        current["answer"].get("stage") != body.swap_stage
                        or current["answer"].get("token")
                        != (str(body.swap_token) if body.swap_token else None)
                    )
                ):
                    return fail(409, "changed")
        # Device playback follows the same session, version and swap guards
        # as server audio. Return only the current, server-authored response.
        if current and r.headers.get("accept") == "application/json":
            return JSONResponse({"message": current["message"]})
        if not current and body.reply not in REPLIES:
            return fail(422, "invalid")
        try:
            if current and (
                current.get("repeat")
                or body.reply not in REPLIES
                or current.get("queue") == "resolved"
            ):
                public = current.get("answer", {}).get("kind") in (
                    "guide",
                    "listing",
                    "choose_doctor",
                    "choose_service",
                    "unmatched",
                )
                render = speech.public_answer if public else speech.speak_answer
                wav = render(current["message"], body.lang)
            else:
                wav = speech.synthesize(body.reply, body.lang)
        except speech.SpeechError as err:
            return fail(err.status, err.reason)
        # Recheck after speech generation. Logout, an edit or a peer response can race synthesis.
        with db.connect() as c:
            live = patient(c, r)
            if not live or live["id"] != p["id"]:
                return fail(401, "signed_out")
            if current and current != output(c, p["id"]):
                return fail(409, "changed")
        return Response(wav, media_type="audio/wav")

    @app.post("/api/staff/unlock")
    def unlock_staff(body: Unlock, r: Request):
        with db.connect() as c:
            if db.throttled(c, client(r), "staff_attempt", 10, "5 minutes"):
                return fail(429, "slow")
            if not hmac.compare_digest(staff_pin, body.pin.encode()):
                return fail(403, "locked")
            token = secrets.token_urlsafe(32)
            c.execute(
                "DELETE FROM staff_sessions WHERE expires<=now() OR digest=%s",
                (key(r, "staff"),),
            )
            c.execute(
                """INSERT INTO staff_sessions SELECT %s,id,now()+interval '15 minutes'
                      FROM people WHERE lookup=%s AND role='staff'""",
                (db.tag("staff", token), db.tag("id", "ST-0001")),
            )
            response = JSONResponse({"ok": True})
            cookie(response, r, "staff", token, 900)
            return response

    @app.get("/api/staff/demo")
    def desk_tools(r: Request):
        with db.connect() as c:
            if not staff(c, r):
                return fail(401, "locked")
            jobs = c.execute("""SELECT f.id,f.due,p.profile FROM followups f
                JOIN people p ON p.id=f.owner WHERE f.kind='reminder' AND f.state='scheduled'
                AND NOT f.simulated AND f.expires>now() ORDER BY f.due LIMIT 25""").fetchall()
            mode = None
            if rehearsal:
                row = c.execute(
                    "SELECT scenario,delay_minutes FROM clinic_calendar"
                ).fetchone()
                mode = "delay" if row["delay_minutes"] else row["scenario"]
            return {
                "scenario": mode,
                "jobs": [
                    {
                        "ref": x["id"],
                        "due": x["due"],
                        "patient": db.unpack(x["profile"])["code"],
                    }
                    for x in jobs
                ],
            }

    @app.post("/api/staff/reminders/{ref}/advance")
    def advance_job(ref: UUID, r: Request):
        # Mark only one previously consented job due. Worker still rechecks
        # its receipt, appointment revision and expiry before delivering.
        with db.connect() as c:
            operator = staff(c, r)
            if not operator:
                return fail(401, "locked")
            row = c.execute(
                """UPDATE followups SET simulated=true WHERE id=%s AND kind='reminder'
                AND state='scheduled' AND NOT simulated AND expires>now() RETURNING id""",
                (ref,),
            ).fetchone()
            if not row:
                return fail(409, "changed")
            db.audit(
                c, db.tag("actor", str(operator["staff"])), "simulated_delivery_due"
            )
            return {"ok": True}

    if rehearsal:

        @app.post("/api/staff/scenario/{mode}")
        def rehearsal_mode(mode: Literal["normal", "lose", "delay"], r: Request):
            from .scenario import configure

            with db.connect() as c:
                operator = staff(c, r)
                if not operator:
                    return fail(401, "locked")
                configure(c, mode)
                db.audit(
                    c, db.tag("actor", str(operator["staff"])), "rehearsal_" + mode
                )
                return {"ok": True}

    @app.get("/api/staff")
    def list_cases(r: Request):
        with db.connect() as c:
            if not staff(c, r):
                return fail(401, "locked")
            rows = c.execute("""SELECT r.id,r.reason,r.requested,r.seen,r.claimed,r.resolved,r.last_task,p.profile FROM review_cases r
              JOIN people p ON p.id=r.owner WHERE seen IS NULL OR seen>now()-interval '7 days'
              ORDER BY (seen IS NULL) DESC,requested DESC""").fetchall()
            return [
                {
                    "case": v["id"],
                    "reason": v["reason"],
                    "requested": v["requested"],
                    "seen": v["seen"],
                    "claimed": v["claimed"],
                    "resolved": v["resolved"],
                    "patient": db.unpack(v["profile"])["code"],
                    **(
                        {"verified_time": db.unpack(v["last_task"])["confirmed_at"]}
                        if v["reason"] == "repeat_time"
                        else {}
                    ),
                    "last_task": INTENTS[db.unpack(v["last_task"])["intent"]]
                    if v["last_task"]
                    else None,
                }
                for v in rows
            ]

    @app.post("/api/staff/{case}/ack")
    def acknowledge(r: Request, case: UUID):
        with db.connect() as c:
            user = staff(c, r)
            if not user:
                return fail(401, "locked")
            result = c.execute(
                """UPDATE review_cases SET seen=COALESCE(seen,now()),staff=COALESCE(staff,%s)
                    WHERE id=%s RETURNING id""",
                (user["staff"], case),
            ).fetchone()
            if not result:
                return fail(404, "not_found")
            db.audit(c, db.tag("actor", str(user["staff"])), "review_seen")
            return {"ok": True}

    @app.post("/api/staff/{case}/claim")
    def claim(case: UUID, r: Request):
        with db.connect() as c:
            user = staff(c, r)
            if not user:
                return fail(401, "locked")
            row = c.execute(
                """UPDATE review_cases SET staff=%s,seen=COALESCE(seen,now()),claimed=COALESCE(claimed,now())
                WHERE id=%s AND resolved IS NULL AND reason NOT IN ('clinical','emergency')
                AND (staff IS NULL OR staff=%s) RETURNING id""",
                (user["staff"], case, user["staff"]),
            ).fetchone()
            if not row:
                return fail(409, "restricted")
            db.audit(c, db.tag("actor", str(user["staff"])), "review_claimed")
            return {"ok": True}

    @app.post("/api/staff/{case}/resolve")
    def resolve(case: UUID, r: Request):
        with db.connect() as c:
            user = staff(c, r)
            if not user:
                return fail(401, "locked")
            pending = c.execute(
                "SELECT owner,last_task FROM review_cases WHERE id=%s AND staff=%s AND claimed IS NOT NULL AND resolved IS NULL AND reason='save_check'",
                (case, user["staff"]),
            ).fetchone()
            if pending:
                op = db.unpack(pending["last_task"])["operation"]
                receipt = c.execute(
                    "SELECT receipt FROM appointment_changes WHERE operation=%s AND owner=%s",
                    (op, pending["owner"]),
                ).fetchone()
                if not receipt:
                    return fail(409, "restricted")
                check = {**db.unpack(receipt["receipt"]), "operation": op}
                cal.verify(c, db, pending["owner"], check)
                if check.get("stage") != "saved":
                    return fail(409, "restricted")
            # Staff can re-read a disputed result, never perform an exchange for a patient.
            disputed = c.execute(
                """SELECT owner,requested FROM review_cases WHERE id=%s AND staff=%s
                AND claimed IS NOT NULL AND resolved IS NULL AND reason='exchange'""",
                (case, user["staff"]),
            ).fetchone()
            if disputed:
                existing = c.execute(
                    """SELECT pair_id FROM swap_requests WHERE owner=%s
                    AND joined <= %s AND state IN ('verified','review') ORDER BY joined DESC LIMIT 1""",
                    (disputed["owner"], disputed["requested"]),
                ).fetchone()
                if not existing or not exchange.verify(
                    c, db, existing["pair_id"], staff_review=True
                ):
                    return fail(409, "restricted")
            row = c.execute(
                """UPDATE review_cases SET resolved=now()
                WHERE id=%s AND claimed IS NOT NULL AND staff=%s AND resolved IS NULL
                AND reason NOT IN ('clinical','emergency') RETURNING id""",
                (case, user["staff"]),
            ).fetchone()
            if not row:
                return fail(409, "restricted")
            db.audit(c, db.tag("actor", str(user["staff"])), "review_resolved")
            return {"ok": True}

    @app.post("/api/staff/lock")
    def lock_staff(r: Request):
        with db.connect() as c:
            c.execute("DELETE FROM staff_sessions WHERE digest=%s", (key(r, "staff"),))
        response = JSONResponse({"ok": True})
        cookie(response, r, "staff", "", 0)
        return response
