"""Phases 10A and 10B. Same signed-in portal endpoints used for speech and forms."""

from datetime import date, timedelta
from urllib.parse import urlparse

import pytest

from server.hospital_data import COUNTER_ONLY, FACILITIES, WEEKLY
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
    assert (
        len(FACILITIES) == 156 and len({r["city"] for r in FACILITIES.values()}) == 15
    )
    branch_addresses = {
        "lko-2050": "https://www.2050healthcare.com/lucknow",
        "lko-vinayak": "https://vinayaksiddhihospital.com/contact.php",
        "lko-trident": (
            "https://www.justdial.com/Lucknow/Trident-Super-Specialty-Neuro-Psychiatric-Hospital-"
            "Rehabilitation-Centre-Near-River-View-Arcade-Mall-Gomti-Nagar/"
            "0522PX522-X522-220321014022-H2G6_BZDET"
        ),
    }
    for key, url in branch_addresses.items():
        assert FACILITIES[key]["sources"]["Address"] == url
    for key, r in FACILITIES.items():
        assert r["address"] and r["hindi"] and r["sources"]
        for label, url in r["sources"].items():
            if label == "Address" and url == branch_addresses.get(key):
                continue
            parsed = urlparse(url)
            assert parsed.scheme == "https" and parsed.hostname in {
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
                "www.centreforsight.net",
                "www.manipalhospitals.com",
                "gnec.delhi.gov.in",
                "maids.delhi.gov.in",
                "aravind.org",
                "www.aiims.edu",
                "aiimsrishikesh.edu.in",
                "www.aiimsbilaspur.edu.in",
                "www.aiimsdeoghar.edu.in",
                "www.aiimsmangalagiri.edu.in",
                "gmch.gov.in",
                "neigrihms.gov.in",
                "www.lgbrimh.gov.in",
                "aiiagoa.org",
                "ipgmer.gov.in",
                "www.kgmu.org",
                "www.eyeqindia.com",
                "www.asgeyehospital.com",
                "www.drrmlims.ac.in",
                "www.dragarwal.com",
                "lucknoweyecentre.com",
                "suneyehospital.com",
                "www.chandanhospital.in",
                "www.maxhealthcare.in",
                "lucknow.nic.in",
                "sgpgims.org.in",
                "www.charakhospital.org",
                "www.medanta.org",
                "regencyhealthcare.in",
                "www.cloudninecare.com",
                "www.iffcotokio.co.in",
                "ors.gov.in",
            }
        if key not in WEEKLY and key not in COUNTER_ONLY and not r.get("untilLast"):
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
    assert d["answer"]["stage"] == "choose" and d["answer"]["ids"][0] == "gnec"
    d = turn(
        p,
        {"en": "first hospital", "hi": "पहला अस्पताल", "mix": "pehla hospital"}[mode],
        d,
        mode=mode,
    )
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
    assert d["answer"]["stage"] == "portal"
    assert d["answer"]["portal"]["kind"] == "ors"
    assert ask(p, deny, stale, mode=mode).status_code == 409
    assert check(p) == original


@pytest.mark.parametrize(
    "question,ids",
    [
        ("जयपुर में आँखों के अस्पताल", ["malviya", "vaishali", "jai-gandhi", "jai-sanganer"]),
        ("Malviya Nagar eye hospital", ["malviya"]),
        ("दिल्ली में दाँतों का अस्पताल", ["maids"]),
        ("Dental hospital Delhi", ["maids"]),
        ("अरविंद आई हॉस्पिटल चेन्नई", ["chennai"]),
        (
            "Coimbatore eye hospital",
            ["coimbatore", "coi-saravanam", "coi-rs", "coi-ramanatha"],
        ),
        ("Madurai mein hospital", ["madurai", "mad-kk", "mad-tpk", "mad-goods"]),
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
    assert d["answer"]["ids"] == ["malviya", "vaishali", "jai-gandhi", "jai-sanganer"]
    d = turn(p, "second one", d)
    assert d["answer"]["ids"] == ["vaishali"]
    d = turn(p, "What is the phone number?", d)
    assert "18001200477" in d["message"].replace(" ", "")
    d = turn(p, "Saturday at 10 AM", d)
    assert d["answer"]["plan"]["status"] == "unknown"
    d = turn(p, "दिल्ली में आँखों का अस्पताल", d)
    d = turn(p, "पहला", d)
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
    assert d["answer"]["ids"] == [
        "gnec",
        "del-jyoti",
        "del-rajouri",
        "del-vihar",
        "del-rk",
        "del-pusa",
    ]
    assert turn(p, "What medicine should I take?", d)["reply"] == "clinical"


def test_form(site):
    p = patient(site)
    d = turn(p, "hospitals", action="begin")
    assert len(d["answer"]["catalog"]) == len(FACILITIES)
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


@pytest.mark.parametrize(
    "key,weekday,saturday",
    [
        ("bilaspur", ("08:00", "12:00"), ("08:00", "11:00")),
        ("rishikesh", ("08:00", "11:30"), ("08:00", "11:30")),
        ("deoghar", ("08:30", "14:00"), ("08:30", "12:00")),
        ("mangalagiri", ("08:00", "11:30"), ("08:00", "10:30")),
        ("chandigarh", ("08:00", "11:00"), ("08:00", "11:00")),
        ("shillong", ("08:30", "14:00"), ("08:30", "11:00")),
        ("tezpur", ("07:00", "14:00"), ("07:00", "14:00")),
        ("goa", ("08:30", "12:30"), ("08:30", "12:30")),
    ],
)
def test_counters(key, weekday, saturday):
    from server.hospitals import windows

    monday = date(2027, 1, 4)
    for i in range(6):
        day = monday + timedelta(days=i)
        first = weekday if i < 5 else saturday
        assert windows(key, day)[0] == first
        assert plan(key, day.isoformat(), first[0])["status"] == "within"
        assert plan(key, day.isoformat(), first[1])["status"] == (
            "early" if key == "goa" and i < 5 else "late"
        )
    sun = plan(key, "2027-01-10", "09:00")
    assert sun["status"] == "unlisted" and sun["nextDate"] == "2027-01-11"


@pytest.mark.parametrize(
    "day,at,status,start",
    [
        ("2027-05-14", "10:15", "within", "08:00"),
        ("2027-05-15", "10:00", "late", "07:00"),
        ("2027-07-14", "07:00", "within", "07:00"),
        ("2027-07-15", "07:00", "early", "08:00"),
    ],
)
def test_gmch_season(day, at, status, start):
    result = plan("chandigarh", day, at)
    assert result["status"] == status and result["window"][0] == start
    assert plan("chandigarh", "2027-05-14", "11:01")["nextWindow"] == ("07:00", "10:00")
    assert plan("chandigarh", "2027-07-14", "10:01")["nextWindow"] == ("08:00", "11:00")


@pytest.mark.parametrize(
    "at,status",
    [
        ("08:00", "early"),
        ("11:59", "within"),
        ("12:00", "token_cutoff"),
        ("12:29", "token_cutoff"),
        ("12:30", "early"),
        ("14:29", "early"),
        ("14:30", "within"),
        ("15:59", "within"),
        ("16:00", "token_cutoff"),
        ("16:30", "late"),
    ],
)
def test_split_counter(at, status):
    result = plan("goa", "2027-01-04", at)
    assert result["status"] == status
    if "12:00" <= at < "14:30":
        assert result["nextDate"] == "2027-01-04" and result["nextWindow"] == (
            "14:30",
            "16:30",
        )
    if at >= "16:00":
        assert result["nextDate"] == "2027-01-05"
    assert plan("goa", "2027-01-09", "14:30")["nextDate"] == "2027-01-11"


def test_closures_and_partial_roster():
    for day in ["2027-01-26", "2027-08-15", "2027-10-02"]:
        assert plan("tezpur", day, "09:15")["status"] == "holiday"
    assert plan("tezpur", "2027-01-25", "14:10")["nextDate"] == "2027-01-27"
    assert plan("tezpur", "2027-10-01", "14:00")["nextDate"] == "2027-10-04"
    assert plan("sskm", "2027-01-05", "11:30") == {
        "status": "confirm_day",
        "window": ("09:00", "14:00"),
    }


@pytest.mark.parametrize(
    "key,en,hi,mix",
    [
        (
            "rishikesh",
            "AIIMS Rishikesh",
            "ऋषिकेश में एम्स का समय बताइए",
            "Rishikesh mein AIIMS ka time batao",
        ),
        (
            "bilaspur",
            "AIIMS Bilaspur",
            "बिलासपुर एम्स का समय",
            "Bilaspur mein hospital dikhao",
        ),
        ("deoghar", "Deoghar hospital", "एम्स देवघर", "Deoghar mein OPD kab hai"),
        (
            "mangalagiri",
            "AIIMS Mangalagiri",
            "मंगलगिरि में एम्स",
            "Mangalagiri ka OPD time",
        ),
        (
            "chandigarh",
            "Find a hospital in Chandigarh",
            "चंडीगढ़ में अस्पताल",
            "Chandigarh mein GMCH sector 32 ka time",
        ),
        (
            "shillong",
            "Shillong hospital",
            "शिलांग में अस्पताल बताओ",
            "Shillong ka OPD time",
        ),
        (
            "tezpur",
            "Mental health hospital in Tezpur",
            "तेज़पुर में अस्पताल",
            "Tezpur ka OPD time batao",
        ),
        (
            "goa",
            "Ayurveda hospital in Goa",
            "गोवा में आयुर्वेद अस्पताल",
            "गोवा में आयुर्वेद हॉस्पिटल दिखाओ",
        ),
        (
            "sskm",
            "SSKM Hospital Kolkata",
            "कोलकाता में अस्पताल",
            "Kolkata mein hospital dikhao",
        ),
    ],
)
def test_city_dialogues(key, en, hi, mix):
    from types import SimpleNamespace

    from server import hospitals

    for mode, query, arrive in zip(
        ("en", "hi", "mix"),
        (en, hi, mix),
        ("Saturday at ten AM", "शनिवार सुबह दस बजे", "Saturday subah das baje"),
        strict=True,
    ):
        prev = {}
        for text in [query, arrive]:
            body = SimpleNamespace(action="send", text=text, mode=mode)
            reply = hospitals.run(prev.get("draft", {}), prev.get("answer", {}), body)
            assert reply, query
            prev = reply[0]
            if prev["answer"]["stage"] == "choose":
                assert prev["answer"]["ids"][0] == key
                body.text = {
                    "hi": "पहला अस्पताल",
                    "en": "first hospital",
                    "mix": "pehla hospital",
                }[mode]
                prev = hospitals.run(prev["draft"], prev["answer"], body)[0]
            assert prev["answer"]["ids"] == [key], (text, prev)
            assert prev["draft"]["lang"] == mode
        assert prev["answer"]["arrival"] == "10:00"
        assert prev["answer"]["plan"]["status"] == (
            "confirm_day" if key == "sskm" else "within"
        )


@pytest.mark.parametrize(
    "mode,find,city,sat,blocked",
    [
        (
            "en",
            "Find an AIIMS hospital",
            "Bilaspur",
            "Saturday at 11 AM",
            "Please book it",
        ),
        ("hi", "एम्स का समय बताइए", "बिलासपुर", "शनिवार सुबह ग्यारह बजे", "बुक करें"),
        (
            "mix",
            "AIIMS ka time batao",
            "Bilaspur mein",
            "Saturday subah 11 baje",
            "Book kar do",
        ),
    ],
)
def test_aiims_clarify_then_plan(site, mode, find, city, sat, blocked):
    p = patient(site)
    start = check(p)
    d = turn(p, find, mode=mode, first_dictation=True)
    assert d["answer"]["stage"] == "browse" and not d["answer"]["ids"]
    d = turn(p, city, d, mode=mode)
    assert d["answer"]["ids"] == ["bilaspur"]
    d = turn(p, sat, d, mode=mode)
    assert d["answer"]["plan"]["status"] == "late"
    d = turn(p, blocked, d, mode=mode)
    assert d["answer"]["stage"] == "portal" and check(p) == start
    assert d["answer"]["portal"]["kind"] == "app"
    d = turn(p, "AIIMS Bilaspur Chhattisgarh", d, mode=mode)
    assert d["answer"]["stage"] == "missing"


@pytest.mark.parametrize("lang", ["en", "hi", "mix"])
def test_spoken_exceptions_do_not_use_default_registration(lang):
    from server import hospitals, voice_bank

    i = ("en", "hi", "mix").index(lang)

    def spoken(k, day, at):
        a = {"stage": "detail", "ids": [k], "date": day, "plan": plan(k, day, at)}
        answer = hospitals.describe(a, i)
        assert voice_bank.assembled(answer, "en" if i == 0 else "hi"), answer
        return answer

    summer = spoken("chandigarh", "2027-06-07", "10:01")
    assert "7:00" in summer and "10:00" in summer and "11:00" not in summer
    assert ("national holiday", "राष्ट्रीय अवकाश", "नेशनल हॉलिडे")[i] in spoken(
        "tezpur", "2027-10-02", "09:00"
    )
    assert ("Tokens", "टोकन", "टोकन")[i].lower() in spoken("goa", "", "").lower()
    assert ("Token distribution", "टोकन", "टोकन")[i] in spoken(
        "goa", "2027-01-04", "12:15"
    )
    assert "2:30" in spoken("goa", "2027-01-04", "14:45")
    assert ("department day", "विभाग", "डिपार्टमेंट")[i] in spoken(
        "sskm", "2027-01-05", "11:30"
    )
    for key in ("mangalagiri", "bilaspur", "deoghar"):
        assert ("General OPD", "सामान्य ओपीडी", "जनरल ओपीडी")[i] in spoken(
            key, "2027-01-05", "10:00"
        )
