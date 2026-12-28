"""Replay Exotel's form POST and follow each returned ExoML action."""

import io
import secrets
import wave
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from server import india_audio as audio
from server import india_prompts as scripts
from server.india import Trial, make_trial, national
from server.line import provision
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
        assert root.find(".//Say") is None, "unexpected carrier voice"
        self.urls = [el.text for el in root.iter("Play")]
        assert self.urls
        self.tracks = []
        for url in self.urls:
            assert url.startswith(self.cfg.origin + "/media/") and url.endswith(".wav")
            assert self.cfg.key not in url and self.fields["CallFrom"] not in url
            r = self.client.get(url)
            assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
            assert r.headers["content-type"] == "audio/wav"
            with wave.open(io.BytesIO(r.content)) as stream:
                assert stream.getparams()[:3] == (1, 2, 8000)
                assert stream.getnframes() > 2000 and any(
                    stream.readframes(stream.getnframes())
                )
            self.tracks.append(r.content)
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
        return b"".join(self.tracks)

    def keys(self, digits):
        for key in digits:
            text = self.step(key)
        return text


@pytest.mark.parametrize("lang,mode", [("1", "hi"), ("2", "en"), ("3", "mix")])
def test_india_demo(db, patient, inbox, lang, mode):
    login(patient, inbox)
    before = check(patient)
    call = IndiaCall(db)
    w = scripts.WORDS[mode]

    def sound(k):
        return audio.clip(scripts.voice(mode), w[k])

    assert call.step() == audio.wav(audio.greeting())
    assert call.root.find("Gather/Play") is not None
    assert sound("welcome") in call.step(lang)
    assert sound("guide_scan") in call.keys("51")
    assert sound("member") in call.keys("**1")
    assert call.root.find("Gather").get("numDigits") == "4"
    assert sound("pin") in call.step("1042")
    assert call.root.find("Gather").get("numDigits") == "6"
    assert sound("menu") in call.step(call.cfg.demo_pin())
    assert sound("dental") in call.keys("1411")
    assert call.root[0].tag == "Play" and call.root[1].tag == "Gather"
    assert sound("offer") in call.tracks[0] and sound("who_D") in call.tracks[0]
    assert sound("approve") not in call.tracks[0] and sound("approve") in call.tracks[1]
    assert check(patient) == before
    action = call.path
    old_audio = call.urls
    assert sound("confirmed") in call.step("#")
    for url in old_audio:
        assert call.client.get(url).status_code == 404
    assert call.post(action, DigitsPressed="#").content == ET.tostring(
        call.root, encoding="utf-8", xml_declaration=True
    )
    booked = check(patient)
    assert len(booked) == len(before) + 1
    new = next(v for v in booked if v not in before)
    for word in scripts.visit(new, mode):
        assert audio.clip(scripts.voice(mode), word) in call.tracks[0]
    call.keys("*3121")
    assert sound("old") in call.tracks[0] and sound("new") in call.tracks[0]
    assert sound("approve_move") in call.tracks[1]
    assert check(patient) == booked
    assert sound("rescheduled") in call.step("#")
    moved = check(patient)
    assert moved != booked and len(moved) == len(booked)
    call.keys("*41")
    assert (
        sound("release") in call.tracks[0] and sound("approve_cancel") in call.tracks[1]
    )
    assert check(patient) == moved
    assert sound("cancelled") in call.step("#")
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
    assert audio.clip("en", scripts.WORDS["en"]["retry"]) in call.step(wrong)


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


def test_media_lifetime_and_downloads(db, monkeypatch):
    call = IndiaCall(db)
    data = call.step()
    url = call.urls[0]
    client = call.client
    head = client.head(url)
    assert head.status_code == 200 and not head.content
    assert int(head.headers["content-length"]) == len(data)
    for span, part in [("0-43", data[:44]), ("100-", data[100:]), ("-8", data[-8:])]:
        r = client.get(url, headers={"Range": "bytes=" + span})
        assert r.status_code == 206 and r.content == part
    assert client.get(url, headers={"Range": "bytes=9000000-"}).status_code == 416
    assert client.get(url + "?other=1").status_code == 404
    assert client.get("/media/" + "a" * 32 + ".wav").status_code == 404
    assert client.get("/samples/welcome.wav").content == data
    assert client.get("/samples/private.wav").status_code == 404
    for digit, mode in [("1", "hi"), ("2", "en"), ("3", "mix")]:
        assert client.get("/samples/" + mode + ".wav").content == call.step(digit)
        call.step("*")
    assert client.get(url).status_code == 404
    current = call.urls[0]
    now = audio.monotonic()
    monkeypatch.setattr(audio, "monotonic", lambda: now + audio.LIFETIME + 1)
    assert client.get(current).status_code == 404


def test_private_media_revocation_and_repeat(db):
    call = IndiaCall(db)
    call.step()
    call.keys("21")
    call.step("1042")
    call.step(call.cfg.demo_pin())
    listing = call.step("2")
    old = call.urls[0]
    assert call.step("9") == listing and call.client.get(old).status_code == 404
    assert audio.clip("en", scripts.WORDS["en"]["guide_scan"]) in call.step("1")
    current = call.urls[0]
    provision(db, "MV-1042", revoke=True)
    assert call.client.get(current).status_code == 404
    assert audio.clip("en", scripts.WORDS["en"]["interrupted"]) in call.step("*")
    assert call.path is None


def test_voice_language_switch_menu_pages_and_help(db):
    call = IndiaCall(db)
    call.step()
    call.keys("11")
    call.step("1042")
    call.step(call.cfg.demo_pin())
    for lang in ("mix", "en", "hi"):
        assert audio.clip(
            scripts.voice(lang), scripts.WORDS[lang]["menu"]
        ) in call.step("8")
    call.keys("11")
    assert audio.clip("hi", scripts.WORDS["hi"]["previous"]) in call.step("7")
    assert audio.clip("hi", scripts.WORDS["hi"]["more"]) in call.step("6")
    call.step("0")
    assert audio.clip("hi", scripts.WORDS["hi"]["help"]) in call.tracks[0]
    assert audio.clip("hi", scripts.WORDS["hi"]["send"]) in call.tracks[1]
    assert audio.clip("hi", scripts.WORDS["hi"]["staff"]) in call.step("#")


def test_missing_bank_falls_back_to_complete_exoml(db, monkeypatch):
    call = IndiaCall(db)

    def unavailable(*_):
        raise OSError

    monkeypatch.setattr(audio, "clip", unavailable)
    root = ET.fromstring(call.post(call.path).content)
    assert root.find(".//Play") is None
    assert [s.get("language") for s in root.iter("Say")] == ["hi", "en", "hi"]
    assert root.find("Gather").get("numDigits") == "1"


def test_phone_library_contains_only_approved_complete_pcm():
    from deploy.voice.render_calls import vocabulary
    from server.voice_bank import key

    for lang in ("hi", "en"):
        words = set(vocabulary(lang))
        bank = audio.archive(lang)
        assert bank.testzip() is None
        assert set(bank.namelist()) == {key(lang, t).split(".")[0] for t in words}
        for phrase in words:
            data = audio.clip(lang, phrase)
            assert len(data) % 2 == 0 and any(data)


def test_bad_input_and_closing_message(db):
    call = IndiaCall(db)
    call.step()
    call.step("3")
    for _ in range(2):
        call.step("6")
        assert audio.clip("hi", scripts.WORDS["mix"]["again"]) in call.tracks[0]
        assert audio.clip("hi", scripts.WORDS["mix"]["welcome"]) in call.tracks[1]
    old = call.urls[1]
    assert audio.clip("hi", scripts.WORDS["mix"]["interrupted"]) in call.step("6")
    assert call.path is None and call.client.get(old).status_code == 404
