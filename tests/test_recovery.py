"""Patient-level continuation and time repeat-back against the real calendar."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from uuid import uuid4

import pytest

from server import calendar_service as cal
from server.time_check import parse
from tests.test_clinic import staff
from tests.test_exchange import (
    AFTER,
    BEFORE,
    MORNING,
    NOON,
    answer,
    count,
    get,
    prepare,
    ready,
    say,
    times,
)
from tests.test_portal import A, B, client, login, send, wrong
from tests.test_scheduling import BUS, RIYA, ask, check, policy, turn


def drop(p):
    r = p.post("/api/voice/disconnect", json={})
    assert r.status_code == 200
    for path in ("me", "voice", "voice/tasks", "voice/exchange"):
        assert p.get("/api/" + path).status_code == 401
    assert p.post("/api/voice/recover", json={}).status_code == 401


def resume(p):
    r = p.post("/api/voice/recover", json={})
    assert r.is_success, r.text
    return r.json()


def back(p, op, person=A):
    login(p, op, person)
    return resume(p)


def repeat(p, d, text, **kw):
    return ask(
        p,
        text,
        d,
        action="repeat",
        check_id=d["repeat"]["id"],
        attempt=d["repeat"]["attempts"],
        **kw,
    )


def heard(p, d, text, status, **kw):
    r = repeat(p, d, text, **kw)
    assert r.is_success, r.text
    now = r.json()
    assert now["repeat"]["status"] == status, now
    return now


def pair(p, inbox, app):
    q = client(app)
    login(p, inbox, A)
    login(q, inbox, B)
    return p, q


@pytest.mark.parametrize(
    "text,t",
    [
        ("पौने ग्यारह", "10:45"),
        ("मेरी अपौइंटमेंट सुभा पने गारा बजे है", "10:45"),
        ("मेरी मलाकाद डॉपहर, सवा बाराबजे है", "12:15"),
        ("मेरी मुलाका दॉपर, स्वा बाराह बजे है", "12:15"),
        ("सुबह स्वा नौ बजे", "09:15"),
        ("शाम स्वा चार बजे", "16:15"),
        ("दॉपर स्वा बाराह", None),
        ("शाम स्वा बजे", None),
        ("दॉपर स्वा बाराह बजे या एक बजे", None),
        ("सवा बार,", None),
        ("सुभा पने", None),
        ("सुबह पने गारा या सवा बारह", None),
        ("सवा बारह", "12:15"),
        ("सुबह दस बजकर पैंतालीस मिनट", "10:45"),
        ("१०:४५ ए एम", "10:45"),
        ("subah paune gyarah", "10:45"),
        ("dopahar sawa baarah", "12:15"),
        ("सुबह साढ़े नौ", "09:30"),
        ("quarter to eleven in the morning", "10:45"),
        ("12:15 a.m.", "00:15"),
        ("12:15 pm", "12:15"),
        ("ten forty five A M", "10:45"),
        ("quarter past twelve", "12:15"),
        ("10.45 am", "10:45"),
        ("14:00", "14:00"),
        ("noon", "12:00"),
        ("raat 9 pm", "21:00"),
        ("raat ke paune gyarah", "22:45"),
        ("रात पौने ग्यारह", "22:45"),
        ("quarter to eleven at night", "22:45"),
        ("raat 12:15", "00:15"),
        ("सुबह पौने ग्यारह रात को", None),
        ("10:45", None),
        ("10:45 or 12:15", None),
        ("change it to 12:15 pm", None),
        ("morning", None),
        ("25:15", None),
        ("12:77 pm", None),
        ("10 am pm", None),
        ("yes", None),
        ("10:45 and 11:00", None),
    ],
)
def test_speech_time(text, t):
    assert parse(text, date.today()).get("time") == t


@pytest.mark.parametrize(
    "mode,old,right",
    [
        ("en", "a quarter past twelve", "a quarter to eleven"),
        ("hi", "सवा बारह", "पौने ग्यारह"),
        ("mix", "dopahar sawa barah", "subah paune gyarah"),
    ],
)
def test_r08_r09_lost_swap_response(patient, inbox, app, db, mode, old, right):
    a, b = pair(patient, inbox, app)
    x, y = ready((a, b))
    answer(say(b, "yes", y), "accepted")
    key = uuid4()
    accepted = say(a, "yes", x, mode=mode, request_id=str(key))
    answer(accepted, "verified")
    assert times((a, b)) == AFTER
    drop(a)
    code = send(a, inbox)
    assert a.post("/api/verify", json={"code": wrong(code)}).status_code == 400
    assert a.get("/api/me").status_code == 401
    assert (
        a.post("/api/voice/speak", json={"reply": "swap", "lang": mode}).status_code
        == 401
    )
    assert a.post("/api/voice/recover", json={}).status_code == 401
    assert a.post("/api/verify", json={"code": code}).is_success
    d = resume(a)
    assert answer(d, "verified")["starts"][11:16] == "10:45"
    assert d["lang"] == mode and resume(a) == d
    assert d["repeat"]["status"] == "ask"
    before = a.get("/api/me").json()["history"]
    first = heard(a, d, old, "correct")
    assert "10:45" in first["message"]
    final = heard(a, first, right, "matched")
    assert final["repeat"]["attempts"] == 2 and final["repeat"]["errors"] == 1
    assert count(db) == 1 and times((a, b)) == AFTER
    assert a.get("/api/me").json()["history"] == before
    assert get(b)["repeat"]["status"] == "ask"
    assert ["recovery", "resumed"] in [
        e
        for s in a.get("/api/voice/tasks/" + d["task_id"] + "/trace").json()
        for e in s["events"]
    ]


def test_c1_offers_and_stale_versions(patient, inbox, db, monkeypatch):
    login(patient, inbox, RIYA)
    d = turn(patient, "book an eye scan tomorrow morning")
    answer(d, "offer")
    drop(patient)
    fresh = back(patient, inbox, RIYA)
    assert answer(fresh, "offer")["slot"] == d["answer"]["slot"]
    assert fresh["version"] > d["version"]
    assert ask(patient, "yes", d).status_code == 409 and not check(patient)
    stamp = cal.now()
    monkeypatch.setattr(cal, "now", lambda: stamp + timedelta(minutes=7))
    drop(patient)
    refreshed = back(patient, inbox, RIYA)
    assert answer(refreshed, "offer")["notice"] == "expired"
    assert ask(patient, "yes", fresh).status_code == 409
    assert not check(patient)
    answer(turn(patient, "confirm", refreshed), "saved")
    assert len(check(patient)) == 1


def test_c1_wait_then_disconnect_after_first_yes(patient, app, inbox, db):
    a, b = pair(patient, inbox, app)
    answer(prepare(a, MORNING), "waiting")
    drop(a)
    answer(back(a, inbox), "waiting")
    second = prepare(b, NOON)
    answer(say(a, "confirm", get(a)), "accepted")
    drop(a)
    current = back(a, inbox)
    answer(current, "accepted")
    assert times((a, b)) == BEFORE and count(db) == 0
    drop(a)
    answer(say(b, "confirm", second), "verified")
    answer(back(a, inbox), "verified")
    assert times((a, b)) == AFTER and count(db) == 1


def test_c1_r09_other_account_and_older_cookie(patient, app, inbox):
    a, b = pair(patient, inbox, app)
    x = prepare(a, MORNING)
    old = client(app)
    login(old, inbox)
    token = a.cookies.get("mv_patient")
    drop(a)
    old.cookies.set("mv_return", a.cookies.get("mv_return"))
    assert resume(old) is None
    replay = client(app)
    replay.cookies.set("mv_patient", token)
    assert replay.get("/api/voice").status_code == 401
    assert back(a, inbox, B) is None
    assert (
        get(a) is None
        and a.get("/api/voice/tasks/" + x["task_id"] + "/trace").status_code == 404
    )
    assert b.get("/api/me").is_success


def saved(p, inbox):
    login(p, inbox, RIYA)
    d = turn(p, "book an eye scan tomorrow morning")
    return turn(p, "yes", d)


def test_c2_ambiguity_date_repeat_stale_edit(patient, inbox, db):
    d = saved(patient, inbox)
    stamp = answer(d, "saved")["slot"]["starts"]
    t = stamp[11:16]
    d = heard(patient, d, "change it to 12:15 pm", "clarify")
    d = heard(patient, d, t, "period")
    assert d["repeat"]["errors"] == 0
    drop(patient)
    d = back(patient, inbox, RIYA)
    assert d["repeat"]["status"] == "period"
    d = heard(patient, d, "AM", "matched")
    assert d["repeat"]["attempts"] == 3
    assert repeat(patient, d, "wrong").status_code == 409
    assert len(check(patient)) == 1
    changed = turn(patient, "move my scan to tomorrow afternoon")
    saved_new = turn(patient, "confirm", changed)
    assert repeat(patient, d, "9 am").status_code == 409
    assert saved_new["repeat"]["id"] != d["repeat"]["id"]
    latest = check(patient)[0]["starts"]
    heard(patient, saved_new, "today " + latest[11:16], "correct")
    assert check(patient)[0]["starts"] == latest


def test_c2_clinic_edit_on_open_prompt(patient, inbox, db):
    d = saved(patient, inbox)
    with db.connect() as c:
        c.execute(
            "UPDATE visits SET revision=revision+1 WHERE id=%s",
            (d["answer"]["slot"]["id"],),
        )
    assert repeat(patient, d, "9 am").status_code == 409
    assert answer(get(patient), "obsolete")
    assert "repeat" not in get(patient)


def test_r10_no_edit_one_case_after_second_miss(patient, inbox, app, db):
    login(patient, inbox, B)
    visit = check(patient)[0]
    start = turn(patient, "check", action="begin", visit_id=visit["id"], mode="hi")
    key = str(uuid4())
    one = heard(patient, start, "सवा बारह", "correct", request_id=key)
    assert heard(patient, start, "सवा बारह", "correct", request_id=key) == one
    assert repeat(patient, start, "सवा बारह").status_code == 409
    drop(patient)
    one = back(patient, inbox, B)
    assert one["repeat"]["errors"] == 1
    two = heard(patient, one, "दोपहर एक बजे", "review")
    assert repeat(patient, two, "पौने ग्यारह").status_code == 409
    assert check(patient) == [visit]
    worker = staff(app, db)
    cases = worker.get("/api/staff").json()
    assert len(cases) == 1 and cases[0]["reason"] == "repeat_time"
    assert cases[0]["verified_time"] == visit["starts"] and cases[0]["patient"] == B
    url = "/api/staff/" + cases[0]["case"]
    assert (
        worker.post(url + "/claim", json={}).is_success
        and worker.post(url + "/resolve", json={}).is_success
    )
    assert get(patient)["repeat"]["status"] == "resolved"
    assert check(patient) == [visit]


def test_c1_reconcile_mismatch_staff(patient, inbox, app, db):
    login(patient, inbox, RIYA)
    d = turn(patient, "book an eye scan tomorrow morning")
    policy(db, "mismatch")
    answer(turn(patient, "confirm", d), "pending")
    drop(patient)
    still = back(patient, inbox, RIYA)
    answer(still, "pending")
    assert "repeat" not in still
    employee = staff(app, db)
    v = employee.get("/api/staff").json()[0]
    assert v["reason"] == "save_check"
    url = "/api/staff/" + v["case"]
    assert employee.post(url + "/claim", json={}).is_success
    assert employee.post(url + "/resolve", json={}).status_code == 409
    policy(db, "normal")
    assert employee.post(url + "/resolve", json={}).is_success
    answer(get(patient), "saved")
    assert len(check(patient)) == 1


def test_c2_concurrent_replies_one_attempt(patient, app, inbox):
    d = saved(patient, inbox)
    second = client(app)
    login(second, inbox, RIYA)
    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(repeat, p, d, "12:15 PM") for p in (second, patient)]
    assert sorted(x.result().status_code for x in futures) == [200, 409]
    assert get(patient)["repeat"]["errors"] == 1


def test_r08_trip_history_after_recovery(patient, inbox):
    login(patient, inbox)
    d = turn(patient, BUS)
    answer(turn(patient, "confirm", d), "saved")
    drop(patient)
    d = back(patient, inbox)
    heard(patient, d, "11 am", "matched")
    check_status = patient.get("/api/me").json()["checks"][d["answer"]["slot"]["id"]]
    assert (
        check_status["trip"]["bus"] == "12:00" and check_status["status"] == "matched"
    )


def test_c1_cold_restart_after_commit():
    """Stop Python and Postgres after the commit, then sign back in on a new server."""
    import subprocess
    import sys

    from server.db import ROOT

    run = """
from server.db import ROOT,Store
from server.api import make_app
from tests.test_portal import client,login
from tests.test_scheduling import turn,RIYA,answer,check
from tests.test_recovery import drop,back,heard
db=Store(ROOT/".test-return-restart")
db.setup(reset=first)
p=ROOT/".test-return-restart"/"test.return"
app=make_app(db)
a=client(app)
inbox=client(app)
assert inbox.post("/api/inbox/unlock",json={"pin":db.pin.decode()}).is_success
if first:
    login(a,inbox,RIYA)
    d=turn(a,"book a scan tomorrow morning")
    answer(turn(a,"yes",d),"saved")
    drop(a)
    with p.open("w") as fp:
        p.chmod(0o600)
        fp.write(a.cookies.get("mv_return"))
else:
    a.cookies.set("mv_return",p.read_text())
    p.unlink()
    assert a.get("/api/me").status_code==401
    d=back(a,inbox,RIYA)
    assert answer(d,"saved") and len(check(a))==1
    t=check(a)[0]["starts"][11:16]
    heard(a,d,t+" am","matched")
    with db.connect() as c:
        assert c.execute("SELECT count(*) n FROM appointment_changes WHERE verified IS NOT NULL").fetchone()["n"]==1
"""
    for first in (True, False):
        subprocess.run(
            [sys.executable, "-c", f"first={first!r}\n" + run],
            cwd=ROOT,
            check=True,
            timeout=200,
        )
        assert not (ROOT / ".test-return-restart" / "pg" / "postmaster.pid").exists()


@pytest.mark.parametrize(
    "lang,request_text,reply",
    [
        ("en", "Please verify my eye review time", "12:15 pm"),
        ("hi", "मेरी दोबारा जाँच के समय की पुष्टि करें", "दोपहर सवा बारह"),
        ("mix", "Mera review time check karo", "dopahar sawa barah"),
    ],
)
def test_open_time_check_by_voice(patient, inbox, lang, request_text, reply):
    login(patient, inbox, A)
    before = check(patient)
    d = turn(patient, request_text)
    assert d["lang"] == lang
    assert answer(d, "current")["visit"]["id"] == before[1]["id"]
    heard(patient, d, reply, "matched")
    assert before == check(patient)


def test_time_check_voice_pick_or_empty(patient, inbox, app):
    login(patient, inbox, A)
    pick = turn(patient, "check my appointment time")
    assert len(answer(pick, "pick")["items"]) == 2
    d = turn(patient, "option 2", pick)
    assert answer(d, "current")["visit"]["service"] == "review"
    assert d["reply"] == "visit_time"
    r = client(app)
    login(r, inbox, RIYA)
    a = turn(r, "verify my appointment time")
    answer(a, "empty")
    assert "repeat" not in a


def test_r10_each_visit_keeps_its_own_staff_decision(patient, inbox, app, db):
    login(patient, inbox, A)
    visits = check(patient)
    for visit in visits:
        d = turn(patient, "check", action="begin", visit_id=visit["id"], mode="en")
        first = heard(patient, d, "4:30 pm", "correct")
        heard(patient, first, "4:30 pm", "review")
    worker = staff(app, db)
    cases = worker.get("/api/staff").json()
    assert len(cases) == 2
    assert {c["verified_time"] for c in cases} == {v["starts"] for v in visits}
    case = next(c for c in cases if c["verified_time"] == visits[0]["starts"])
    url = "/api/staff/" + case["case"]
    assert worker.post(url + "/claim", json={}).is_success
    assert worker.post(url + "/resolve", json={}).is_success
    checks = patient.get("/api/me").json()["checks"]
    assert [checks[v["id"]]["status"] for v in visits] == ["resolved", "review"]
    assert check(patient) == visits
