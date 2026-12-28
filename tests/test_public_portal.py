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
    assert a.post("/api/voice/transcribe", content=b"audio").status_code == 404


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
