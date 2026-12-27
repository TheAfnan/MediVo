"""Phase 7. Run against a disposable cluster only."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest

from server import calendar_service as cal
from server import follow
from tests.test_portal import A, B, client, login
from tests.test_recovery import drop, resume
from tests.test_scheduling import RIYA, answer, ask, check, turn

R = "Remind me one hour before my review"
P = "Give Kavya a pickup pass for my review"


def mine(p):
    r = p.get("/api/follow")
    assert r.is_success
    return r.json()


def allow(p, q, stage="scheduled"):
    d = turn(p, q)
    answer(d, "offer")
    return answer(turn(p, "confirm", d), stage)


def advance(p, ref, db):
    from tests.test_clinic import staff

    path = f"/api/staff/reminders/{ref}/advance"
    assert p.post(path, json={}).status_code == 401
    assert p.get("/api/staff/demo").status_code == 401
    assert p.post(f"/api/follow/{ref}/advance", json={}).status_code in (404, 405)
    return staff(p.app, db).post(path, json={})


def open_pass(app, db, ref, who="kavya", incorrect=False):
    pin = (db.folder / f"helper-{who}-pin.txt").read_text().strip()
    if incorrect:
        pin = ("0" if pin[0] != "0" else "1") + pin[1:]
    return client(app).post(
        "/api/pickup/redeem", json={"id": ref, "helper": who, "pin": pin}
    )


@pytest.mark.parametrize(
    "sms,grant", [(True, True), (True, False), (False, True), (False, False)]
)
def test_independent_consent(patient, inbox, sms, grant):
    login(patient, inbox, B)
    before = check(patient)
    d = turn(patient, "set a reminder and make a pickup pass")
    answer(d, "choose")
    for q, approval, result in [(R, sms, "scheduled"), (P, grant, "active")]:
        d = turn(patient, q, d)
        answer(d, "offer")
        d = turn(patient, "confirm" if approval else "no", d)
        answer(d, result if approval else "declined")
    assert {e["stage"] for e in mine(patient)} == ({"scheduled"} if sms else set()) | (
        {"active"} if grant else set()
    )
    assert check(patient) == before


@pytest.mark.parametrize(
    "mode,q,confirm,grant,who,stop,revoke",
    [
        (
            "en",
            "Remind me by text an hour before the review",
            "yes confirm",
            "Let my helper see the pickup time once",
            "Kavya",
            "Cancel my reminder",
            "Revoke my pickup pass",
        ),
        (
            "hi",
            "मुलाकात से एक घंटा पहले याद दिलाना",
            "हाँ कर दीजिए",
            "मेरे सहायक को लेने का समय दिखाना है",
            "काव्या राव",
            "संदेश भेजना बंद करें",
            "सहायक की अनुमति वापस ले लो",
        ),
        (
            "mix",
            "Review se ek ghanta pehle SMS reminder chahiye",
            "haan confirm kar do",
            "Helper ko pickup time bas ek baar dikhana",
            "Kavya ko",
            "reminder cancel kar do",
            "pickup pass hata do",
        ),
    ],
)
def test_three_languages(
    patient, db, app, inbox, mode, q, confirm, grant, who, stop, revoke
):
    login(patient, inbox, B)
    d = turn(patient, q)
    assert d["lang"] == mode
    a = answer(d, "offer")
    assert (
        a["due"][11:16] == "09:45" and a["channel"] == "SMS" and "••••" in a["target"]
    )
    d = turn(patient, confirm, d)
    assert d["lang"] == mode and answer(d, "scheduled")["receipt"]
    d = turn(patient, grant, d)
    assert d["lang"] == mode
    answer(d, "helper")
    d = turn(patient, who, d)
    a = answer(d, "offer")
    assert (
        a["gate"] == "Gate 2" and a["due"][11:16] == "11:15" and a["helper"] == "kavya"
    )
    d = turn(patient, confirm, d)
    ref = answer(d, "active")["id"]
    for text, state in [(stop, "cancelled"), (revoke, "revoked")]:
        d = turn(patient, text, d, mode=mode)
        assert answer(d, "offer")["remove"]
        d = turn(patient, confirm, d)
        answer(d, state)
    assert open_pass(app, db, ref).status_code == 403
    assert len(check(patient)) == 1 and not follow.tick(db)


def test_first_deliberate_view_only(patient, app, db, inbox):
    login(patient, inbox, B)
    ref = allow(patient, P, "active")["id"]
    h = client(app)
    assert h.get("/pickup#" + ref).is_success
    assert h.get("/api/pickup/redeem").status_code == 404
    assert h.get("/api/follow").status_code == 401
    for wrong in [
        open_pass(app, db, ref, "dev"),
        open_pass(app, db, ref, incorrect=True),
    ]:
        assert wrong.status_code == 403 and wrong.json() == {"error": "unavailable"}
    with ThreadPoolExecutor(max_workers=4) as pool:
        views = list(pool.map(lambda _: open_pass(app, db, ref), range(4)))
    assert sorted(x.status_code for x in views) == [200, 403, 403, 403]
    for x in views:
        if x.is_success:
            assert x.json() == {"gate": "Gate 2", "time": mine(patient)[0]["due"]}
            assert x.headers["cache-control"] == "no-store"
        else:
            assert x.json() == {"error": "unavailable"}
    assert open_pass(app, db, ref).status_code == 403
    assert answer(turn(patient, "revoke my pass"), "used")["id"] == ref


def test_clock_expires_pass(patient, app, db, inbox, monkeypatch):
    login(patient, inbox, B)
    a = allow(patient, P, "active")
    future = cal.now() + timedelta(days=7)
    monkeypatch.setattr(cal, "now", lambda: future)
    assert open_pass(app, db, a["id"]).status_code == 403
    assert mine(patient)[0]["stage"] == "expired"


def test_no_receipt_no_claim_or_delivery(patient, db, inbox, app):
    login(patient, inbox, B)
    r = allow(patient, R)
    g = allow(patient, P, "active")
    with db.connect() as c:
        c.execute("DELETE FROM follow_receipts")
    assert {x["stage"] for x in mine(patient)} == {"pending"}
    assert patient.get("/api/voice").json()["answer"]["stage"] == "pending"
    assert open_pass(app, db, g["id"]).status_code == 403
    assert advance(patient, r["id"], db).is_success
    assert not follow.tick(db)


@pytest.mark.parametrize(
    "edit", ["Cancel my review", "Move my review to tomorrow afternoon"]
)
def test_replaced_visit_disables_both(patient, app, db, inbox, edit):
    login(patient, inbox, B)
    r = allow(patient, R)
    g = allow(patient, P, "active")
    advance(patient, r["id"], db)
    d = turn(patient, edit)
    answer(d, "offer")
    answer(turn(patient, "confirm", d), "saved")
    assert {v["stage"] for v in mine(patient)} == {"superseded"}
    assert not follow.tick(db)
    assert open_pass(app, db, g["id"]).status_code == 403


def test_retries_and_duplicate_workers(patient, inbox, db):
    login(patient, inbox, B)
    r = allow(patient, R)
    assert not follow.tick(db)
    assert advance(patient, r["id"], db).is_success

    def offline(c, db, row):
        follow.deliver(c, db, row)
        raise OSError("outage after insert")

    assert not follow.tick(db, offline)
    assert (
        mine(patient)[0]["attempts"] == 1 and mine(patient)[0]["stage"] == "scheduled"
    )
    with db.connect() as c:
        assert c.execute("SELECT count(*) n FROM reminder_inbox").fetchone()["n"] == 0
        c.execute("UPDATE followups SET retry_at=now()")
    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sum(pool.map(lambda _: follow.tick(db), range(3))) == 1
    msg = mine(patient)[0]
    assert (
        msg["stage"] == "delivered" and "10:45" in msg["sms"] and msg["attempts"] == 2
    )
    assert not follow.tick(db) and not advance(patient, r["id"], db).is_success
    with db.connect() as c:
        assert c.execute("SELECT count(*) n FROM reminder_inbox").fetchone()["n"] == 1


def test_bounded_failure(patient, inbox, db):
    login(patient, inbox, B)
    r = allow(patient, R)
    advance(patient, r["id"], db)
    for _ in range(4):
        with db.connect() as c:
            c.execute("UPDATE followups SET retry_at=now()")
        assert not follow.tick(db, lambda *_: None)
    m = mine(patient)[0]
    assert m["stage"] == "failed" and m["attempts"] == 3 and "sms" not in m


def test_drop_after_consent_is_idempotent(patient, inbox, app, db):
    login(patient, inbox, B)
    d = turn(patient, R)
    req = str(uuid4())
    first = turn(patient, "confirm", d, request_id=req)
    assert turn(patient, "confirm", d, request_id=req) == first
    drop(patient)
    login(patient, inbox, B)
    assert answer(resume(patient), "scheduled")["id"] == first["answer"]["id"]
    assert len(mine(patient)) == 1
    other = client(app)
    login(other, inbox, A)
    assert mine(other) == []
    assert (
        other.post(
            "/api/staff/reminders/" + first["answer"]["id"] + "/advance", json={}
        ).status_code
        == 401
    )
    assert follow.tick(db) == 0


def test_ambiguous_time_stale_approval_and_owner(patient, inbox, db):
    login(patient, inbox, A)
    d = turn(patient, "set a reminder 30 minutes before")
    answer(d, "pick")
    d = turn(patient, "option 2", d)
    assert answer(d, "offer")["lead"] == 30
    assert ask(patient, "yes").status_code == 409
    d2 = turn(patient, "45 minutes before", d)
    assert answer(d2, "offer")["lead"] == 45
    assert ask(patient, "yes", d).status_code == 409
    with db.connect() as c:
        c.execute(
            "UPDATE visits SET revision=revision+1 WHERE id=%s",
            (d2["answer"]["visit"]["id"],),
        )
    answer(turn(patient, "yes", d2), "changed")
    assert not mine(patient)


@pytest.mark.parametrize(
    "text",
    [
        "0 minutes before",
        "5 hours after",
        "25 hours before",
        "-10 minutes",
        "30 minutes or 60 minutes",
    ],
)
def test_invalid_lead(patient, inbox, text):
    login(patient, inbox, B)
    d = turn(patient, "Set a reminder " + text)
    answer(d, "lead")
    turn(patient, "yes", d)
    assert not mine(patient)


def test_newly_booked_visit(patient, inbox):
    login(patient, inbox, RIYA)
    d = turn(patient, "Book an eye scan tomorrow morning")
    d = turn(patient, "confirm", d)
    v = answer(d, "saved")["slot"]
    d = turn(patient, "Remind me half an hour before", d)
    assert answer(d, "offer")["visit"]["id"] == v["id"]
    answer(turn(patient, "yes", d), "scheduled")


def test_clinical_overrides_permissions(patient, inbox):
    login(patient, inbox, A)
    d = turn(patient, "Send me a medication reminder and a pickup pass")
    assert d["queue"] == "waiting" and not mine(patient)


def test_swap_invalidates_previously_approved_options(patient, app, inbox, db):
    from tests.test_exchange import ready, say
    from tests.test_recovery import pair

    m, b = pair(patient, inbox, app)
    r = allow(m, R)
    g = allow(b, P, "active")
    d, e = ready((m, b))
    answer(say(m, "confirm", d), "accepted")
    assert mine(m)[0]["stage"] == "scheduled" and mine(b)[0]["stage"] == "active"
    answer(say(b, "confirm", e), "verified")
    assert mine(m)[0]["stage"] == mine(b)[0]["stage"] == "superseded"
    assert not advance(m, r["id"], db).is_success and not follow.tick(db)
    assert open_pass(app, db, g["id"]).status_code == 403


def test_invalidated_and_ambiguous_consent(patient, inbox, db):
    login(patient, inbox, B)
    a = turn(patient, P)
    d = turn(patient, "I'm not sure", a)
    assert answer(d, "offer")["helper"] == "kavya"
    assert not mine(patient)
    d = turn(patient, "Dev", d)
    assert answer(d, "offer")["helper"] == "dev"
    assert ask(patient, "confirm", a).status_code == 409
    d = turn(patient, "no", d)
    assert answer(d, "declined") and not mine(patient)
    assert not follow.tick(db)


def test_clock_without_simulation_and_pending_changes(patient, inbox, db):
    from datetime import datetime

    login(patient, inbox, B)
    with db.connect() as c:
        c.execute(
            "UPDATE visits SET starts=now()+interval '63 seconds' WHERE id=%s",
            (check(patient)[0]["id"],),
        )
    d = allow(patient, "Remind me one minute before my review")
    assert d["lead"] == 1
    due = datetime.fromisoformat(d["due"])
    from time import sleep

    wait = (due - cal.now()).total_seconds()
    if wait > 0:
        assert not follow.tick(db)
        sleep(max(0, (due - cal.now()).total_seconds() + 0.1))
    assert follow.tick(db) == 1
    msg = mine(patient)[0]
    assert msg["stage"] == "delivered" and not msg["simulated"]
    assert datetime.fromisoformat(msg["delivered_at"]) >= due


def test_fresh_process_resumes_queue():
    import subprocess
    import sys

    code = """
from server.db import Store, ROOT
from server import follow
from server.api import make_app
from tests.test_follow import R,allow,advance
from tests.test_portal import B,client,login
db=Store(ROOT/'.test-follow-restart')
if setup:
    db.setup(reset=True)
    app=make_app(db)
    p,op=client(app),client(app)
    assert op.post('/api/inbox/unlock',json={'pin':db.pin.decode()}).is_success
    login(p,op,B)
    job=allow(p,R)
    assert advance(p, job['id'], db).is_success
else:
    assert follow.tick(db)==1 and not follow.tick(db)
    with db.connect() as c:
        assert c.execute('SELECT count(*) n FROM reminder_inbox').fetchone()['n']==1
"""
    for setup in [True, False]:
        subprocess.run(
            [sys.executable, "-c", f"setup={setup}\n" + code], check=True, timeout=150
        )


def test_withdraw_after_visit_starts(patient, inbox, db, app, monkeypatch):
    from datetime import datetime

    login(patient, inbox, B)
    g = allow(patient, P, "active")
    during = datetime.fromisoformat(g["starts"]) + timedelta(minutes=32)
    monkeypatch.setattr(cal, "now", lambda: during)
    decision = turn(patient, "revoke pickup pass")
    assert answer(decision, "offer")["remove"]
    answer(turn(patient, "yes", decision), "revoked")
    assert open_pass(app, db, g["id"]).status_code == 403
    answer(turn(patient, "give Kavya a pickup pass"), "changed")


def test_negation_declines_without_grant(patient, inbox):
    login(patient, inbox, B)
    answer(turn(patient, "No reminder please"), "declined")
    answer(turn(patient, "Pickup pass nahi chahiye"), "declined")
    assert mine(patient) == []


def test_return_to_calendar_after_issuing_a_pass(patient, inbox):
    login(patient, inbox, B)
    allow(patient, P, "active")
    result = turn(patient, "When is my next appointment?")
    assert result["fields"]["intent"] == "status"
    assert mine(patient)[0]["stage"] == "active"


def test_reminder_cancellation_is_not_visit_cancellation(patient, inbox):
    from tests.test_scheduling import trace

    login(patient, inbox, B)
    allow(patient, R)
    d = turn(patient, "Cancel my reminder")
    d = turn(patient, "yes", d)
    answer(d, "cancelled")
    events = trace(patient, d)
    assert ["verification", "reminder_cancelled"] in events
    assert ["approval", "approved"] in events
    assert len(check(patient)) == 1
