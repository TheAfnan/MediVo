"""Policy, consent, privacy, transactions and patient-level isolation."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest

from server import calendar_service as cal
from server import exchange as ex
from tests.test_clinic import staff
from tests.test_portal import A, B, client, login
from tests.test_scheduling import BUS, RIYA, answer, ask, check, policy, turn

MORNING = "Swap my review for the morning"
NOON = "Swap my appointment for a noon slot"


@pytest.fixture
def both(patient, app, inbox):
    b = client(app)
    login(patient, inbox, A)
    login(b, inbox, B)
    return patient, b


def get(p):
    r = p.get("/api/voice")
    assert r.status_code == 200, r.text
    return r.json()


def times(both):
    return [[v["starts"][11:16] for v in check(p)] for p in both]


BEFORE = [["09:30", "12:15"], ["10:45"]]
AFTER = [["09:30", "10:45"], ["12:15"]]


def say(p, words, d, **kw):
    return turn(p, words, d, swap_token=d["answer"].get("token"), **kw)


def prepare(p, s, lang="en", join="start matching"):
    draft = turn(p, s)
    assert draft["lang"] == lang, draft
    answer(draft, "preferences")
    return say(p, join, draft)


def ready(both, a=MORNING, b=NOON, lang="en", join="start matching"):
    one, two = both
    answer(prepare(one, a, lang, join), "waiting")
    d2 = prepare(two, b, lang, join)
    d1 = get(one)
    assert answer(d1, "offered")["starts"][11:16] == "10:45"
    assert answer(d2, "offered")["starts"][11:16] == "12:15"
    assert d1["answer"]["token"] != d2["answer"]["token"]
    assert times(both) == BEFORE
    return d1, d2


def count(db):
    with db.connect() as c:
        return c.execute(
            "SELECT count(*) n FROM swap_pairs WHERE state IN ('pending','verified','review')"
        ).fetchone()["n"]


@pytest.mark.parametrize(
    "lang,a,b,join,ok",
    [
        ("en", MORNING, NOON, "Start matching", "I accept the swap"),
        (
            "hi",
            "सुबह के लिए मुलाकात की अदला बदली करें",
            "मुलाकात की अदला बदली करें दोपहर बारह बजे",
            "हाँ",
            "हाँ, मैं सहमत हूँ",
        ),
        (
            "mix",
            "Mera review subah swap kar do",
            "Mera review lunch time pe swap kar do",
            "haan",
            "haan swap confirm kar do",
        ),
    ],
)
def test_swap(both, db, lang, a, b, join, ok):
    first, second = ready(both, a, b, lang, join)
    m, n = both
    accepted = say(m, ok, first)
    answer(accepted, "accepted")
    assert times(both) == BEFORE and not count(db)
    assert get(n) == second
    key = str(uuid4())
    result = say(n, ok, second, request_id=key)
    answer(result, "verified")
    assert say(n, ok, second, request_id=key) == result
    for p in both:
        saved = get(p)
        assert saved["lang"] == lang
        answer(saved, "verified")
        assert p.get("/api/me").json()["history"][0]["event"] == "swapped"
    assert times(both) == AFTER and count(db) == 1
    with db.connect() as c:
        assert (
            c.execute(
                "SELECT count(*) n FROM swap_requests WHERE approved IS NOT NULL AND state='verified'"
            ).fetchone()["n"]
            == 2
        )
        assert (
            c.execute(
                "SELECT count(*) n FROM history WHERE event='swapped'"
            ).fetchone()["n"]
            == 2
        )


def test_s1_private_offer_and_actor(both, db, inbox, app):
    first, second = ready(both)
    third = client(app)
    login(third, inbox, RIYA)
    for p, mine, other, other_code in [
        (both[0], first, second, B),
        (both[1], second, first, A),
    ]:
        data = json.dumps(
            [
                mine,
                p.get("/api/voice/tasks").json(),
                p.get("/api/voice/tasks/" + mine["task_id"] + "/trace").json(),
            ]
        )
        for hidden in (
            other_code,
            "Meera",
            "Arjun",
            other["task_id"],
            other["answer"]["old"]["id"],
            other["answer"]["token"],
            "pair_id",
            "decision_key",
            "approved",
        ):
            assert hidden not in data
        assert (
            p.get("/api/voice/tasks/" + other["task_id"] + "/trace").status_code == 404
        )
        assert (
            ask(p, "confirm", other, swap_token=other["answer"]["token"]).status_code
            == 409
        )
        assert (
            ask(p, "confirm", mine, swap_token=other["answer"]["token"]).status_code
            == 409
        )
        assert (
            ask(third, "confirm", mine, swap_token=mine["answer"]["token"]).status_code
            == 409
        )
        assert (
            p.post(
                "/api/voice/turn",
                json={
                    "text": "confirm",
                    "request_id": str(uuid4()),
                    "owner": other_code,
                },
            ).status_code
            == 422
        )
        playback = {k: other[k] for k in ("task_id", "version", "reply", "lang")}
        assert p.post("/api/voice/speak", json=playback).status_code == 409
    assert third.get("/api/voice/exchange").json() is None
    assert times(both) == BEFORE and count(db) == 0


def test_s1_no_offer_token_or_ambiguous_consent(both, db):
    a, b = ready(both)
    first = turn(both[0], "yes", a)
    answer(first, "offered")
    for text in (
        "maybe",
        "confirm booking",
        "yes but a different day",
        "please ask again",
        "हाँ शायद",
        "haan lekin kal",
    ):
        first = say(both[0], text, first)
        answer(first, "offered")
    answer(say(both[1], "yes", b), "accepted")
    assert count(db) == 0 and times(both) == BEFORE


@pytest.mark.parametrize(
    "side,text",
    [(0, "no"), (1, "नहीं"), (1, "nahi"), (0, "withdraw"), (0, "change window")],
)
def test_r02_r03_withdraw_or_edit(both, db, side, text):
    offers = ready(both)
    accepted = (
        say(both[0], "yes", offers[0])
        if text in ("withdraw", "change window")
        else offers[side]
    )
    outcome = say(both[side], text, accepted)
    answer(outcome, "window" if text == "change window" else "closed")
    answer(get(both[1 - side]), "closed")
    assert times(both) == BEFORE and not count(db)
    with db.connect() as c:
        assert not c.execute(
            "SELECT 1 FROM swap_requests WHERE approved IS NOT NULL OR decision_key IS NOT NULL"
        ).fetchone()


def test_expire_after_first_approval(both, db, monkeypatch):
    a, b = ready(both)
    say(both[0], "yes", a)
    later = cal.now() + timedelta(minutes=6)
    monkeypatch.setattr(cal, "now", lambda: later)
    answer(get(both[0]), "expired")
    answer(get(both[1]), "expired")
    assert ask(both[1], "yes", b, swap_token=b["answer"]["token"]).status_code == 409
    assert times(both) == BEFORE and not count(db)


@pytest.mark.parametrize(
    "mode",
    ["waitlist", "priority", "disabled", "not_atomic", "rejected", "revision", "delay"],
)
def test_r04_r05_r07_r12_r16_recheck(both, db, mode):
    a, b = ready(both)
    say(both[0], "confirm", a)
    with db.connect() as c:
        if mode in ("waitlist", "priority", "revision"):
            change = {
                "waitlist": "waitlisted=true",
                "priority": "priority='urgent'",
                "revision": "revision=revision+1",
            }[mode]
            c.execute(
                f"UPDATE visits SET {change} WHERE id=%s", (a["answer"]["old"]["id"],)
            )
        else:
            change = {
                "disabled": "exchanges_enabled=false",
                "not_atomic": "atomic_exchange=false",
                "rejected": "reject_exchange=true",
                "delay": "delay_minutes=30",
            }[mode]
            c.execute(f"UPDATE clinic_calendar SET {change}")
    answer(say(both[1], "confirm", b), "closed")
    assert times(both) == BEFORE and not count(db)
    with db.connect() as c:
        assert c.execute(
            "SELECT 1 FROM audit WHERE event=%s", ("swap_" + mode,)
        ).fetchone()


@pytest.mark.parametrize("mode", ["priority", "waitlist", "disabled", "not_atomic"])
def test_r04_r05_r07_before_matching(both, db, mode):
    with db.connect() as c:
        c.execute(
            {
                "waitlist": "UPDATE visits SET waitlisted=true",
                "priority": "UPDATE visits SET priority='urgent'",
                "disabled": "UPDATE clinic_calendar SET exchanges_enabled=false",
                "not_atomic": "UPDATE clinic_calendar SET atomic_exchange=false",
            }[mode]
        )
    answer(turn(both[0], MORNING), "blocked")
    assert times(both) == BEFORE and not count(db)


def test_simultaneous_approvals(both, db):
    offers = ready(both)
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda item: say(item[0], "confirm", item[1]), zip(both, offers))
        )
    assert {d["answer"]["stage"] for d in results} == {"accepted", "verified"}
    assert times(both) == AFTER and count(db) == 1


def test_interrupted_commit_rolls_back(both, db, monkeypatch):
    a, b = ready(both)
    say(both[0], "confirm", a)
    original = ex.retire

    def stop(c, uid, old):
        original(c, uid, old)
        raise ex.Rejected()

    monkeypatch.setattr(ex, "retire", stop)
    answer(say(both[1], "confirm", b), "closed")
    assert times(both) == BEFORE and count(db) == 0
    with db.connect() as c:
        assert not c.execute("SELECT 1 FROM history WHERE event='swapped'").fetchone()


def test_post_save_staff_review(both, db, app):
    a, b = ready(both)
    say(both[0], "confirm", a)
    policy(db, "mismatch")
    answer(say(both[1], "confirm", b), "review")
    assert count(db) == 1
    answer(get(both[0]), "review")
    cases = staff(app, db).get("/api/staff").json()
    assert len(cases) == 2 and all(row["reason"] == "exchange" for row in cases)
    assert times(both) == AFTER
    answer(turn(both[0], "try private swap"), "review")
    assert count(db) == 1


def test_r01_lost_vacancy_then_private_swap(both, db):
    a, b = both
    answer(prepare(b, NOON), "waiting")
    initial = turn(a, BUS)
    assert answer(initial, "offer")["slot"]["starts"][11:16] == "11:00"
    policy(db, "lose")
    blocked = turn(a, "yes", initial)
    answer(blocked, "blocked")
    pref = turn(a, "private swap", blocked)
    assert answer(pref, "preferences")["high"] == "11:05"
    proposal = say(a, "start matching", pref)
    assert answer(proposal, "offered")["margin"] == 20
    assert times(both) == BEFORE
    answer(say(b, "yes", get(b)), "accepted")
    assert times(both) == BEFORE
    answer(say(a, "yes", proposal), "verified")
    assert times(both) == AFTER and count(db) == 1


@pytest.mark.parametrize("difference", ["service", "duration", "clinician"])
def test_r06_incompatible_stored_appointments(both, db, difference):
    m, n = both
    v = check(n)[0]
    with db.connect() as c:
        if difference == "clinician":
            c.execute("UPDATE visits SET clinician='B' WHERE id=%s", (v["id"],))
        else:
            details = db.unpack(
                c.execute(
                    "SELECT details FROM visits WHERE id=%s", (v["id"],)
                ).fetchone()["details"]
            )
            details[difference] = 45 if difference == "duration" else "consult"
            c.execute(
                "UPDATE visits SET details=%s WHERE id=%s", (db.pack(details), v["id"])
            )
    answer(prepare(m, MORNING), "waiting")
    answer(prepare(n, NOON), "waiting")
    with db.connect() as c:
        assert c.execute(
            "SELECT 1 FROM audit WHERE event=%s", ("swap_" + difference,)
        ).fetchone()
        assert not c.execute("SELECT 1 FROM swap_pairs").fetchone()
    assert times(both) == BEFORE


def test_vacancy_first_and_incompatible_range(both, db):
    m, n = both
    p = turn(n, "Swap my appointment for an afternoon time")
    assert answer(p, "vacancy")["opening"]["starts"][11:16] == "14:00"
    ordinary = say(n, "review opening", p)
    assert answer(ordinary, "offer")["slot"]["starts"][11:16] == "14:00"
    answer(say(n, "no", ordinary), "declined")
    answer(prepare(n, NOON), "waiting")
    window = turn(m, "private swap")
    answer(window, "window")
    r = say(m, "window 09:00 10:30", window)
    answer(r, "preferences")
    answer(say(m, "yes", r), "waiting")
    assert times(both) == BEFORE and count(db) == 0
    answer(get(n), "waiting")


def test_stale_after_preference_change_and_opt_out(both, db):
    a, b = ready(both)
    m, n = both
    accepted = say(m, "approve swap", a)
    changed = say(m, "window 10:15 11:45", accepted)
    answer(changed, "preferences")
    answer(get(n), "closed")
    assert ask(n, "yes", b, swap_token=b["answer"]["token"]).status_code == 409
    second = say(m, "yes", changed)
    answer(second, "waiting")
    d = prepare(n, NOON)
    assert answer(d, "offered")["token"] != b["answer"]["token"]
    assert ask(n, "confirm", d, swap_token=b["answer"]["token"]).status_code == 409
    answer(say(n, "opt out", d), "closed")
    assert times(both) == BEFORE and count(db) == 0


def test_same_patient_approval_twice(both, app, db):
    a, b = ready(both)
    p = client(app)
    p.cookies.update(both[0].cookies)
    key = str(uuid4())
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda who: say(who, "yes", a, request_id=key), [p, both[0]])
        )
    for item in results:
        answer(item, "accepted")
    assert count(db) == 0 and times(both) == BEFORE
    answer(say(both[1], "yes", b), "verified")
    assert count(db) == 1 and times(both) == AFTER


def test_no_answer_timeout_and_reload(both, db, app, monkeypatch):
    first = prepare(both[0], MORNING)
    answer(first, "waiting")
    p = client(app)
    p.cookies.update(both[0].cookies)
    assert get(p) == first
    later = cal.now() + timedelta(minutes=21)
    monkeypatch.setattr(cal, "now", lambda: later)
    answer(get(p), "expired")
    answer(prepare(both[1], NOON), "waiting")
    assert times(both) == BEFORE and count(db) == 0


def test_race_ordinary_edit_and_swap(both, db):
    a, b = ready(both)
    m, n = both
    answer(say(m, "yes", a), "accepted")
    original = check(m)[1]
    edit = turn(m, "cancel", action="begin", visit_id=original["id"])
    answer(edit, "offer")
    with ThreadPoolExecutor(2) as pool:
        one = pool.submit(say, m, "confirm", edit)
        two = pool.submit(ask, n, "confirm", b, swap_token=b["answer"]["token"])
        assert one.result()["answer"]["stage"] in ("changed", "saved")
        assert two.result().status_code in (200, 409)
    assert (count(db), times(both)) in [(0, [["09:30"], ["10:45"]]), (1, AFTER)]
    with db.connect() as c:
        assert c.execute(
            "SELECT count(*) n FROM history WHERE event='swapped'"
        ).fetchone()["n"] == 2 * count(db)


def test_fair_queue_uses_wait_time_then_stable_tie(both, inbox, app, db):
    m, n = both
    third = client(app)
    login(third, inbox, RIYA)
    anchor = check(n)[0]
    with db.connect() as c:
        c.execute(
            """INSERT INTO visits(id,owner,starts,clinician,state,details)
          SELECT gen_random_uuid(),p.id,v.starts-interval '30 minutes',v.clinician,'confirmed',v.details FROM visits v
          CROSS JOIN people p WHERE v.id=%s AND p.lookup=%s""",
            (anchor["id"], db.tag("id", RIYA)),
        )
    answer(prepare(n, NOON), "waiting")
    answer(prepare(third, NOON), "waiting")
    with db.connect() as c:
        c.execute(
            "UPDATE swap_requests SET joined=(SELECT min(joined) FROM swap_requests)"
        )
        expected = c.execute(
            "SELECT id FROM swap_requests ORDER BY joined,id LIMIT 1"
        ).fetchone()["id"]
    answer(prepare(m, MORNING), "offered")
    with db.connect() as c:
        assert (
            c.execute(
                "SELECT state FROM swap_requests WHERE id=%s", (expected,)
            ).fetchone()["state"]
            == "offered"
        )
        assert (
            c.execute(
                "SELECT count(*) n FROM swap_requests WHERE state='waiting'"
            ).fetchone()["n"]
            == 1
        )
    assert count(db) == 0


@pytest.mark.parametrize(
    "spoken,expected",
    [
        ("Swap between 10:15 and 11:05 am", ("10:15", "11:05")),
        ("सुबह दस बजे से ग्यारह बजे तक", ("10:00", "11:00")),
        ("subah 10 se 11 baje tak", ("10:00", "11:00")),
        ("मुलाकात की अदला बदली करें बारह से एक बजे के बीच", ("12:00", "13:00")),
        ("2 pm to 3 pm", ("14:00", "15:00")),
        ("morning 11:45 to 10:00", None),
    ],
)
def test_spoken_window(spoken, expected):
    from server.exchange_dialog import window
    from server.intake import norm

    assert window(norm(spoken), {}) == expected


def test_new_opening_revokes_offer(both, db):
    a, b = ready(both)
    say(both[0], "yes", a)
    from datetime import datetime

    with db.connect() as c:
        cal.add_open(
            c,
            db,
            "review",
            "A",
            datetime.fromisoformat(a["answer"]["old"]["starts"]).replace(
                hour=10, minute=15
            ),
        )
    answer(say(both[1], "yes", b), "closed")
    assert times(both) == BEFORE and count(db) == 0


def test_stored_waitlist_flag_after_approval(both, db):
    a, _b = ready(both)
    say(both[0], "approve swap", a)
    policy(db, "waitlist")
    answer(get(both[0]), "closed")
    answer(get(both[1]), "closed")
    assert times(both) == BEFORE and count(db) == 0


def test_clinic_rechecks_receipts_instead_of_repeating_swap(both, db, app):
    a, b = ready(both)
    say(both[0], "confirm", a)
    policy(db, "mismatch")
    answer(say(both[1], "confirm", b), "review")
    employee = staff(app, db)
    case = employee.get("/api/staff").json()[0]["case"]
    url = "/api/staff/" + case
    assert employee.post(url + "/claim", json={}).is_success
    assert employee.post(url + "/resolve", json={}).status_code == 409
    answer(get(both[0]), "review")
    policy(db, "normal")
    assert employee.post(url + "/resolve", json={}).is_success
    for person in both:
        d = get(person)
        answer(d, "verified")
        assert ["verification", "verified"] in person.get(
            "/api/voice/tasks/" + d["task_id"] + "/trace"
        ).json()[0]["events"]
    assert times(both) == AFTER and count(db) == 1


def test_auto_mode_switches_after_remote_or_local_refusal(both, db):
    m, n = both
    answer(prepare(m, "सुबह के लिए मुलाकात की अदला बदली करें", "hi", "हाँ"), "waiting")
    answer(prepare(n, NOON), "offered")
    answer(say(m, "नहीं, रहने दीजिए", get(m)), "closed")
    answer(get(n), "closed")
    # Use the previous task on both sides as the actual UI would do.
    for p, request, lang, yes, stage in (
        (m, MORNING, "en", "start matching", "waiting"),
        (n, "Mera review lunch time pe swap kar do", "mix", "haan", "offered"),
    ):
        draft = say(p, request, get(p))
        assert draft["lang"] == lang
        answer(draft, "preferences")
        joined = say(p, yes, draft)
        assert joined["lang"] == lang
        answer(joined, stage)
    first = say(m, "I accept the swap", get(m))
    assert first["lang"] == "en"
    answer(first, "accepted")
    assert times(both) == BEFORE
    final = say(n, "हाँ कन्फर्म कर दो", get(n))
    assert final["lang"] == "mix"
    answer(final, "verified")
    assert times(both) == AFTER and count(db) == 1


@pytest.mark.parametrize("lang", ["en", "hi", "mix"])
def test_repeat_swap_after_refusal_with_recognized_captions(both, db, lang):
    """Replay imperfect transcripts in auto mode, including the fresh request."""
    from pathlib import Path

    clips = Path(__file__).with_name("fixtures") / "swap-captions.json"
    early, lunch, join, yes, no = json.loads(clips.read_text())[lang]
    m, n = both
    for decision, outcome in ((no, "closed"), (yes, "verified")):
        for p, text, stage in ((m, early, "waiting"), (n, lunch, "offered")):
            before = get(p)
            first = say(p, text, before) if before else turn(p, text)
            answer(first, "preferences")
            assert first["lang"] == lang
            search = say(p, join, first)
            assert search["lang"] == lang
            answer(search, stage)
        one = say(m, yes, get(m))
        answer(one, "accepted")
        assert one["lang"] == lang and times(both) == BEFORE
        result = say(n, decision, get(n))
        answer(result, outcome)
        assert result["lang"] == lang
        answer(get(m), outcome)
        assert times(both) == (BEFORE if outcome == "closed" else AFTER)
    assert count(db) == 1
