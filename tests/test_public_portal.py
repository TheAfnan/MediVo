from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from server.db import ROOT
from server.portal import Clinics, portal
from tests.test_follow import P, R, allow, mine
from tests.test_scheduling import answer, check, turn

ORIGIN = "https://trial-portal.onrender.com"


@pytest.fixture(scope="module")
def clinics():
    return Clinics(ROOT / ".test-public")


@pytest.fixture
def site(clinics, monkeypatch):
    monkeypatch.setenv("MEDIVO_ORIGIN", ORIGIN)
    monkeypatch.delenv("CODEX_PREVIEW_HOST", raising=False)
    return portal(clinics, 10000)


def visitor(site):
    return TestClient(
        site, base_url=ORIGIN, headers={"x-medivo": "1", "origin": ORIGIN}
    )


def enter(p, code="1042"):
    demo = p.get("/api/demo")
    assert demo.json()["publicDemo"]
    assert p.post("/api/demo/start", json={"patient": "MV-" + code}).is_success
    assert p.get("/api/me").json()["patient"]["code"] == "MV-" + code
    assert p.get("/api/demo").json()["signedIn"]


def test_origin_and_boundaries(site):
    a = visitor(site)
    assert a.get("/healthz").json() == {"ok": True}
    assert (
        a.get("/api/demo", headers={"origin": "https://unknown.example"}).status_code
        == 403
    )
    assert a.get("/api/me").status_code == 401
    enter(a)
    for url in ("/staff", "/api/staff", "/inbox", "/api/inbox", "/api/staff/demo"):
        assert a.get(url).status_code == 404
    assert a.post("/api/demo/start", json={"patient": "MV-9999"}).status_code == 403
    assert a.post("/api/voice/transcribe", content=b"audio").status_code == 415


def test_isolated_visits_and_reminder(site):
    a, b = visitor(site), visitor(site)
    enter(a, "2086")
    enter(b, "2086")
    assert check(a)[0]["id"] != check(b)[0]["id"]
    ticket = allow(a, R)
    path = "/api/follow/" + ticket["id"] + "/preview"
    assert b.post(path, json={}).status_code == 409
    assert a.post(path, json={}).status_code == 200
    assert mine(a)[0]["stage"] == "delivered" and not mine(b)
    assert a.post(path, json={}).status_code == 409


def test_cross_browser_single_use(site):
    a, b = visitor(site), visitor(site)
    enter(a, "2086")
    ticket = allow(a, P, "active")
    assert len(ticket["demoPin"]) == 8
    data = {"id": ticket["id"], "helper": "kavya", "pin": ticket["demoPin"]}
    path = "/api/pickup/redeem"
    assert b.post(path, json={**data, "id": str(uuid4())}).status_code == 403
    assert b.post(path, json={**data, "helper": "dev"}).status_code == 403
    assert b.post(path, json=data).json()["gate"] == "Gate 2"
    assert b.post(path, json=data).status_code == 403
    assert b.get("/api/me").status_code == 401
    assert mine(a)[0]["stage"] == "used"


@pytest.mark.parametrize(
    "lang,text,confirm",
    [
        ("en", "Book an eye scan tomorrow morning", "Yes, confirm."),
        ("hi", "कल सुबह आँखों का स्कैन बुक करें", "हाँ"),
        ("mix", "Kal subah eye scan book kar do", "haan confirm kar do"),
    ],
)
def test_public_appointments(site, lang, text, confirm):
    p = visitor(site)
    enter(p, "3010")
    d = turn(p, text)
    assert d["lang"] == lang
    answer(d, "offer")
    assert not check(p)
    answer(turn(p, confirm, d), "saved")
    assert len(check(p)) == 1
    assert p.post("/api/logout", json={}).is_success
    enter(p)
    assert len(check(p)) == 2
    p.post("/api/logout", json={})
    enter(p, "3010")
    assert len(check(p)) == 1


def test_private_audio_boundary(site, monkeypatch):
    from subprocess import CompletedProcess

    from server import portal_speech, speech

    p = visitor(site)
    p.get("/api/demo")
    url = "/api/voice/transcribe?mode=hi"

    def post(wav):
        return p.post(url, content=wav, headers={"content-type": "audio/wav"})

    raw = (ROOT / "tests/fixtures/clinic1.wav").read_bytes()
    assert post(raw).status_code == 401
    enter(p)
    monkeypatch.setenv("MEDIVO_PORTAL_SPEECH", "1")
    assert post(b"bad audio").status_code == 415
    assert post(raw[:44] + bytes(len(raw) - 44)).json()["error"] == "silence"
    assert post(bytes(810001)).status_code == 413
    before = check(p)

    def recognize(args, data, timeout):
        assert args[2] == "hi" and len(data) == (len(raw) - 44) * 2
        return CompletedProcess(args, 0, "hi -0.25 0.04\nआईखो का विबाग कहाँ है".encode())

    monkeypatch.setattr(portal_speech, "run", recognize)
    r = post(raw)
    assert r.json() == {
        "language": "hi",
        "text": "आँखों का विभाग कहाँ है",
        "uncertain": True,
    }
    assert r.headers["cache-control"] == "no-store"
    assert p.get("/api/voice").json() is None and check(p) == before
    assert p.get("/whisper/dictation.js").status_code == 404
    assert "wasm-unsafe-eval" not in p.get("/").headers["content-security-policy"]
    with pytest.raises(speech.SpeechError):
        portal_speech.caption(b"hi -1.2 0.02\n yes", "auto")


@pytest.mark.parametrize(
    "mode,words,expected",
    [
        ("auto", "Book an eye scan tomorrow at 10:15", "en"),
        ("auto", "मेरी पिछली मुला कात दिखाएँ", "hi"),
        ("auto", "आई क्लिनिक कहाँ है", "mix"),
        ("mix", "Mera review 10:45 cancel mat karo", "mix"),
    ],
)
def test_reviewable_caption(mode, words, expected):
    import re

    from server.portal_speech import caption

    data = caption(("hi -0.25 0.02\n" + words).encode(), mode)
    assert data["language"] == expected
    assert data["uncertain"]
    assert re.findall(r"\d+", data["text"]) == re.findall(r"\d+", words)
    if "mat" in words:
        assert "mat" in data["text"]


def test_device_voice_must_be_current(site):
    p = visitor(site)
    enter(p, "3010")
    d = turn(p, "Book an eye scan tomorrow morning")
    body = {key: d[key] for key in ("task_id", "version", "lang", "reply")}

    def read():
        return p.post(
            "/api/voice/speak", json=body, headers={"accept": "application/json"}
        )

    r = read()
    assert r.json() == {"message": d["message"]}
    assert r.headers["cache-control"] == "no-store"
    turn(p, "No", d)
    assert read().status_code == 409
    p.post("/api/logout", json={})
    assert read().status_code == 401


@pytest.mark.parametrize("word", ["रिमाँँआँदर", "रीमाइंडर", "रिमाइंटर"])
def test_hinglish_reminder_does_not_reschedule(site, word):
    from server.portal_speech import caption

    p = visitor(site)
    enter(p, "2086")
    before = check(p)
    text = caption(f"hi -0.23 0.03\nरिव्यू से एक गन्ता पहले {word} चाहिए".encode(), "auto")
    d = turn(p, text["text"])
    a = answer(d, "offer")
    assert a["topic"] == "reminder" and a["due"][11:16] == "09:45"
    assert d["lang"] == "mix" and check(p) == before and not mine(p)


def test_only_trims_long_quiet_edges():
    import numpy as np

    from server.portal_speech import trim_quiet_edges

    clip = np.zeros(160000, dtype="float32")
    clip[32000] = -0.002
    clip[127999] = 0.18
    assert np.array_equal(trim_quiet_edges(clip), clip[25600:134400])
    short = clip[29000:130000]
    assert trim_quiet_edges(short) is short


@pytest.mark.parametrize(
    "mode,request_text,yes",
    [
        ("en", "Book an eye scan tomorrow morning", "Yes, confirm."),
        ("hi", "कल सुबह आँखों का स्कैन बुक करें", "हाँ"),
        ("mix", "Kal subah eye scan book kar do", "haan confirm kar do"),
    ],
)
def test_live_question_does_not_grant_consent(site, mode, request_text, yes):
    from tests.test_scheduling import ask

    p = visitor(site)
    enter(p, "3010")
    d = turn(p, request_text, mode=mode, first_dictation=True)
    answer(d, "offer")
    assert d["lang"] == mode and not check(p)
    # A second tab could have opened the offer before the final result arrived.
    for prior in (None, d):
        assert ask(p, yes, prior, mode=mode, first_dictation=True).status_code == 409
    assert not check(p)
    answer(turn(p, yes, d, mode=mode), "saved")
    assert len(check(p)) == 1


@pytest.mark.parametrize("lang,expected", [("en", "en"), ("hi", "hi"), ("mix", "hi")])
def test_quick_voice_stream(monkeypatch, lang, expected):
    import io
    import subprocess
    import wave

    from server import speech
    from server.portal_speech import speak

    raw = (ROOT / "tests/fixtures/clinic1.wav").read_bytes()

    def render(args, **kwargs):
        assert args[0] == "espeak-ng" and args[args.index("-v") + 1] == expected
        assert kwargs["input"] == b"private sample" and "private sample" not in args
        return subprocess.CompletedProcess(
            args, 0, raw[:4] + bytes(4) + raw[8:40] + bytes(4) + raw[44:]
        )

    monkeypatch.setenv("MEDIVO_QUICK_SPEECH", "1")
    monkeypatch.setattr(subprocess, "run", render)
    wav = speak("private sample", speech.VOICES[expected])
    assert wav == raw
    with wave.open(io.BytesIO(wav)) as stream:
        assert stream.getnframes() == (len(raw) - 44) // 2


@pytest.mark.parametrize("legacy", ["/phone", "/line"])
def test_old_simulator_links_return_to_dashboard(site, legacy):
    p = visitor(site)
    r = p.get(legacy + "?demo=meera", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert not any(route.path.startswith("/api/phone/") for route in site.routes)
    enter(p)
    assert p.post("/api/phone/dial", json={"lang": "en"}).status_code == 404
    assert p.get("/api/voice").json() is None
