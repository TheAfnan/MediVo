"""Phase 10C. Real destinations are separate from the practice calendar."""

from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from server import booking_portals as routes
from server import hospitals, voice_bank
from tests import test_public_portal as portal
from tests.test_hospitals import patient
from tests.test_scheduling import ask, check, turn

site = portal.site
clinics = portal.clinics

CASES = [
    ("en", "Book an appointment at GMCH Chandigarh.", "chandigarh", "Open the portal."),
    ("hi", "ऋषिकेश में एम्स का अपॉइंटमेंट बुक करो।", "rishikesh", "पोर्टल खोलो।"),
    ("mix", "दिल्ली एम्स का अपॉइंटमेंट बुक करो।", "aiims", "पोर्टल ओपन करो।"),
    ("mix", "Jaipur Manipal mein appointment book karo", "manipal", "portal khol do"),
    ("hi", "मौलाना आजाद में बुकिंग लिंक", "maids", "पोर्टल खोल दीजिए"),
    ("en", "Book at SSKM", "sskm", "Open website"),
    ("en", "Book an appointment at Guru Nanak", "gnec", "Open booking link"),
]


@pytest.mark.parametrize("mode,query,key,command", CASES)
def test_actual_conversation(site, mode, query, key, command):
    p = patient(site)
    before = check(p)
    d = turn(p, query, mode=mode, first_dictation=True)
    offer = d["answer"]
    assert offer["stage"] == "portal" and offer["ids"] == [key]
    assert offer["portal"] == routes.ROUTES[key]
    assert d["lang"] == mode and "http" not in d["message"]
    assert ask(p, command, mode=mode).status_code == 409
    opened = turn(p, command, d, mode=mode)
    assert opened["answer"]["stage"] == "handoff"
    assert opened["answer"]["portal"] == offer["portal"]
    assert ask(p, command, d, mode=mode).status_code == 409
    assert check(p) == before


def reply(text, old=None, mode="en"):
    result = hospitals.run(
        {},
        old or {},
        SimpleNamespace(action="send", mode=mode, text=text, task_id="x", version=2),
    )
    assert result
    return result[0]["answer"]


@pytest.mark.parametrize("mode", ["en", "hi", "mix"])
@pytest.mark.parametrize("key", hospitals.FACILITIES)
def test_every_route_and_recording(key, mode):
    a = reply(
        {"en": "Book it", "hi": "अपॉइंटमेंट बुक करें", "mix": "book karo"}[mode],
        {"kind": "hospitals", "ids": [key]},
        mode,
    )
    link = hospitals.project(a)["portal"]
    assert a["ids"] == [key]
    if key == "goa" or (key.startswith("lko-") and key not in routes.ROUTES):
        assert link is None and a["stage"] == "onsite"
    else:
        assert a["stage"] == "portal"
        assert link == routes.ROUTES[key]
        url = urlsplit(link["url"])
        assert url.scheme == "https" and not url.username and not url.fragment
        assert url.query == ("A=0" if key == "sskm" else "")
        assert url.hostname in {
            "bansaraeyecare.com",
            "dorikahospital.com",
            "nirmalhospitals.com",
            "parthadental.com",
            "redkarhospital.com",
            "timeshospital.in",
            "vyashospital.in",
            "www.bchtezpur.org",
            "www.childandeyehospitaldeoghar.com",
            "www.nrias.ac.in",
            "www.vinayakhospitaldeoghar.com",
            "ors.gov.in",
            "www.manipalhospitals.com",
            "www.centreforsight.net",
            "aravind.org",
            "www.aiimsbilaspur.edu.in",
            "onlinehmis.wbhealth.gov.in",
            "www.eyeqindia.com",
            "www.asgeyehospital.com",
            "www.dragarwal.com",
            "www.maxhealthcare.in",
            "care.medanta.org",
        }
        assert link["source"].startswith("https://")
        assert link["checked"]
    i = ["en", "hi", "mix"].index(mode)
    message = hospitals.describe(a, i)
    assert message.startswith(hospitals.FACILITIES[key]["hindi" if i else "name"])
    wav = voice_bank.assembled(message, "hi" if i else "en")
    assert wav and wav.startswith(b"RIFF") and len(wav) > 44100


@pytest.mark.parametrize(
    "words",
    [
        "yes",
        "हाँ",
        "haan",
        "never open the portal",
        "no",
        "do not open the portal",
        "पोर्टल मत खोलो",
        "portal nahi kholna",
        "open portal and book it",
        "open portal https://example.org",
        "portal 123456",
        "cancel my appointment",
        "reschedule it",
        "check my booking",
        "open portal at Manipal Jaipur",
    ],
)
def test_no_implicit_navigation(words):
    a = reply("Book at AIIMS Delhi")
    assert reply(words, a)["stage"] != "handoff"


def test_choose_or_clarify():
    assert reply("Open the portal")["stage"] == "browse"
    a = reply("Book AIIMS appointment")
    assert a["stage"] == "browse" and not a["ids"]
    assert reply("Deoghar", a)["stage"] == "portal"
    a = reply("Jaipur mein eye hospital book karo")
    assert a["stage"] == "choose" and not hospitals.project(a)["portal"]
    b = reply("second one", a)
    assert b["ids"] == ["vaishali"] and b["stage"] == "portal"
    assert hospitals.project(b)["portal"]["kind"] == "request"
    for word in ("no", "पोर्टल मत खोलो", "portal mat kholo"):
        closed = reply(word, b)
        assert closed["stage"] == "declined"
        assert reply("Open portal", closed)["stage"] != "handoff"
    changed = reply("Book an appointment in Chennai", b)
    assert changed["stage"] == "choose" and not hospitals.project(changed)["portal"]
    chosen = reply("Aravind Chennai", changed)
    assert hospitals.project(chosen)["portal"]["kind"] == "preregister"
    assert reply("book appointment in Mumbai", b)["stage"] == "missing"
    assert reply("Book at Apollo Hospital Delhi", b)["stage"] == "missing"
    assert reply("Cancel my booking at AIIMS", b)["stage"] == "readonly"


def test_switch_cannot_follow_stale_offer(site):
    p = patient(site)
    original = check(p)
    a = turn(p, "Book AIIMS Delhi")
    b = turn(p, "Book at Manipal Jaipur", a)
    assert ask(p, "Open portal", a).status_code == 409
    assert b["answer"]["portal"]["kind"] == "doctors"
    c = turn(p, "Don't open the portal", b)
    assert c["answer"]["stage"] == "declined"
    assert check(p) == original
