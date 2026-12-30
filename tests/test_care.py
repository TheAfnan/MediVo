"""Personal planning is independent of bookings. A voice turn only selects public records."""

from types import SimpleNamespace

import pytest

from server import hospitals, voice_bank
from tests import test_public_portal as portal
from tests.test_booking_portals import reply
from tests.test_hospitals import patient
from tests.test_scheduling import ask, check, turn

site = portal.site
clinics = portal.clinics


@pytest.mark.parametrize(
    "lang,compare,save,plan,directions",
    [
        (
            "en",
            "compare first two",
            "save second hospital",
            "plan my visit",
            "show directions",
        ),
        ("hi", "पहले दो की तुलना करो", "दूसरा सेव करो", "योजना बनाओ", "रास्ता दिखाओ"),
        (
            "mix",
            "pehle do compare karo",
            "doosra save karo",
            "visit plan karo",
            "directions dikhao",
        ),
    ],
)
def test_care_workflow(site, lang, compare, save, plan, directions):
    p = patient(site)
    visits = check(p)
    data = p.get("/api/hospitals").json()
    assert len(data["catalog"]) == 156
    assert set(data["online"]) == {
        key
        for key, r in hospitals.portals.ROUTES.items()
        if r["kind"] not in ("enquiry", "call")
    }
    t = turn(p, "Lucknow eye test", mode=lang)
    first = t["answer"]["ids"][:2]
    assert p.get("/api/hospitals").is_success
    for text, tool in [
        (compare, "compare"),
        (save, "save"),
        (plan, "plan"),
        (directions, "map"),
    ]:
        t = turn(p, text, t, mode=lang)
        a = t["answer"]
        assert a["tool"] == tool and a["ids"] == (
            first if tool == "compare" else first[1:]
        )
        assert voice_bank.assembled(t["message"], "en" if lang == "en" else "hi")
    assert check(p) == visits
    assert ask(p, "hospitals", action="begin", facility_id="unknown").status_code == 422
    d = turn(p, "hospitals", action="begin", facility_id=first[0])
    assert d["answer"]["ids"] == first[:1] and d["answer"]["portal"]["kind"] == "ors"
    assert check(p) == visits


def test_no_implicit_selection():
    a = reply("Lucknow eye test")
    for words in (
        "do not save first hospital",
        "don't save it",
        "save nahi karo",
        "सेव मत करो",
        "save this and cancel",
        "save fourth one",
    ):
        assert reply(words, a).get("tool") != "save"
    assert reply("save", a)["tool"] == "choose"
    assert reply("save the second hospital", a)["ids"] == a["ids"][1:2]
    assert reply("तुलना करो", a)["ids"] == a["ids"][:2]
    assert reply("plan my visit", a)["tool"] == "choose"
    assert (
        hospitals.run(
            {}, a, SimpleNamespace(action="send", text="chest pain directions")
        )
        is None
    )


@pytest.mark.parametrize("text", ["दूसरा अस्पताल सहज", "दूसरा हॉस्पिटल से करो"])
def test_uncertain_voice_needs_confirmation(text):
    a = reply("Lucknow eye test")
    b = reply(text, a)
    assert b["tool"] == "save_check" and b["ids"] == ["lko-aliganj"]
    for no in ["No", "नहीं", "nahi"]:
        assert reply(no, b)["tool"] == "skip"
    for yes in ["हाँ", "हां कन्फर्म कर दो", "पुष्टि करें", "Yes"]:
        assert reply(yes, b)["tool"] == "save"
    assert not reply("सहज हॉस्पिटल", a).get("tool")
    assert reply("lucknow sahaj hospital")["ids"] == ["lko-sahaj"]
