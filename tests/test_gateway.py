"""Follow the actual TwiML responses like a carrier without sending any calls."""

from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from server.gateway import Settings, make_gateway
from server.line import provision
from tests.test_portal import A, login
from tests.test_scheduling import RIYA, check, policy


class Caller:
    def __init__(self, db):
        self.cfg = Settings(
            "https://line.example.org", "AC" + uuid4().hex, uuid4().hex, "+12025550123"
        )
        self.client = TestClient(make_gateway(db, self.cfg), base_url=self.cfg.origin)
        self.signer = RequestValidator(self.cfg.token)
        self.fields = {
            "CallSid": "CA" + uuid4().hex,
            "To": self.cfg.number,
            "AccountSid": self.cfg.account,
            "From": "+12025550124",
            "Direction": "inbound",
        }
        self.path = "/voice/incoming"

    def post(self, path, **values):
        data = {**self.fields, **values}
        sig = self.signer.compute_signature(self.cfg.origin + path, data)
        return self.client.post(path, data=data, headers={"X-Twilio-Signature": sig})

    def step(self, digit=None):
        p = self.post(self.path, **({} if digit is None else {"Digits": digit}))
        assert p.status_code == 200
        assert p.headers["cache-control"] == "no-store"
        self.xml = ET.fromstring(p.content)
        assert self.xml.tag == "Response"
        gather = self.xml.find("Gather")
        if gather is not None:
            assert gather.get("input") == "dtmf" and gather.get("finishOnKey") == ""
            assert gather.get("actionOnEmptyResult") == "true"
            assert gather.get("method") == "POST"
            url = gather.get("action")
            assert url.startswith(self.cfg.origin + "/voice/step/")
            self.path = urlsplit(url).path
        else:
            assert self.xml.find("Hangup") is not None
            self.path = None
        return " ".join(self.xml.itertext())

    def keys(self, digits):
        for digit in digits:
            text = self.step(digit)
        return text

    def connect(self, lang, code, pin):
        greeting = self.step()
        assert "English" in greeting and "हिन्दी" in greeting and "हिंग्लिश" in greeting
        self.step(lang)
        self.step("1")
        assert self.xml.find("Gather").get("numDigits") == "4"
        self.step(code[-4:])
        assert self.xml.find("Gather").get("numDigits") == "6"
        menu = self.step(pin)
        assert pin not in menu
        return menu


@pytest.mark.parametrize(
    "lang,menu,saved,voice",
    [
        ("1", "अपनी मुलाकातें", "बुकिंग पक्की हुई", "hi-IN"),
        ("2", "Check appointments", "Appointment booked", "en-IN"),
        ("3", "अपॉइंटमेंट चेक करें", "अपॉइंटमेंट बुक हो गया", "hi-IN"),
    ],
)
def test_inbound_full_visit_lifecycle(patient, db, inbox, lang, menu, saved, voice):
    login(patient, inbox, RIYA)
    sim = Caller(db)
    assert menu in sim.connect(lang, RIYA, provision(db, RIYA))
    assert sim.xml.find("Gather/Say").get("language") == voice
    assert menu in sim.step("9")
    offer = sim.keys("1411")
    assert ("Dental" if lang == "2" else "दंत") in offer
    assert sim.xml[0].tag == "Say" and sim.xml[1].tag == "Gather"
    assert not check(patient)
    action = sim.path
    assert saved in sim.step("#")
    assert sim.post(action, Digits="#").content == ET.tostring(
        sim.xml, encoding="utf-8", xml_declaration=True
    )
    first = check(patient)
    assert len(first) == 1
    assert ("Bani Park" if lang == "2" else "बनी पार्क") in sim.keys("*21")
    sim.keys("**3121")
    assert check(patient) == first
    sim.step("#")
    moved = check(patient)
    assert len(moved) == 1 and moved[0]["starts"] != first[0]["starts"]
    sim.keys("*411")
    assert check(patient) == moved
    sim.keys("41#")
    assert check(patient) == []
    assert len(patient.get("/api/me").json()["history"]) == 3
    sim.keys("*0#")
    with db.connect() as c:
        assert c.execute("SELECT count(*) n FROM review_cases").fetchone()["n"] == 1


def test_public_directions_never_enters_patient_menu(db):
    sim = Caller(db)
    sim.step()
    sim.step("2")
    assert "Malviya Nagar" in sim.keys("51")
    sim.keys("**")
    assert "Please try again" in sim.step("0")
    assert "Please try again" in sim.step("4")
    sim.step("#")
    assert sim.path is None


def test_no_caller_id_login_retries_and_revocation(db):
    sim = Caller(db)
    pin = provision(db, A)
    wrong = "0" * 6 if pin != "0" * 6 else "1" * 6
    text = sim.connect("2", A, wrong)
    assert "couldn't verify" in text
    for _ in range(2):
        sim.step(A[-4:])
        sim.step(wrong)
    assert sim.path is None
    again = Caller(db)
    assert "Check appointments" in again.connect("2", A, pin)
    provision(db, A, revoke=True)
    assert "interrupted" in again.step("2")
    assert again.path is None


def test_reject_unsigned_misdirected_and_malformed_webhooks(db):
    sim = Caller(db)
    post = sim.client.post
    assert sim.client.get("/healthz").json() == {"ok": True}
    for url in ["/", "/staff", "/api/me", "/phone", "/docs"]:
        assert sim.client.get(url).status_code == 404
    assert post(sim.path, data=sim.fields).status_code == 403
    for extra in [
        {"AccountSid": "AC" + uuid4().hex},
        {"To": "+12025550987"},
        {"CallSid": "fake"},
        {"Direction": "outbound-api"},
    ]:
        assert sim.post(sim.path, **extra).status_code == 403
    sig = sim.signer.compute_signature(sim.cfg.origin + sim.path, sim.fields)
    assert (
        post(
            sim.path,
            data={**sim.fields, "Digits": "#"},
            headers={"X-Twilio-Signature": sig},
        ).status_code
        == 403
    )
    assert sim.post(sim.path + "?extra=1").status_code == 403
    assert sim.post("/voice/status", CallStatus="completed").content == b""
    assert sim.post(sim.path, Large="X" * 18000).status_code == 403
    with pytest.raises(ValueError):
        Settings("http://insecure.test", sim.cfg.account, sim.cfg.token, sim.cfg.number)


def test_hangup_before_confirmation_and_cross_call_replay(patient, db, inbox):
    login(patient, inbox, A)
    before = check(patient)
    sim = Caller(db)
    sim.connect("2", A, provision(db, A))
    sim.keys("41")
    action = sim.path
    assert b"Hangup" in sim.post(action, CallSid="CA" + uuid4().hex, Digits="#").content
    assert b"Hangup" in sim.post(action, From="+12025550000", Digits="#").content
    assert sim.post("/voice/status", CallStatus="completed").status_code == 204
    assert b"Hangup" in sim.post(action, Digits="#").content
    assert check(patient) == before
    assert patient.get("/api/voice").json() is None


def test_silence_and_invalid_input_close_safely(db):
    sim = Caller(db)
    sim.step()
    assert "Please try again" in sim.step("")
    sim.step("999")
    sim.step()
    assert sim.path is None


def test_slot_disappears_before_hash(db, inbox, patient):
    login(patient, inbox, RIYA)
    sim = Caller(db)
    sim.connect("2", RIYA, provision(db, RIYA))
    sim.keys("1211")
    policy(db, "lose")
    assert "Offer changed" in sim.step("#")
    sim.step("#")
    assert check(patient) == []


def test_concurrent_provider_retries_write_once(patient, db, inbox):
    login(patient, inbox, RIYA)
    sim = Caller(db)
    sim.connect("2", RIYA, provision(db, RIYA))
    sim.keys("1111")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda k: sim.post(sim.path, Digits=k).content, "##"))
    assert results[0] == results[1] and b"Appointment booked" in results[0]
    assert len(check(patient)) == 1


def test_rehearsal_only_accepts_its_own_practice_card(patient, inbox, db):
    login(patient, inbox, A)
    sim = patient.post("/api/phone/dial", json={"channel": "line"}).json()

    def step(digits):
        nonlocal sim
        path = "key" if len(digits) == 1 else "entry"
        field = "digit" if len(digits) == 1 else "digits"
        r = patient.post(
            "/api/phone/" + path,
            json={"call": sim["call"], "sequence": sim["sequence"], field: digits},
        )
        assert r.status_code == 200
        sim = r.json()

    step("3")
    step("1")
    pin = sim["practice"]
    step(RIYA[-4:])
    step(pin)
    assert not sim["verified"]
    step(A[-4:])
    step(pin)
    assert sim["verified"] and "practice" not in sim
    carrier = Caller(db)
    assert "couldn't verify" in carrier.connect("2", A, pin)
