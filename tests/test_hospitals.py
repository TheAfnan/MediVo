"""Phase 10A. Same signed-in portal endpoints used for speech and forms."""

from datetime import date, timedelta
from urllib.parse import urlparse

import pytest

from server.hospital_data import FACILITIES, REGISTRATION
from server.hospitals import plan
from tests import test_public_portal as portal
from tests.test_public_portal import enter, visitor
from tests.test_scheduling import ask, check, turn

clinics = portal.clinics
site = portal.site


def patient(site):
    p = visitor(site)
    enter(p)
    return p


def test_sources():
    assert len(FACILITIES) == 9 and len({r["city"] for r in FACILITIES.values()}) == 5
    for key, r in FACILITIES.items():
        assert r["address"] and r["hindi"] and r["sources"]
        for url in r["sources"].values():
            parsed = urlparse(url)
            assert parsed.scheme == "https" and parsed.hostname in {
                "www.centreforsight.net",
                "www.manipalhospitals.com",
                "gnec.delhi.gov.in",
                "maids.delhi.gov.in",
                "aravind.org",
                "www.aiims.edu",
            }
        if key not in REGISTRATION:
            assert plan(key, "2027-01-02", "09:00") == {"status": "unknown"}


@pytest.mark.parametrize(
    "key,day,at,want",
    [
        ("gnec", "2027-01-02", "08:29", "early"),
        ("gnec", "2027-01-02", "08:30", "within"),
        ("gnec", "2027-01-02", "10:59", "within"),
        ("gnec", "2027-01-02", "11:00", "late"),
        ("gnec", "2027-01-04", "11:00", "within"),
        ("gnec", "2027-01-03", "09:00", "unlisted"),
        ("maids", "2027-01-02", "10:30", "late"),
        ("maids", "2027-01-02", "10:29", "within"),
        ("maids", "2027-01-03", "09:00", "unlisted"),
    ],
)
def test_windows(key, day, at, want):
    result = plan(key, day, at)
    assert result["status"] == want
    if want in ("late", "unlisted"):
        assert result["nextDate"] == "2027-01-04"


@pytest.mark.parametrize(
    "mode,question,when,after,deny",
    [
        (
            "en",
            "Find an eye hospital in Delhi",
            "Saturday at ten in the morning",
            "Saturday at eleven AM",
            "Book it",
        ),
        (
            "hi",
            "दिल्ली में आँखों का अस्पताल बताइए",
            "शनिवार सुबह दस बजे",
            "शनिवार को सुबह ग्यारह बजे",
            "अपॉइंटमेंट बुक करें",
        ),
        (
            "mix",
            "Delhi mein eye hospital dikhao",
            "Saturday subah das baje",
            "Saturday subah 11 baje",
            "haan book kar do",
        ),
        (
            "mix",
            "दिल्ली में आई हॉस्पिटल दिखाओ",
            "सैटरडे सुबह 10 बजे",
            "सैटरडे सुबह 11 बजे",
            "हाँ बुक कर दो",
        ),
    ],
)
def test_hospital_call(site, mode, question, when, after, deny):
    p = patient(site)
    original = check(p)
    d = turn(p, question, mode=mode, first_dictation=True)
    assert d["answer"]["ids"] == ["gnec"] and d["answer"]["stage"] == "detail"
    for text, state in [(when, "within"), (after, "late")]:
        d = turn(p, text, d, mode=mode)
        assert d["lang"] == mode and d["answer"]["plan"]["status"] == state, d[
            "message"
        ]
        assert p.get("/api/voice").json() == d
        body = {k: d[k] for k in ("lang", "task_id", "version", "reply")}
        r = p.post(
            "/api/voice/speak", json=body, headers={"accept": "application/json"}
        )
        assert r.json()["message"] == d["message"]
    stale = d
    d = turn(p, deny, d, mode=mode)
    assert d["answer"]["stage"] == "readonly"
    assert ask(p, deny, stale, mode=mode).status_code == 409
    assert check(p) == original


@pytest.mark.parametrize(
    "question,ids",
    [
        ("जयपुर में आँखों के अस्पताल", ["malviya", "vaishali"]),
        ("Malviya Nagar eye hospital", ["malviya"]),
        ("दिल्ली में दाँतों का अस्पताल", ["maids"]),
        ("Dental hospital Delhi", ["maids"]),
        ("अरविंद आई हॉस्पिटल चेन्नई", ["chennai"]),
        ("Coimbatore eye hospital", ["coimbatore"]),
        ("Madurai mein hospital", ["madurai"]),
        ("AIIMS Delhi OPD", ["aiims"]),
        ("Manipal Hospital Jaipur", ["manipal"]),
        ("Mumbai hospital", []),
        ("Apollo hospital in Delhi", []),
        ("Jaipur dental hospitals", []),
        ("AIIMS Jaipur", []),
    ],
)
def test_city_care(site, question, ids):
    p = patient(site)
    a = turn(p, question)["answer"]
    assert a["kind"] == "hospitals" and a["ids"] == ids
    if not ids:
        assert a["stage"] == "missing"


def test_followups(site):
    p = patient(site)
    d = turn(p, "Find a hospital")
    d = turn(p, "Jaipur", d)
    d = turn(p, "eye care", d)
    assert d["answer"]["ids"] == ["malviya", "vaishali"]
    d = turn(p, "second one", d)
    assert d["answer"]["ids"] == ["vaishali"]
    d = turn(p, "What is the phone number?", d)
    assert "18001200477" in d["message"].replace(" ", "")
    d = turn(p, "Saturday at 10 AM", d)
    assert d["answer"]["plan"]["status"] == "unknown"
    d = turn(p, "दिल्ली में आँखों का अस्पताल", d)
    d = turn(p, "Saturday at 10", d)
    assert "pending" in d["answer"]
    d = turn(p, "AM", d)
    assert d["answer"]["plan"]["status"] == "within"
    d = turn(p, "yesterday in the morning", d)
    assert d["answer"]["stage"] == "invalid" and d["answer"]["date"] == ""
    assert not d["answer"]["arrival"]
    d = turn(p, "I will arrive on Saturday at ten A M", d)
    assert d["answer"]["plan"]["status"] == "within"
    d = turn(p, "Udaipur eye hospital", d)
    assert d["answer"]["stage"] == "missing" and not d["answer"]["ids"]
    d = turn(p, "Find an eye hospital", d)
    assert d["answer"]["stage"] == "browse" and d["answer"]["care"] == "Eye care"
    d = turn(p, "Delhi", d)
    assert d["answer"]["ids"] == ["gnec"]
    assert turn(p, "What medicine should I take?", d)["reply"] == "clinical"


def test_form(site):
    p = patient(site)
    d = turn(p, "hospitals", action="begin")
    assert len(d["answer"]["catalog"]) == 9
    assert ask(p, "gnec", action="hospital").status_code == 409
    day = (date.today() + timedelta(days=4)).isoformat()
    for key, at, stage in [
        ("gnec", "27:03", "invalid"),
        ("invented", "10:00", "missing"),
        ("maids", "11:38", "detail"),
    ]:
        d = turn(p, key, d, action="hospital", opd_date=day, opd_time=at)
        assert d["answer"]["stage"] == stage
    assert d["answer"]["arrival"] == "11:38"


@pytest.mark.parametrize("lang", ["hi", "en"])
def test_offline_hospital_prompts(lang):
    from deploy.portal.render_voices import opd_entries
    from server import hospitals, narration, voice_bank

    offline = voice_bank.archive("opd-" + lang)
    keys = {voice_bank.key(lang, value) for value in opd_entries(lang)}
    assert keys == set(offline.namelist())
    assert offline.testzip() is None
    for mode in [0] if lang == "en" else [1, 2]:
        a = {
            "ids": ["gnec"],
            "stage": "detail",
            "date": "2027-01-02",
            "plan": plan("gnec", "2027-01-02", "10:00"),
        }
        message = hospitals.describe(a, mode)
        parts = [v for v, _ in narration.pieces(message, mode == 0)]
        assert (
            "eight thirty in the morning" if mode == 0 else "सुबह साढ़े आठ बजे"
        ) in parts
        assert ("eleven in the morning" if mode == 0 else "सुबह ग्यारह बजे") in parts
        wav = voice_bank.assembled(message, lang)
        assert wav and wav.startswith(b"RIFF") and len(wav) > 44100
