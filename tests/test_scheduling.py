from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest

from server import calendar_service as cal
from server.scenario import configure
from tests.test_clinic import staff
from tests.test_portal import client, login

RIYA = "MV-3010"


def ask(p, text="", last=None, **kw):
    data = {"text": text, "request_id": str(uuid4()), **kw}
    if last:
        data.update(task_id=last["task_id"], version=last["version"])
    return p.post("/api/voice/turn", json=data)


def turn(*args, **kw):
    r = ask(*args, **kw)
    assert r.is_success, r.text
    return r.json()


def answer(d, stage):
    assert d.get("answer", {}).get("stage") == stage, d
    return d["answer"]


def check(p):
    return [v for v in p.get("/api/me").json()["visits"] if v["state"] == "confirmed"]


def policy(db, mode):
    with db.connect() as c:
        configure(c, mode)


def trace(p, d):
    result = p.get(f"/api/voice/tasks/{d['task_id']}/trace")
    assert result.is_success, (result.status_code, result.text)
    return result.json()[0]["events"]


@pytest.mark.parametrize(
    "lang,book,move,cancel,confirm",
    [
        (
            "en",
            "Book an eye scan tomorrow morning",
            "Move my scan to tomorrow afternoon",
            "Cancel my scan",
            "Yes, confirm.",
        ),
        (
            "hi",
            "कल सुबह आँखों का स्कैन बुक करना है",
            "मेरे स्कैन का समय कल दोपहर में बदल दीजिए",
            "मेरा स्कैन रद्द कर दीजिए",
            "हाँ",
        ),
        (
            "mix",
            "Kal subah eye scan book kar do",
            "Mera scan kal dopahar shift kar do",
            "Mera scan cancel kar do",
            "haan confirm kar do",
        ),
    ],
)
def test_lifecycle(patient, inbox, lang, book, move, cancel, confirm):
    login(patient, inbox, RIYA)
    assert not check(patient)
    for q, kind, action in [
        (book, "book", "confirmed"),
        (move, "reschedule", "rescheduled"),
        (cancel, "cancel", "cancelled"),
    ]:
        before = check(patient)
        d = turn(patient, q)
        a = answer(d, "offer")
        assert d["lang"] == lang and d["fields"]["intent"] == kind
        assert check(patient) == before
        assert d["message"] and (a.get("slot") or a["old"])["duration"] == 30
        key = str(uuid4())
        ok = turn(patient, confirm, d, request_id=key)
        assert ok["lang"] == lang
        saved = answer(ok, "saved")
        assert saved["action"] == action
        assert turn(patient, confirm, d, request_id=key) == ok
        assert ask(patient, confirm, d).status_code == 409
        assert patient.get("/api/voice").json() == ok
        assert ["verification", "verified"] in trace(patient, ok)
        current = check(patient)
        if action != "cancelled":
            assert len(current) == 1 and current[0]["id"] == saved["slot"]["id"]
            assert (current[0]["starts"][11:13] < "12") == (kind == "book")
        else:
            assert current == []
    assert [r["event"] for r in patient.get("/api/me").json()["history"]] == [
        "cancelled",
        "rescheduled",
        "confirmed",
    ]


def test_manual_and_corrections(patient, inbox):
    login(patient, inbox, RIYA)
    d = turn(patient, "book", action="begin")
    answer(d, "service")
    d = turn(patient, "dental", d)
    answer(d, "date")
    d = turn(patient, "tomorrow", d)
    a = answer(d, "offer")
    assert a["slot"]["clinician"] == "D"
    changed = turn(patient, "afternoon instead", d)
    assert answer(changed, "offer")["slot"]["starts"][11:13] >= "12"
    changed_again = turn(patient, "option 2", changed)
    assert answer(changed_again, "offer")["slot"] == changed["answer"]["options"][1]
    assert ask(patient, "confirm", changed).status_code == 409
    assert ask(patient, "confirm").status_code == 409
    answer(turn(patient, "no", changed_again), "declined")
    assert not check(patient)


def test_confirm_only_specific_visit(patient, inbox, app):
    login(patient, inbox)
    before = check(patient)
    d = turn(patient, "Cancel my appointment")
    assert len(answer(d, "choose")["items"]) == 2
    chosen = turn(patient, "second", d)
    assert answer(chosen, "offer")["old"]["id"] == before[1]["id"]
    other = client(app)
    login(other, inbox, RIYA)
    assert ask(other, "confirm", chosen).status_code == 409
    answer(turn(other, "cancel", action="begin", visit_id=before[0]["id"]), "changed")
    answer(turn(patient, "don't cancel it", chosen), "declined")
    assert check(patient) == before
    again = turn(patient, "cancel", action="begin", visit_id=before[0]["id"])
    assert answer(again, "offer")["old"]["id"] == before[0]["id"]
    answer(turn(patient, "yes", again), "saved")
    assert check(patient) == [before[1]]
    answer(turn(patient, "cancel my scan"), "absent")


def test_two_patients_one_slot(app, patient, inbox):
    login(patient, inbox, RIYA)
    second = client(app)
    login(second, inbox)
    offers = [
        turn(p, "Book a consultation tomorrow at 10 am") for p in (patient, second)
    ]
    assert answer(offers[0], "offer")["slot"] == answer(offers[1], "offer")["slot"]
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda x: turn(x[0], "confirm", x[1]), zip([patient, second], offers)
            )
        )
    assert sorted(v["answer"]["stage"] for v in results) == ["offer", "saved"]
    lost = next(v for v in results if v["answer"]["stage"] == "offer")
    assert (
        lost["answer"]["notice"] == "conflict"
        and lost["answer"]["slot"] != offers[0]["answer"]["slot"]
    )


def test_same_offer_twice(app, patient, inbox, db):
    login(patient, inbox, RIYA)
    offer = turn(patient, "book a scan tomorrow")
    other = client(app)
    other.cookies.update(patient.cookies)
    key = str(uuid4())
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda p: turn(p, "confirm", offer, request_id=key), [patient, other]
            )
        )
    assert answer(results[0], "saved") == answer(results[1], "saved")
    with db.connect() as c:
        assert (
            c.execute("SELECT count(*) n FROM appointment_changes").fetchone()["n"] == 1
        )
    assert len(check(patient)) == 1


@pytest.mark.parametrize("mode", ["mismatch", "timeout"])
def test_independent_verification(patient, inbox, db, mode):
    login(patient, inbox, RIYA)
    policy(db, mode)
    d = turn(patient, "book a scan tomorrow morning")
    key = str(uuid4())
    first = turn(patient, "confirm", d, request_id=key)
    answer(first, "pending" if mode == "mismatch" else "saved")
    assert ["verification", "pending" if mode == "mismatch" else "verified"] in trace(
        patient, first
    )
    if mode == "timeout":
        assert ["calendar", "timeout"] in trace(patient, first)
    policy(db, "normal")
    answer(turn(patient, "confirm", d, request_id=key), "saved")
    assert len(check(patient)) == 1


BUS = "My bus leaves at noon. It takes 15 minutes to reach the bus stop."


@pytest.mark.parametrize("mode", ["backup", "lose", "delay", "full"])
def test_bus_replanning(patient, inbox, db, mode, app):
    login(patient, inbox)
    before = check(patient)
    d = turn(patient, BUS)
    a = answer(d, "offer")
    assert a["slot"]["starts"][11:16] == "11:00"
    assert (
        a["trip"]["latest"] == "11:05"
        and a["trip"]["earliest"] == "10:15"
        and a["margin"] == 5
    )
    policy(db, mode)
    changed = turn(patient, "confirm", d)
    assert ["approval", "revoked"] in trace(patient, changed)
    assert check(patient) == before
    if mode == "backup":
        assert answer(changed, "offer")["slot"]["starts"][11:16] == "10:30"
        assert ask(patient, "yes", d).status_code == 409
        ok = turn(patient, "confirm", changed)
        assert answer(ok, "saved")["margin"] == 35
        assert check(patient)[1]["starts"][11:16] == "10:30"
        answer(turn(patient, BUS), "kept")
    else:
        assert answer(changed, "blocked")["old"]["id"] == before[1]["id"]
        assert staff(app, db).get("/api/staff").json()[0]["reason"] == "travel"


def test_travel_boundaries():
    old = {"duration": 30, "starts": "2027-01-01T11:05:00+05:30"}
    trip = cal.travel_limits({"bus": "12:00", "ride": 15}, [], old, 0)
    assert cal.margin(trip, old) == 0
    assert cal.margin(trip, {**old, "starts": "2027-01-01T11:06:00+05:30"}) == -1


def test_privacy_dates_and_safety(patient, inbox, db):
    login(patient, inbox, RIYA)
    tomorrow = (cal.now() + timedelta(days=1)).date().isoformat()
    answer(turn(patient, "book scan 2020-01-02"), "date")
    d = turn(patient, tomorrow)
    assert answer(d, "offer")["slot"]["starts"][:10] == tomorrow
    a = turn(patient, "Do I need to fast before my scan?", d)
    assert a["reply"] == "clinical" and not check(patient)
    with db.connect() as c:
        assert (
            c.execute("SELECT count(*) n FROM appointment_changes").fetchone()["n"] == 0
        )


@pytest.mark.parametrize(
    "kind",
    [
        "cancel my scan",
        "move my scan to the morning",
        "book a dental check-up tomorrow",
    ],
)
def test_expired_offer_needs_new_approval(patient, inbox, monkeypatch, kind):
    login(patient, inbox)
    before = check(patient)
    d = turn(patient, kind)
    answer(d, "offer")
    later = cal.now() + timedelta(minutes=6)
    monkeypatch.setattr(cal, "now", lambda: later)
    renewed = turn(patient, "confirm", d)
    assert answer(renewed, "offer")["notice"] == "expired"
    assert check(patient) == before
    assert ["approval", "revoked"] in trace(patient, renewed)
    assert ask(patient, "yes", d).status_code == 409
    answer(turn(patient, "confirm", renewed), "saved")
    assert check(patient) != before


def test_stale_visit_cannot_be_cancelled(patient, inbox, db):
    login(patient, inbox)
    d = turn(patient, "cancel my scan")
    original = answer(d, "offer")["old"]
    with db.connect() as c:
        c.execute(
            "UPDATE visits SET revision=revision+1 WHERE id=%s", (original["id"],)
        )
    answer(turn(patient, "confirm", d), "changed")
    assert check(patient)[0]["id"] == original["id"]


def test_interrupted_move_rolls_back(patient, inbox, db, monkeypatch):
    login(patient, inbox)
    before = check(patient)
    d = turn(patient, "reschedule my scan for the morning")
    answer(d, "offer")

    def interrupt(*args):
        raise RuntimeError("test interruption")

    with monkeypatch.context() as patch:
        patch.setattr(cal, "add_open", interrupt)
        with pytest.raises(RuntimeError, match="test interruption"):
            turn(patient, "confirm", d)
    assert check(patient) == before
    with db.connect() as c:
        assert (
            c.execute("SELECT count(*) n FROM appointment_changes").fetchone()["n"] == 0
        )
    answer(turn(patient, "confirm", d), "saved")


def test_scan_cannot_follow_review(patient, inbox):
    login(patient, inbox)
    before = check(patient)
    d = turn(patient, "move my scan to the afternoon")
    answer(d, "empty")
    assert check(patient) == before
    corrected = turn(patient, "morning instead", d)
    slot = answer(corrected, "offer")["slot"]
    assert slot["starts"][11:16] < "12:15"
    assert check(patient) == before


def test_misdirected_consent_does_not_apply(patient, inbox):
    login(patient, inbox)
    before = check(patient)
    for request, words in [
        ("cancel my scan", "confirm booking"),
        ("book a dental appointment tomorrow", "please confirm cancellation"),
    ]:
        d = turn(patient, request)
        answer(d, "offer")
        answer(turn(patient, words, d), "declined")
        assert check(patient) == before


def test_short_spoken_confirmations(patient, inbox):
    login(patient, inbox, RIYA)
    for request, words in [
        ("kal subah scan book kar do", "haan kar do"),
        ("मेरा स्कैन कल दोपहर में बदल दो", "हाँ कर दो"),
        ("cancel my scan", "Please confirm cancellation"),
    ]:
        d = turn(patient, request)
        answer(d, "offer")
        answer(turn(patient, words, d), "saved")
    assert not check(patient)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("मेरा स्कैन कल दोपहर में बदल दो", {"period": "pm"}),
        ("कल दोपहर दो बजे लगा दो", {"time": "14:00"}),
        ("कल दोपहर दो बजे स्कैन बुक कर दो", {"time": "14:00"}),
        ("kal dopahar do baje shift kar do", {"time": "14:00"}),
    ],
)
def test_hindi_imperative_and_time(text, expected):
    from server.intake import norm, temporal

    fields = {}
    temporal(norm(text), fields, None)
    assert fields == expected
