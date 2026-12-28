"""Replay Exotel's form POST and follow each returned ExoML action."""

import secrets
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from server.india import Trial, make_trial, national
from tests.test_portal import login
from tests.test_scheduling import check


class IndiaCall:
    def __init__(self, db):
        self.cfg = Trial("https://trial.example.org", secrets.token_urlsafe(32))
        self.client = TestClient(make_trial(db, self.cfg), base_url=self.cfg.origin)
        self.fields = {
            "AccountSid": "demo_sid",
            "CallSid": uuid4().hex,
            "CallFrom": "+919000000001",
            "CallTo": "08000000001",
            "Direction": "inbound",
            "CallStatus": "in-progress",
        }
        self.path = "/voice/incoming/" + self.cfg.tag(
            "exotel|demo_sid|8000000001|9000000001"
        )

    def post(self, path, **values):
        return self.client.post(path, data={**self.fields, **values})

    def step(self, digit=None):
        response = self.post(
            self.path, **({} if digit is None else {"DigitsPressed": digit})
        )
        assert (
            response.status_code == 200
            and response.headers["cache-control"] == "no-store"
        )
        assert response.headers["content-type"].startswith("text/xml")
        root = self.root = ET.fromstring(response.content)
        assert root.tag == "Response" and root[-1].tag == "Hangup"
        for say in root.iter("Say"):
            assert say.get("language") in ("en", "hi") and say.get("voice") == "woman"
        gather = root.find("Gather")
        if gather is None:
            self.path = None
        else:
            assert set(gather.attrib) == {
                "numDigits",
                "finishOnKey",
                "timeout",
                "method",
                "action",
            }
            assert gather.get("method") == "POST" and gather.get("finishOnKey") == ""
            assert gather.get("action").startswith(self.cfg.origin + "/voice/step/")
            self.path = urlsplit(gather.get("action")).path
        return " ".join(root.itertext())

    def keys(self, digits):
        for key in digits:
            text = self.step(key)
        return text


@pytest.mark.parametrize(
    "lang,menu,saved",
    [
        ("1", "अपनी मुलाकातें", "बुकिंग पक्की हुई"),
        ("2", "Check appointments", "Appointment booked"),
        ("3", "अपॉइंटमेंट चेक करें", "अपॉइंटमेंट बुक हो गया"),
    ],
)
def test_india_demo(db, patient, inbox, lang, menu, saved):
    login(patient, inbox)
    before = check(patient)
    call = IndiaCall(db)
    assert "English" in call.step()
    assert "हिन्दी" in " ".join(call.root.itertext())
    assert [s.get("language") for s in call.root.iter("Say")] == ["hi", "en", "hi"]
    assert ("Malviya" if lang == "2" else "मालवीय") in call.keys(lang + "51")
    call.keys("**1")
    assert call.root.find("Gather").get("numDigits") == "4"
    call.step("1042")
    assert call.root.find("Gather").get("numDigits") == "6"
    assert menu in call.step(call.cfg.demo_pin())
    assert ("Dental" if lang == "2" else "दंत") in call.keys("1411")
    assert call.root[0].tag == "Say" and call.root[1].tag == "Gather"
    assert check(patient) == before
    action = call.path
    assert saved in call.step("#")
    assert call.post(action, DigitsPressed="#").content == ET.tostring(
        call.root, encoding="utf-8", xml_declaration=True
    )
    booked = check(patient)
    assert len(booked) == len(before) + 1
    call.keys("*3121")
    assert check(patient) == booked
    call.step("#")
    moved = check(patient)
    assert moved != booked and len(moved) == len(booked)
    call.keys("*41")
    assert check(patient) == moved
    call.step("#")
    assert len(check(patient)) == len(before)


def test_india_private_link_and_no_portal(db):
    call = IndiaCall(db)
    assert call.client.get("/healthz").json() == {"ok": True}
    for path in ("/", "/india.js"):
        page = call.client.get(path)
        assert page.status_code == 200
        assert call.cfg.key not in page.text and call.path not in page.text
        assert "connect-src 'none'" in page.headers["content-security-policy"]
    for path in ("/staff", "/api/me", "/phone", "/docs", "/openapi.json"):
        assert call.client.get(path).status_code == 404
    for change in [
        {"AccountSid": "other"},
        {"CallFrom": "+919000000002"},
        {"CallTo": "08000000002"},
        {"Direction": "outbound"},
        {"DigitsPressed": "#"},
        {"CallSid": ""},
        {"extra": "a" * 17000},
    ]:
        assert call.post(call.path, **change).status_code == 403
    assert call.post(call.path + "?spoof=1").status_code == 403
    assert call.post("/voice/incoming/" + "c" * 64).status_code == 403
    assert call.post("/voice/incoming").status_code == 404
    call.step()
    for spoof in (
        {"CallFrom": "+919000000002"},
        {"CallSid": uuid4().hex},
        {"AccountSid": "other"},
    ):
        assert b"Hangup" in call.post(call.path, DigitsPressed="1", **spoof).content
        assert b"Gather" not in call.post(call.path, DigitsPressed="1", **spoof).content
    call.keys("21")
    call.step("1042")
    wrong = str((int(call.cfg.demo_pin()) + 1) % 1000000).zfill(6)
    assert "couldn't verify" in call.step(wrong)


def test_trial_requires_https_and_valid_key(monkeypatch):
    assert national("+91 80-0000-0001") == national("08000000001") == "8000000001"
    assert national("+1 202 555 0123") == national("anonymous") == ""
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://trial.example.org/")
    monkeypatch.setenv("MEDIVO_SETUP_KEY", secrets.token_urlsafe(32))
    cfg = Trial.load()
    assert cfg.origin == "https://trial.example.org"
    assert cfg.key not in repr(cfg)
    with pytest.raises(ValueError):
        Trial("http://example.org", cfg.key)
    with pytest.raises(ValueError):
        Trial(cfg.origin, "")
