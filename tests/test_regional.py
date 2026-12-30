"""Hospital discovery, hours, voice recordings and safe provider handoffs."""

import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from server import hospitals, regional, voice_bank
from server.hospital_data import WEEKLY
from tests.test_booking_portals import reply

CITY_HI = {
    "Chennai": "चेन्नई",
    "Coimbatore": "कोयंबटूर",
    "Madurai": "मदुरै",
    "New Delhi": "दिल्ली",
    "Kolkata": "कोलकाता",
    "Chandigarh": "चंडीगढ़",
    "Mangalagiri": "मंगलगिरी",
    "Jaipur": "जयपुर",
    "Bilaspur (HP)": "बिलासपुर",
    "Tezpur": "तेजपुर",
    "Deoghar": "देवघर",
    "Rishikesh": "ऋषिकेश",
    "Shillong": "शिलांग",
    "Dhargal (Goa)": "गोवा",
}
MODES = ("en", "hi", "mix")


def test_manifest_and_pin_scope():
    pins = json.loads(
        (Path(__file__).resolve().parents[1] / "src/hospitalPins.json").read_text()
    )
    rows = regional.BRANCHES
    assert len(rows) == 36
    assert {r["city"] for r in rows.values()} == set(CITY_HI)
    for key, r in rows.items():
        lat, lng, url = pins[key]
        assert urlsplit(url).scheme == "https" and urlsplit(url).hostname
        assert len(r["address"]) > 20 and r["source"].startswith("https://")
        # Detect swapped cities and accidental geocoding to the city centre.
        center = next(
            pins[k][:2]
            for k, row in hospitals.FACILITIES.items()
            if row["city"] == r["city"] and k not in rows
        )
        assert abs(lat - center[0]) < 0.32 and abs(lng - center[1]) < 0.32
        assert (lat, lng) != tuple(center)
        assert r["scope"] in regional.NOTES
        assert reply(r["area"][0] + " " + r["city"] + " hospital")["ids"] == [key]
        assert r["phone"] or key == "tez-dorika"
        if key in WEEKLY:
            for start, end in filter(None, WEEKLY[key]):
                assert "00:00" < start < end <= "23:59"
            assert hospitals.plan(key, "2027-01-03", "10:00")["window"] == r["sunday"]
            day = "2027-01-04"
            assert hospitals.plan(key, day, r["weekdays"][0])["status"] == "within"
            assert hospitals.plan(key, day, r["weekdays"][1])["status"] == "late"


def spoken(answer, i):
    message = hospitals.describe(answer, i)
    wav = voice_bank.assembled(message, "hi" if i else "en")
    assert wav and wav.startswith(b"RIFF"), message
    return message


@pytest.mark.parametrize("key", regional.BRANCHES)
@pytest.mark.parametrize("mode", MODES)
def test_branch_dialogue(key, mode):
    i = MODES.index(mode)
    b = regional.BRANCHES[key]
    city = b["city"]
    prompt = (
        b["name"] + " " + city + " OPD timings",
        b["hindi"] + " " + CITY_HI[city] + " ओपीडी का समय",
        city + " " + b["name"] + " ka OPD time batao",
    )[i]
    a = reply(prompt, None, mode)
    assert a["stage"] == "detail" and a["ids"] == [key]
    message = spoken(a, i)
    if b["scope"] == "clinic":
        assert regional.LABELS["clinic"][i] in message
    if key == "mang-nri":
        assert a["plan"] == {"status": "until_last", "start": "08:30"}
    if key == "goa-redkar":
        assert a["plan"] == {"status": "unknown"} and "24" not in message
    arrival = reply(
        ("Saturday at ten AM", "शनिवार सुबह दस बजे", "Saturday subah das baje")[i],
        a,
        mode,
    )
    assert arrival["arrival"] == "10:00" and arrival["ids"] == [key]
    spoken(arrival, i)
    offer = reply(("Booking link", "बुकिंग लिंक", "book karo")[i], arrival, mode)
    assert offer["stage"] == "portal" and offer["ids"] == [key]
    route = hospitals.project(offer)["portal"]
    assert route["kind"] == b["route"] and route["url"] == b["url"]
    assert (
        reply(("Open portal", "पोर्टल खोलो", "portal khol do")[i], offer, mode)["stage"]
        == "handoff"
    )


@pytest.mark.parametrize("i", range(3))
def test_find_more_and_choose(i):
    mode = MODES[i]
    a = reply(
        (
            "Eye hospital in Chennai",
            "चेन्नई में आँखों का अस्पताल",
            "Chennai mein eye hospital",
        )[i],
        None,
        mode,
    )
    assert len(a["ids"]) == 7
    spoken(a, i)
    b = reply(("more hospitals", "और दिखाओ", "aur dikhao")[i], a, mode)
    assert b["ids"][:3] == a["ids"][3:6]
    spoken(b, i)
    f = reply(("first hospital", "पहला अस्पताल", "pehla hospital")[i], b, mode)
    assert f["ids"] == a["ids"][3:4]
    assert reply("Baptist Hospital Jaipur", None, mode)["stage"] == "missing"
    assert (
        reply("Vyas Hospital Bilaspur Chhattisgarh", None, mode)["stage"] == "missing"
    )


def test_chain_localities_and_distinct_branches():
    assert reply("ASG hospital Kolkata")["ids"] == [
        "kol-garia",
        "kol-tolly",
        "kol-sree",
        "kol-bt",
    ]
    assert reply("Agarwal hospital Vaishali Nagar Jaipur")["ids"] == ["jai-gandhi"]
    assert reply("Centre for Sight Vaishali Nagar Jaipur")["ids"] == ["vaishali"]
    assert reply("NRI hospital Mangalagiri")["ids"] == ["mang-nri"]


def test_speech_variants_and_ambiguous_initials():
    a = reply("show me vs Hospital in Bilaspur")
    assert a["stage"] == "choose" and a["ids"] == ["bilaspur", "bila-vyas"]
    assert reply("second one", a)["ids"] == ["bila-vyas"]
    assert reply("तेजपुर में बापटिस्ट अस्पताल का समय बताओ")["ids"] == ["tez-baptist"]
    assert reply("मंगलगिरी में पर्थ डेंटल क्लिनिक का ओपीडी टाइम बताओ")["ids"] == [
        "mang-partha"
    ]


@pytest.mark.parametrize(
    "text",
    ["Kolkata eye test", "कोलकाता में आँखों की जाँच", "Kolkata mein aankh test karwana hai"],
)
def test_published_eye_tests(text):
    a = reply(text)
    assert a["guide"] == "exam" and a["ids"] == [
        "kol-garia",
        "kol-tolly",
        "kol-sree",
        "kol-bt",
        "kol-elgin",
    ]
    assert all(hospitals.FACILITIES[k].get("exam") for k in a["ids"])


def test_split_name_booking():
    result = reply("गोवा में रेड कर हॉस्पिटल का बुकिंग लिंक दिखाओ", mode="mix")
    assert result["stage"] == "portal" and result["ids"] == ["goa-redkar"]
    assert hospitals.project(result)["portal"]["kind"] == "call"
