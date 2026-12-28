"""Isolated Phase 9A keypad calls against the real clinic API and PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from server import speech
from tests.test_portal import A, B, client, login
from tests.test_scheduling import RIYA, check, policy


def dial(p, lang="en"):
    response = p.post("/api/phone/dial", json={"lang": lang})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["stage"] == "menu"
    return result


def ref(s):
    return {k: s[k] for k in ("call", "sequence")}


def press(p, s, key):
    return p.post("/api/phone/key", json={**ref(s), "digit": key})


def step(p, s, digits, stage):
    for k in digits:
        r = press(p, s, k)
        assert r.status_code == 200, (k, s, r.text)
        s = r.json()
    assert s["stage"] == stage, s
    return s


@pytest.mark.parametrize("lang", ["en", "hi", "mix"])
def test_phone_lifecycle(patient, inbox, lang):
    p = patient
    login(p, inbox, RIYA)
    call = dial(p, lang)
    draft = step(p, call, "1111", "confirm")
    assert not check(p)
    assert draft["lang"] == lang
    assert "#" in draft["options"]
    done = step(p, draft, "#", "saved")
    booked = check(p)
    assert len(booked) == 1 and booked[0]["service"] == "scan"
    assert press(p, draft, "#").status_code == 409
    assert booked == check(p)
    details = step(p, done, "*21", "guide")
    assert ("Malviya" if lang == "en" else "मालवीय") in details["detail"]
    draft = step(p, details, "**3121", "confirm")
    assert booked == check(p)
    done = step(p, draft, "#", "saved")
    moved = check(p)
    assert len(moved) == 1 and moved[0]["starts"] != booked[0]["starts"]
    draft = step(p, done, "*41", "confirm")
    no = step(p, draft, "1", "menu")
    assert p.get("/api/voice").json() is None
    assert check(p) == moved
    done = step(p, no, "41#", "saved")
    assert not check(p)
    assert [e["event"] for e in p.get("/api/me").json()["history"]] == [
        "cancelled",
        "rescheduled",
        "confirmed",
    ]
    assert p.post("/api/phone/end", json=ref(done)).is_success
    assert press(p, done, "2").status_code == 410


def test_phone_rejects_forged_and_wrong_patient(app, patient, inbox):
    p = patient
    assert p.post("/api/phone/dial", json={}).status_code == 401
    login(p, inbox, A)
    call = dial(p)
    second = client(app)
    login(second, inbox, B)
    for path in ("end", "speak"):
        assert second.post("/api/phone/" + path, json=ref(call)).status_code == 410
    assert press(second, call, "2").status_code == 410
    assert press(p, call, "11").status_code == 422
    assert (
        p.post(
            "/api/phone/key", json={**ref(call), "digit": "#", "visit_id": "x"}
        ).status_code
        == 422
    )
    assert (
        p.post("/api/phone/speak", json={**ref(call), "text": "x"}).status_code == 422
    )
    before = check(p)
    pending = step(p, call, "41", "confirm")
    assert p.post("/api/phone/end", json=ref(pending)).is_success
    assert p.get("/api/voice").json() is None
    assert press(p, pending, "#").status_code == 410
    assert before == check(p)


def test_phone_concurrent_keypress_does_not_double_book(patient, inbox):
    login(patient, inbox, RIYA)
    proposal = step(patient, dial(patient), "1411", "confirm")
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda k: press(patient, proposal, k), "##"))
    assert sorted(r.status_code for r in replies) == [200, 409]
    assert len(check(patient)) == 1
    assert len(patient.get("/api/me").json()["history"]) == 1


def test_phone_slot_loss_never_accepts_replacement(patient, db, inbox):
    login(patient, inbox, RIYA)
    proposal = step(patient, dial(patient), "1211", "confirm")
    policy(db, "lose")
    issue = step(patient, proposal, "#", "issue")
    step(patient, issue, "#", "issue")
    assert not check(patient)


def test_phone_menu_directory_and_staff(patient, inbox, db):
    login(patient, inbox, A)
    before = check(patient)
    menu = step(patient, dial(patient), "89#", "menu")
    assert menu["lang"] == "hi"
    guide = step(patient, menu, "54", "guide")
    assert "बनी पार्क" in guide["detail"]
    more = step(patient, guide, "**117", "dates")
    first = step(patient, more, "6", "dates")
    assert first["options"]["1"] != more["options"]["1"]
    step(patient, first, "0#", "staff")
    with db.connect() as c:
        assert c.execute("SELECT count(*) n FROM review_cases").fetchone()["n"] == 1
    assert check(patient) == before


def test_phone_prompt_is_scoped_to_current_screen(patient, inbox, monkeypatch):
    login(patient, inbox)
    call = dial(patient)
    current = step(patient, call, "2", "visits")
    assert patient.post("/api/phone/speak", json=ref(call)).status_code == 409
    rendered = []

    def fake(text, lang):
        rendered.append((text, lang))
        return b"RIFF"

    monkeypatch.setattr(speech, "speak_answer", fake)
    assert patient.post("/api/phone/speak", json=ref(current)).content == b"RIFF"
    assert rendered[0][1] == "en"
    assert current["options"]["1"].split(" · ")[0] in rendered[0][0]
    patient.post("/api/logout", json={})
    assert patient.post("/api/phone/speak", json=ref(current)).status_code == 401


def test_phone_does_not_override_a_newer_portal_request(patient, inbox):
    from tests.test_scheduling import turn

    login(patient, inbox, RIYA)
    phone = step(patient, dial(patient), "1411", "confirm")
    other = turn(patient, "book", action="begin")
    newer = turn(patient, "eye scan tomorrow morning", other)
    assert newer["answer"]["stage"] == "offer"
    assert press(patient, phone, "#").status_code == 409
    assert patient.post("/api/phone/end", json=ref(phone)).is_success
    assert patient.get("/api/voice").json() == newer
    assert not check(patient)


def test_phone_expiry_and_second_session_of_same_patient(app, patient, inbox, monkeypatch):
    from server import phone as phone_api

    login(patient, inbox, A)
    call = dial(patient)
    other = client(app)
    login(other, inbox, A)
    assert press(other, call, "2").status_code == 410
    before = check(patient)
    now = phone_api.monotonic()
    monkeypatch.setattr(phone_api, "monotonic", lambda: now + 601)
    assert press(patient, call, "1").status_code == 410
    assert patient.post("/api/phone/speak", json=ref(call)).status_code == 410
    assert check(patient) == before


def test_phone_no_slots_and_mismatched_receipts_do_not_announce_success(patient, inbox, db):
    login(patient, inbox, RIYA)
    policy(db, "full")
    empty = step(patient, dial(patient), "111", "empty")
    assert not check(patient)
    policy(db, "normal")
    confirm = step(patient, empty, "*11", "confirm")
    policy(db, "mismatch")
    issue = step(patient, confirm, "#", "issue")
    assert "#" not in issue["options"]
    step(patient, issue, "#", "issue")
    assert len(check(patient)) == 1


def test_phone_only_uses_reviewed_directions(patient, inbox, db):
    login(patient, inbox, A)
    with db.connect() as c:
        c.execute("INSERT INTO demo_conditions(fault) VALUES('directory_offline')")
    issue = step(patient, dial(patient), "51", "issue")
    assert "staff" in issue["detail"]
    assert "Malviya" not in issue["detail"]


def test_phone_announces_language_key_before_english(monkeypatch):
    import io
    import wave

    from server.phone import menu_audio

    def prompt(text, lang):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as stream:
            stream.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            stream.writeframes(b"hi" if lang == "hi" and "आठ" in text else b"en")
        return buf.getvalue()

    monkeypatch.setattr(speech, "public_answer", prompt)
    with wave.open(io.BytesIO(menu_audio("Hello", "en")), "rb") as wav:
        assert wav.getnframes() == 2
        assert wav.readframes(2) == b"hien"
