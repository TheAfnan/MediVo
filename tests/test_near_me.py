"""A position and OSM response must never be needed by the voice service."""

import json
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse

import pytest

from server import hospitals, voice_bank
from tests import test_public_portal as portal
from tests.test_booking_portals import reply
from tests.test_hospitals import patient
from tests.test_scheduling import check, turn

site = portal.site
clinics = portal.clinics


@pytest.mark.parametrize(
    "lang,phrase,second,index,care",
    [
        ("en", "Show hospitals near me", "Directions to the first hospital", 0, ""),
        ("hi", "मेरे आस-पास के अस्पताल दिखाओ", "दूसरे अस्पताल का रास्ता दिखाओ", 1, ""),
        (
            "mix",
            "मेरे आस-पास आई हॉस्पिटल दिखाओ",
            "फर्स्ट हॉस्पिटल के डायरेक्शंस दिखाओ",
            0,
            "Eye care",
        ),
        (
            "mix",
            "mere aas paas eye test karwana hai",
            "teesre ka rasta dikhao",
            2,
            "Eye care",
        ),
    ],
)
def test_near_turns(site, lang, phrase, second, index, care):
    p = patient(site)
    assert "geolocation=(self)" in p.get("/").headers["permissions-policy"]
    assert (
        "geolocation=()"
        in p.get("/staff", follow_redirects=False).headers["permissions-policy"]
    )
    before = check(p)
    t = turn(p, phrase, mode=lang)
    for i in range(2):
        if i:
            t = turn(p, second, t, mode=lang)
        a = t["answer"]
        assert (a["stage"], a["care"], a["ids"]) == ("near_me", care, [])
        assert not (set(a) & {"origin", "latitude", "longitude", "coords"})
        assert a["pick"] == (index if i else 0) and a["route"] == bool(i)
        assert voice_bank.assembled(t["message"], "en" if lang == "en" else "hi")
    assert before == check(p)


def test_safe_intents():
    for phrase in (
        "do not use my location to find hospitals",
        "don't show hospitals near me",
        "nearby hospitals nahi dikhao",
        "मेरे पास के अस्पताल मत दिखाओ",
        "hospital near Gomti Nagar",
        "call my doctor",
        "chest pain nearest hospital",
        "book appointment near me",
    ):
        r = hospitals.run(
            {},
            {},
            SimpleNamespace(action="send", mode="auto", text=phrase, task_id=None),
        )
        assert not r or r[0]["answer"]["stage"] != "near_me"
    a = reply("nearest government hospital")
    assert a["sector"] == "public"
    assert reply("directions to the fourth hospital", a)["pick"] == -1
    assert reply("KGMU ka rasta dikhao")["tool"] == "map"
    assert reply("मेरे आसपास आँखों की जाँच")["guide"] == "exam"


def test_pin_provenance_and_voice_packs():
    src = Path(__file__).resolve().parents[1] / "src"
    pins = json.loads((src / "hospitalPins.json").read_text())
    assert pins.keys() == hospitals.FACILITIES.keys()
    assert len({(lat, lon) for lat, lon, _ in pins.values()}) == len(pins)
    # These pairs have separate campuses, despite very similar display names.
    for first, second in [
        ("lko-swarnjyoti-singar", "lko-swarnjyoti-aliganj"),
        ("lko-sun-alambagh", "lko-sun-gomti"),
        ("malviya", "vaishali"),
    ]:
        assert pins[first][0] < pins[second][0] and pins[first][2] != pins[second][2]
    for key, (lat, lon, source) in pins.items():
        assert 8 < lat < 37 and 68 < lon < 98
        if key.startswith("lko-"):
            assert 26.67 < lat < 27.04 and 80.77 < lon < 81.15
        url = urlparse(source)
        assert url.scheme == "https" and url.hostname and url.path != "/search"
        assert not url.username and not url.password
    for lang in ("en", "hi"):
        data = (src / f"near-{lang}.bin").read_bytes()
        offset = 4 + int.from_bytes(data[:4], "little")
        index = json.loads(data[4:offset])
        assert pins.keys() <= index.keys()
        assert {
            "distance",
            "directions",
            "veryClose",
            "empty",
            "permission",
        } <= index.keys()
        if lang == "hi":
            assert "mix" in index
        assert len({tuple(index[k]) for k in pins}) == len(pins)
        assert all(str(i) in index for i in range(1, 101))
        assert all(
            0 <= start < end <= len(data) - offset for start, end in index.values()
        )
