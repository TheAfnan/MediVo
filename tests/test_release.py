"""Release gates covering the joins between workflows, including process loss."""

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from server.api import make_app
from server.db import ROOT
from tests.test_clinic import staff
from tests.test_exchange import BEFORE, count, ready, say, times
from tests.test_follow import R, allow
from tests.test_portal import A, B, client, login
from tests.test_scheduling import BUS, answer, turn


def test_staff_only_demo_controls(db, app, patient, inbox):
    login(patient, inbox, A)
    due = allow(patient, R)
    route = "/api/staff/reminders/" + due["id"] + "/advance"
    s = staff(app, db)
    assert s.get("/api/staff/demo").json()["jobs"][0]["ref"] == due["id"]
    assert patient.post(route, json={}).status_code == 401
    assert patient.get("/api/staff/demo").status_code == 401
    assert s.post("/api/staff/scenario/lose", json={}).status_code in (404, 405)
    assert s.post(route, json={}).is_success
    assert s.post(route, json={}).status_code == 409
    assert s.post("/api/staff/lock", json={}).is_success
    assert s.get("/api/staff/demo").status_code == 401
    with pytest.raises(ValueError):
        make_app(db, rehearsal=True)


def test_rehearsal_only(db, monkeypatch, tmp_path):
    monkeypatch.setattr(db, "folder", tmp_path / ".rehearsal")
    db.folder.mkdir()
    demo = make_app(db, rehearsal=True)
    p = client(demo)
    assert p.post("/api/demo/start", json={"patient": A}).is_success
    assert p.post("/api/staff/scenario/lose", json={}).status_code == 401
    desk = staff(demo, db)
    assert desk.post("/api/staff/scenario/lose", json={}).is_success
    assert desk.get("/api/staff/demo").json()["scenario"] == "lose"
    assert desk.post("/api/staff/scenario/reset", json={}).status_code == 422
    assert desk.post("/api/staff/scenario/delay", json={}).is_success
    assert desk.get("/api/staff/demo").json()["scenario"] == "delay"
    assert p.post("/api/demo/start", json={"patient": B}).status_code == 409
    other = TestClient(
        demo,
        base_url="https://example.invalid",
        headers={"origin": "https://example.invalid", "x-medivo": "1"},
    )
    assert other.post("/api/demo/start", json={"patient": A}).status_code == 403


def test_travel_correction_needs_new_clock_or_duration(patient, inbox):
    login(patient, inbox)
    offer = turn(patient, BUS)
    pending = turn(patient, "My bus leaves at [unclear]", offer)
    assert pending["reply"] == "bus" and "bus" not in pending["fields"]
    assert "answer" not in pending
    d = turn(patient, "noon", pending)
    answer(d, "offer")
    wait = turn(patient, "The ride takes ... minutes", d)
    assert wait["reply"] == "ride" and "ride" not in wait["fields"]
    assert "answer" not in wait
    blocked = turn(patient, "30 minutes", wait)
    answer(blocked, "blocked")
    # A handoff remains visible until the caller starts a new request.
    words = "पहला समय रखो और रिव्यू शिफ्ट करो"
    assert turn(patient, words, blocked)["task_id"] == blocked["task_id"]
    assert turn(patient, "", blocked, action="new") is None
    move = turn(patient, words)
    assert move["task_id"] != blocked["task_id"]
    assert move["fields"]["intent"] == "reschedule"
    assert "bus" not in move["fields"] and "ride" not in move["fields"]
    assert move["reply"] == "time" and "answer" not in move


@pytest.mark.parametrize(
    "words",
    [
        "Keep the scan and move only the review",
        "स्कैन वैसे ही रखो और रिव्यू शिफ्ट करो",
        "Scan same rakho aur review shift karo",
        "मेरा रिव्यू शिफ्ट कर दो",
    ],
)
def test_reschedule_asks_for_preference(patient, inbox, words):
    login(patient, inbox)
    before = patient.get("/api/me").json()["visits"]
    move = turn(patient, words)
    assert move["fields"]["service"] == "review"
    assert before == patient.get("/api/me").json()["visits"]
    assert move["reply"] == "time" and "answer" not in move


@pytest.mark.parametrize(
    "words",
    [
        "I accept the 10:45 am review",
        "हाँ सुबह दस पैंतालीस वाली अपॉइंटमेंट मंजूर है",
        "Haan subah 10:45 wali appointment manzoor hai",
    ],
)
def test_swap_exact_clock_only(app, patient, db, inbox, words):
    login(patient, inbox, A)
    b = client(app)
    login(b, inbox, B)
    d, _ = ready((patient, b))
    for wrong in (
        "सुबह [अस्पष्ट] का रिव्यू मंजूर है",
        "I accept the 11:45 am review",
        "I approve the 10:45 slot",
        "अ, बुक, ब्ुक।",
        "I accept the 10:45 am or 11:30 am review",
        "I agree to the 10:45 am review if available",
        "Haan dopahar 10:45 wala review manzoor hai",
    ):
        d = say(patient, wrong, d)
        answer(d, "offered")
        assert times((patient, b)) == BEFORE
    answer(say(patient, words, d), "accepted")
    assert not count(db) and times((patient, b)) == BEFORE


def test_exchange_restart_between_approvals():
    code = """
from server.db import ROOT,Store
from server.api import make_app
from tests.test_portal import A,B,client,login
from tests.test_exchange import ready,say,answer,get,count,times,BEFORE,AFTER
db=Store(ROOT/".test-pair-restart")
if step==0: db.setup(reset=True)
app=make_app(db)
op=client(app)
assert op.post("/api/inbox/unlock",json={"pin":db.pin.decode()}).is_success
m,b=client(app),client(app)
login(m,op,A)
login(b,op,B)
if step==0:
    x,y=ready((m,b))
    answer(say(b,"yes",y),"accepted")
    assert count(db)==0 and times((m,b))==BEFORE
elif step==1:
    answer(get(b),"accepted")
    assert count(db)==0 and times((m,b))==BEFORE
    x=get(m)
    answer(x,"offered")
    answer(say(m,"confirm",x),"verified")
    assert times((m,b))==AFTER and count(db)==1
else:
    for p in (m,b):
        answer(get(p),"verified")
        assert sum(h["event"]=="swapped" for h in p.get('/api/me').json()["history"])==1
    assert times((m,b))==AFTER and count(db)==1
"""
    for step in range(3):
        subprocess.run(
            [sys.executable, "-c", f"step={step}\n" + code],
            check=True,
            cwd=ROOT,
            timeout=240,
        )
        assert not (ROOT / ".test-pair-restart/pg/postmaster.pid").exists()


@pytest.mark.parametrize(
    "query, noon",
    [
        ("Move my appointment to before twelve", "noon"),
        ("मेरी मुलाकात बारह बजे से पहले बदल दो", "दोपहर"),
        ("Meri appointment 12 se pehle shift karo", "dopahar"),
    ],
)
def test_ambiguous_deadline_then_visit(patient, inbox, query, noon):
    login(patient, inbox)
    initial = patient.get("/api/me").json()["visits"]
    t = turn(patient, query)
    assert t["reply"] == "noon" and not t.get("answer")
    u = turn(patient, noon, t)
    assert u["fields"]["deadline"] == "12:00"
    assert len(answer(u, "choose")["items"]) == 2
    assert patient.get("/api/me").json()["visits"] == initial


def test_one_time_hindi_is_not_a_bus(patient, inbox):
    from server.intake import mentions_bus

    assert mentions_bus("दोपहर की बस मिलेगी?")
    assert mentions_bus("My bus leaves at noon")
    assert not mentions_bus("पिकअप का समय बस एक बार दिखाना।")
    login(patient, inbox, B)
    d = turn(patient, "पीक अप टाइम बस एक बार दिखाना")
    assert d["fields"]["intent"] == "pickup"
    answer(d, "helper")
    assert not patient.get("/api/follow").json()
