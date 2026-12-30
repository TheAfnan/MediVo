"""Lucknow voice and directory contract. The insurer list cannot verify a test."""

from types import SimpleNamespace

import pytest

from server import booking_portals, hospitals, lucknow_data, portal_speech, voice_bank
from tests.test_booking_portals import reply

QUERY = "mujhe lucknow eye test karwana h konsa hospital best h"


@pytest.mark.parametrize(
    "mode,words",
    [
        ("mix", QUERY),
        ("mix", "मुझे लखनऊ में आई टेस्ट करवाना है, कौन सा हॉस्पिटल बेस्ट है?"),
        ("hi", "मुझे लखनऊ में आँखों की जाँच करवानी है। कौन सा अस्पताल अच्छा है?"),
        ("en", "Which hospital is best for an eye test in Lucknow?"),
        ("en", "Where can I get my eyesight checked in Lucknow?"),
        ("en", "Where can I check my vision in Lucknow?"),
        ("mix", "Lucknow mein chashme ka number check karwana hai"),
        ("hi", "लखनऊ में चश्मे का नंबर जाँचने के लिए कौन सा अस्पताल है"),
    ],
)
def test_matching_by_service(mode, words):
    a = reply(words, mode=mode)
    assert a["stage"] == "localities" and a["guide"] == "exam"
    assert a["city"] == "Lucknow" and a["care"] == "Eye care"
    assert a["ids"] == [key for key, r in lucknow_data.FACILITIES.items() if r["exam"]]
    assert len(a["ids"]) == 7
    assert all(not lucknow_data.FACILITIES[k]["directory"] for k in a["ids"])
    i = ["en", "hi", "mix"].index(mode)
    msg = hospitals.describe(a, i)
    assert "best" not in msg.lower() and "सबसे अच्छा" not in msg
    assert voice_bank.assembled(msg, "en" if i == 0 else "hi")
    assert reply("और विकल्प", a, mode)["ids"][0] == a["ids"][3]
    assert reply("अलीगंज", a, mode)["ids"] == ["lko-aliganj"]
    assert reply("सरकारी", a, mode)["ids"] == ["lko-kgmu"]
    assert len(reply("private", a, mode)["ids"]) == 6
    assert reply("पहला विकल्प", a, mode)["ids"] == ["lko-kgmu"]
    assert reply("second one", a, mode)["ids"] == ["lko-aliganj"]
    assert reply("दूसरे का नंबर बताओ", a, mode)["stage"] == "phone"
    assert reply("nearest", a, mode)["nearby"]
    assert reply("gomti nagar", a, mode)["ids"] == ["lko-agarwal", "lko-asg-gomti"]
    assert reply("Indira Nagar", a, mode)["guide"] == "fallback"


def test_followups_keep_service_and_filters():
    for text in (QUERY, "Lucknow ke sare hospitals list krdo"):
        result, _ = hospitals.run(
            {}, {}, SimpleNamespace(action="send", text=text, mode="auto")
        )
        assert result["draft"]["lang"] == "mix"
    a = reply(QUERY, mode="auto")
    assert reply("सरकारी", reply("Aliganj", a))["ids"] == ["lko-kgmu"]
    p = reply("private", a)
    assert reply("more", p)["sector"] == "private"
    assert reply("Check my appointment in Lucknow", a)["stage"] == "readonly"
    assert reply("Lucknow ke sabhi hospitals")["ids"][:3] == [
        "lko-kgmu",
        "lko-rml",
        "lko-sgpgi",
    ]


def test_full_catalog_and_official_routes():
    all_rows = reply("Lucknow ke sare hospitals list karo")
    assert set(all_rows["ids"]) == set(lucknow_data.FACILITIES)
    assert len(all_rows["ids"]) == 102
    for k, r in lucknow_data.FACILITIES.items():
        assert r["area"] and r["location"] and r["name"] and r["address"] and r["hindi"]
        assert "Jhansi" not in r["address"]
        if r["directory"]:
            assert not r["exam"] and not r["public"]
            assert k not in booking_portals.ROUTES
    a = reply(QUERY)
    b = reply("first hospital", a)
    assert b["ids"] == ["lko-kgmu"]
    c = reply("appointment book karo", b)
    assert c["stage"] == "portal" and hospitals.project(c)["portal"]["kind"] == "ors"
    assert reply("पोर्टल खोलो", c)["stage"] == "handoff"
    assert reply("नहीं", c)["stage"] == "declined"
    assert reply("Lucknow mein AIIMS hospital")["stage"] == "missing"
    assert reply("Mumbai ke hospitals", a)["stage"] == "missing"
    delhi = reply("Find an eye hospital in Delhi", a)
    assert delhi["stage"] == "choose" and delhi["ids"] == [
        "gnec",
        "del-jyoti",
        "del-rajouri",
        "del-vihar",
        "del-rk",
        "del-pusa",
    ]


def test_complete_directory_labels_and_safety():
    for key, row in lucknow_data.FACILITIES.items():
        for prefix, name in (("Lucknow ", row["name"]), ("लखनऊ ", row["hindi"])):
            a = reply(prefix + name, mode="auto")
            assert a["stage"] == "detail" and a["ids"] == [key]
    assert reply("लखनऊ अपोलोमेडिक्स")["ids"] == ["lko-apollomedics"]
    for s in (
        "Lucknow Human Care Hospital chest pain",
        "Lucknow Aastha Centre for Geriatric Medicine what medicine should I take",
        "लखनऊ हनुमंत एंडोसर्जरी सेंटर सीने में दर्द",
    ):
        assert hospitals.run({}, {}, SimpleNamespace(action="send", text=s)) is None


def test_other_published_departments():
    for term, care in (
        ("heart", "Cardiology"),
        ("बच्चों का", "Paediatrics"),
        ("kidney", "Nephrology"),
        ("skin", "Dermatology"),
    ):
        a = reply("Lucknow " + term + " hospital")
        assert "lko-rml" in a["ids"] and a["care"] == care
        assert all(care in lucknow_data.FACILITIES[k]["services"] for k in a["ids"])


@pytest.mark.parametrize(
    "raw,mode",
    [
        ("मुझे लक्नूव मे आई तेस्त कर वाना है, कुन सब हो स्प्रिटल बेस्ट है", "mix"),
        ("मुजि लक्नोव में आँखों की जाज कर्वानी है, कुन सा अस्पताल अच्छा है", "hi"),
        ("Which hospital is best for an eye test and luck now?", "en"),
    ],
)
def test_voice_note_errors(raw, mode):
    transcript = portal_speech.caption(("hi -0.1 0.01\n" + raw).encode(), mode)
    assert transcript["uncertain"]
    assert reply(transcript["text"], mode=mode)["guide"] == "exam"
    assert hospitals.lucknow.hearing_variants("good luck now") == "good luck now"


@pytest.mark.parametrize("i", [0, 1, 2])
def test_lucknow_audio(i):
    for key in lucknow_data.FACILITIES:
        for stage in ("detail", "address", "phone"):
            message = hospitals.describe({"stage": stage, "ids": [key]}, i)
            assert voice_bank.assembled(message, "hi" if i else "en"), (key, i, stage)
