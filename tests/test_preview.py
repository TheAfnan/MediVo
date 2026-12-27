"""Private preview framing, cookie partitioning and cross-site request isolation."""

from fastapi.testclient import TestClient

from server.api import make_app
from tests.test_portal import A, send

HOST = "demo--3101--preview.chatgpt.site"
URL = "https://" + HOST


def test_preview_scopes_only_patient_html(db, monkeypatch):
    monkeypatch.setenv("CODEX_PREVIEW_HOST", HOST)
    monkeypatch.delenv("MEDIVO_ORIGIN", raising=False)
    with TestClient(make_app(db), base_url=URL) as p:
        for path in ("/", "/index.html"):
            policy = p.get(path).headers["content-security-policy"]
            assert "frame-ancestors 'self' https://chatgpt.com " in policy
            assert "*" not in policy
        for path in ("/inbox", "/staff", "/api/me"):
            assert (
                "frame-ancestors 'none'"
                in p.get(path).headers["content-security-policy"]
            )
    monkeypatch.delenv("CODEX_PREVIEW_HOST")
    with TestClient(make_app(db)) as p:
        assert "frame-ancestors 'none'" in p.get("/").headers["content-security-policy"]


def test_panel_otp_refresh_and_isolation(db, monkeypatch, inbox):
    monkeypatch.setenv("CODEX_PREVIEW_HOST", HOST)
    monkeypatch.delenv("MEDIVO_ORIGIN", raising=False)
    headers = {
        "origin": URL,
        "x-medivo": "1",
        "x-medivo-panel": "1",
    }
    with TestClient(make_app(db), base_url=URL, headers=headers) as p:
        assert (
            p.post(
                "/api/code",
                json={"patient": A},
                headers={"origin": "https://other.invalid"},
            ).status_code
            == 403
        )
        code = send(p, inbox, A)
        assert (
            p.post(
                "/api/verify", json={"code": code}, headers={"x-medivo-panel": "0"}
            ).status_code
            == 410
        )
        r = p.post("/api/verify", json={"code": code})
        assert r.is_success
        props = r.headers["set-cookie"].lower()
        for flag in (
            "secure",
            "httponly",
            "samesite=none",
            "partitioned",
            "mv_panel_patient",
        ):
            assert flag in props
        assert p.get("/api/me").json()["patient"]["code"] == A
        assert p.get("/api/me", headers={"x-medivo-panel": "0"}).status_code == 401
        assert (
            p.get("/api/me", headers={"sec-fetch-site": "cross-site"}).status_code
            == 403
        )
        assert p.post("/api/logout", json={}).is_success
        assert p.get("/api/me").status_code == 401


def test_direct_access_is_temporary_and_scoped(db, monkeypatch, tmp_path):
    import os

    monkeypatch.setenv("CODEX_PREVIEW_HOST", HOST)
    monkeypatch.delenv("MEDIVO_ORIGIN", raising=False)
    monkeypatch.setattr(db, "folder", tmp_path)
    headers = {"origin": URL, "x-medivo": "1", "x-medivo-panel": "1"}
    path = "/api/demo/start"
    with TestClient(make_app(db), base_url=URL, headers=headers) as p:
        assert p.get("/api/demo").json() == {"direct": False}
        # With no demo route, the read-only StaticFiles mount rejects POST.
        assert all(getattr(route, "path", None) != path for route in p.app.routes)
        assert p.post(path, json={"patient": A}).status_code == 405
        assert p.get("/api/me").status_code == 401
    switch = tmp_path / "private-patient-demo"
    switch.write_text(HOST)
    with TestClient(make_app(db), base_url=URL, headers=headers) as p:
        assert p.get("/api/demo").json() == {"direct": True}
        assert p.post(path, json={"patient": "MV-3010"}).status_code == 403
        assert p.post(path, json={"patient": "ST-0001"}).status_code == 422
        assert (
            p.post(
                path, json={"patient": A}, headers={"origin": "http://localhost:3000"}
            ).status_code
            == 403
        )
        assert p.post(path, json={"patient": A}).is_success
        assert p.get("/api/me").json()["patient"]["code"] == A
        assert p.post(path, json={"patient": "MV-2086"}).status_code == 409
        assert p.get("/api/inbox").status_code == 401
        assert p.post("/api/logout", json={}).is_success
        assert p.post(path, json={"patient": "MV-2086"}).is_success
        assert p.get("/api/me").json()["patient"]["code"] == "MV-2086"
        assert p.post("/api/logout", json={}).is_success
        switch.write_text("different.invalid")
        assert not p.get("/api/demo").json()["direct"]
        switch.write_text(HOST)
        os.utime(switch, (1, 1))
        assert p.post(path, json={"patient": A}).status_code == 410
        assert not p.get("/api/demo").json()["direct"]


def test_meera_only_preview_survives_restart_and_switch_off(db, monkeypatch, tmp_path):
    import os

    from tests.test_recovery import drop, resume
    from tests.test_scheduling import turn

    monkeypatch.setenv("CODEX_PREVIEW_HOST", HOST)
    monkeypatch.delenv("MEDIVO_ORIGIN", raising=False)
    monkeypatch.setattr(db, "folder", tmp_path)
    switch = tmp_path / "private-meera-demo"
    switch.write_text(HOST)
    os.utime(switch, (1, 1))
    headers = {"origin": URL, "x-medivo": "1"}
    start = "/api/demo/start"
    for panel in ("1", "0"):
        with TestClient(
            make_app(db), base_url=URL, headers={**headers, "x-medivo-panel": panel}
        ) as p:
            assert p.get("/api/demo").json() == {"direct": False, "autoMeera": True}
            assert p.post(start, json={"patient": "MV-2086"}).status_code == 410
            assert p.post(start, json={"patient": "MV-3010"}).status_code == 410
            assert (
                p.post(
                    start,
                    json={"patient": A},
                    headers={"origin": "http://localhost:3000"},
                ).status_code
                == 403
            )
            assert p.get("/api/me").status_code == 401
            assert p.post(start, json={"patient": A}).is_success
            me = p.get("/api/me").json()
            assert me["patient"]["code"] == A
            assert "set-cookie" not in p.post(start, json={"patient": A}).headers
            assert p.get("/api/inbox").status_code == 401
            task = turn(p, "Where is the eye clinic?")
            drop(p)
            assert p.post(start, json={"patient": A}).is_success
            assert resume(p)["task_id"] == task["task_id"]
            assert p.get("/api/me").json()["visits"] == me["visits"]
            assert p.post("/api/logout", json={}).is_success
            assert p.get("/api/me").status_code == 401
    with TestClient(make_app(db), base_url=URL, headers=headers) as p:
        switch.write_text("different.invalid")
        assert p.get("/api/demo").json() == {"direct": False}
        assert p.post(start, json={"patient": A}).status_code == 410
    switch.write_text(HOST)
    monkeypatch.delenv("CODEX_PREVIEW_HOST")
    with TestClient(make_app(db), headers={"x-medivo": "1"}) as p:
        assert p.get("/api/demo").json() == {"direct": False}
        assert all(getattr(route, "path", None) != start for route in p.app.routes)


def test_no_otp_for_private_meera_including_forwarded_and_cookieless_tabs(
    db, monkeypatch, tmp_path
):
    from tests.test_portal import B

    monkeypatch.setenv("CODEX_PREVIEW_HOST", HOST)
    monkeypatch.delenv("MEDIVO_ORIGIN", raising=False)
    monkeypatch.setattr(db, "folder", tmp_path)
    switch = tmp_path / "private-meera-demo"
    switch.write_text(HOST)
    app = make_app(db)
    tab_header = "x-medivo-demo-tab"
    for url in (URL, "http://127.0.0.1:3000", "http://localhost:3000"):
        with TestClient(
            app, base_url=url, headers={"origin": url, "x-medivo": "1"}
        ) as p:
            assert p.get("/meera").status_code == 200
            assert p.get("/index.html").headers["cache-control"] == "no-store"
            assert p.get("/api/demo").json()["autoMeera"]
            res = p.post("/api/code", json={"patient": A})
            assert res.status_code == 409 and res.json()["error"] == "direct_only"
            with db.connect() as c:
                assert (
                    c.execute("SELECT count(*) AS n FROM challenges").fetchone()["n"]
                    == 0
                )
            assert p.post("/api/demo/start", json={"patient": A}).is_success
            assert p.get("/api/me").json()["patient"]["code"] == A
            p.cookies.clear()
            assert p.get("/api/me").status_code == 401
            p.headers[tab_header] = "new"
            assert p.post("/api/demo/start", json={"patient": B}).status_code == 403
            tab = p.post("/api/demo/start", json={"patient": A}).json()["tab"]
            p.cookies.clear()
            p.headers[tab_header] = tab
            assert p.get("/api/me").json()["patient"]["code"] == A
            assert p.get("/api/voice/exchange").is_success
            assert p.get("/api/inbox").status_code == 401
            assert (
                p.get(
                    "/api/me", headers={"origin": "https://other.invalid"}
                ).status_code
                == 403
            )
            assert p.post("/api/logout", json={}).is_success
            assert p.get("/api/me").status_code == 401
            assert p.post("/api/code", json={"patient": B}).is_success
            assert p.post("/api/logout", json={}).is_success
    with TestClient(app, base_url=URL, headers={"origin": URL, "x-medivo": "1"}) as p:
        switch.write_text("disabled")
        assert p.get("/meera").status_code == 404
        assert p.post("/api/code", json={"patient": A}).is_success


def test_inline_code_is_private_to_pending_challenge(patient, db, inbox, app):
    from tests.test_portal import client

    path = "/api/code/inline"
    pin = db.pin.decode()
    invalid = "00000000" if pin != "00000000" else "11111111"
    expected = send(patient, inbox, A)
    assert patient.post(path, json={"pin": invalid}).status_code == 403
    other = client(app)
    assert other.post(path, json={"pin": pin}).status_code == 410
    assert patient.post(path, json={"pin": pin}).json() == {"code": expected}
    assert patient.get("/api/inbox").status_code == 401
    assert patient.post("/api/verify", json={"code": expected}).is_success
    assert patient.post(path, json={"pin": pin}).status_code == 410
