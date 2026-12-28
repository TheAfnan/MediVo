"""API and database integration tests in a dedicated disposable local cluster."""

import stat
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from server.api import make_app
from server.db import Store

A = "MV-1042"
B = "MV-2086"
url = "http://localhost:3000"
headers = {"x-medivo": "1", "origin": url}


def client(app):
    return TestClient(app, base_url=url, headers=headers)


def send(p, operator, name=A):
    result = p.post("/api/code", json={"patient": name})
    assert result.json() == {"ok": True}
    row = next(m for m in operator.get("/api/inbox").json() if m["patient"] == name)
    assert row["code"] not in result.text
    return row["code"]


def login(p, operator, name=A):
    code = send(p, operator, name)
    assert p.post("/api/verify", json={"code": code}).status_code == 200
    return p.get("/api/me").json()


def wrong(code):
    return "1" * len(code) if set(code) == {"0"} else "0" * len(code)


def test_f1_repeatable_migration_and_fixtures(db, patient):
    assert patient.get("/healthz").json() == {"ok": True}
    with db.connect() as c:
        first = c.execute("select * from visits order by id").fetchall()
    db.setup()
    db.setup()
    with db.connect() as c:
        assert c.execute("select * from visits order by id").fetchall() == first
        assert c.execute("select count(*) as n from people").fetchone()["n"] == 6
        assert c.execute("select count(*) as n from migration").fetchone()["n"] == 10
        assert c.execute("show listen_addresses").fetchone()["listen_addresses"] == ""
        assert len(first) == 5
        times = {db.visit_data(v)["starts"][11:16]: v["clinician"] for v in first}
        assert times == {
            "09:30": "scan",
            "10:45": "A",
            "11:00": "B",
            "12:15": "A",
            "14:00": "A",
        }
        assert [v["clinician"] for v in first if v["owner"] is None] == ["B"]


def test_f1_persistent_visits_and_history_across_app_restart(app, db, patient, inbox):
    record = login(patient, inbox)
    assert len(record["history"]) == 3
    assert [
        v["starts"][11:16] for v in record["visits"] if v["state"] == "confirmed"
    ] == ["09:30", "12:15"]
    session = patient.cookies.get("mv_patient")
    reopened = client(make_app(Store(db.folder)))
    reopened.cookies.set("mv_patient", session)
    assert reopened.get("/api/me").json() == record


def test_f2_bad_id_and_format(patient):
    assert patient.post("/api/code", json={"patient": "MV-0000"}).status_code == 404
    for bad in ("ST-0001", "HP-0001", "bad"):
        response = patient.post("/api/code", json={"patient": bad})
        assert response.status_code == 422 and bad not in response.text
    assert (
        patient.post("/api/code", json={"patient": A, "role": "staff"}).status_code
        == 422
    )


def test_f2_login_attempt_limit(patient, inbox):
    code = send(patient, inbox)
    for attempt in range(5):
        assert patient.post("/api/verify", json={"code": wrong(code)}).status_code == (
            410 if attempt == 4 else 400
        )
    assert patient.post("/api/verify", json={"code": code}).status_code == 410
    assert inbox.get("/api/inbox").json() == []
    assert patient.get("/api/me").status_code == 401


def test_f2_code_expiry_and_resend(db, app, patient, inbox):
    old = send(patient, inbox)
    tab = client(app)
    new = send(tab, inbox)
    assert patient.post("/api/verify", json={"code": old}).status_code == 410
    with db.connect() as c:
        c.execute("UPDATE challenges SET expires=now()-interval '1 minute'")
    assert tab.post("/api/verify", json={"code": new}).status_code == 410
    assert inbox.get("/api/inbox").json() == []


def test_f2_rate_limit_survives_refresh(patient):
    for i in range(7):
        assert patient.post("/api/code", json={"patient": A}).status_code == (
            429 if i == 6 else 200
        )


def test_f2_concurrent_verification_consumes_once(app, patient, inbox, db):
    code = send(patient, inbox)
    ticket = patient.cookies.get("mv_challenge")

    def attempt(_):
        tab = client(app)
        tab.cookies.set("mv_challenge", ticket)
        return tab.post("/api/verify", json={"code": code}).status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sorted(pool.map(attempt, range(3))) == [200, 410, 410]
    with db.connect() as c:
        assert (
            c.execute(
                "select count(*) as n from sessions where kind='patient'"
            ).fetchone()["n"]
            == 1
        )
    assert inbox.get("/api/inbox").json() == []


def test_f2_account_scope(app, patient, inbox, db):
    second = client(app)
    a = login(patient, inbox)
    b = login(second, inbox, B)
    assert len(b["visits"]) == len(b["history"]) == 1
    assert b["visits"][0]["starts"][11:16] == "10:45"
    for record, own, other in [(a, patient, second), (b, second, patient)]:
        for visit in record["visits"]:
            uri = "/api/visits/" + visit["id"]
            assert own.get(uri).json() == visit
            assert other.get(uri).json() == {"error": "not_found"}
            assert other.get(uri).status_code == 404
            assert own.post(uri, json={}).status_code == 405
        assert {e["visit"] for e in record["history"]} == {
            v["id"] for v in record["visits"]
        }
    with db.connect() as c:
        assert (
            c.execute(
                "select count(*) as n from audit where event='visit_denied'"
            ).fetchone()["n"]
            > 0
        )


def test_f2_expiry_and_logout(app, patient, db, inbox):
    login(patient, inbox)
    old = patient.cookies.get("mv_patient")
    assert patient.post("/api/logout", json={}).status_code == 200
    stolen = client(app)
    stolen.cookies.set("mv_patient", old)
    assert stolen.get("/api/me").status_code == 401
    login(patient, inbox)
    with db.connect() as c:
        c.execute("UPDATE sessions SET expires=now()-interval '1 minute'")
    assert patient.get("/api/me").status_code == 401
    assert inbox.get("/api/inbox").status_code == 401


def test_f3_no_test_inbox_access_without_operator(patient, inbox, db):
    assert (
        patient.post(
            "/api/inbox/unlock", json={"pin": wrong(db.pin.decode())}
        ).status_code
        == 403
    )
    login(patient, inbox)
    assert patient.get("/api/inbox").status_code == 401
    assert inbox.get("/api/me").status_code == 401
    assert inbox.post("/api/inbox/lock", json={}).status_code == 200
    assert inbox.get("/api/inbox").status_code == 401
    with db.connect() as c:
        c.execute("update people set role='helper' where lookup=%s", (db.tag("id", A),))
    assert patient.get("/api/me").status_code == 401


def test_f3_private_storage_and_redacted_audit(db, patient, inbox, caplog):
    code = send(patient, inbox)
    with db.connect() as c:
        profile = c.execute(
            "SELECT profile FROM people WHERE lookup=%s", (db.tag("id", A),)
        ).fetchone()["profile"]
        assert b"Meera" not in profile and A.encode() not in profile
        encrypted = c.execute("SELECT inbox FROM challenges").fetchone()["inbox"]
        assert db.unpack(encrypted) == code and encrypted != code.encode()
    assert patient.post("/api/verify", json={"code": code}).status_code == 200
    token = patient.cookies.get("mv_patient")
    with db.connect() as c:
        assert c.execute("SELECT inbox FROM challenges").fetchone()["inbox"] is None
        assert token not in str(c.execute("SELECT * FROM sessions").fetchall())
        trace = str(c.execute("SELECT event FROM audit").fetchall()) + caplog.text
        assert all(x not in trace for x in ("Meera", A, code, token))
    for name in ["fields.key", "index.key", "inbox-pin.txt"]:
        assert stat.S_IMODE((db.folder / name).stat().st_mode) == 0o600


def test_f3_origin_headers_and_restricted_reset(patient, db, inbox):
    assert (
        patient.post(
            "/api/code",
            headers={"origin": "https://unrelated.example"},
            json={"patient": A},
        ).status_code
        == 403
    )
    assert patient.get("/api/me", headers={"x-medivo": "0"}).status_code == 403
    assert (
        patient.get("/api/me", headers={"sec-fetch-site": "cross-site"}).status_code
        == 403
    )
    login(patient, inbox)
    assert patient.get("/api/me").headers["cache-control"] == "no-store"
    assert patient.post("/api/reset", json={}).status_code in (404, 405)
    assert patient.get("/.runtime/inbox-pin.txt").status_code == 404
    db.setup(reset=True)
    assert patient.get("/api/me").status_code == 401
    assert inbox.get("/api/inbox").status_code == 401


def test_f3_preview_uses_secure_cookies(db, monkeypatch):
    remote = "https://portal.example"
    monkeypatch.setenv("MEDIVO_ORIGIN", remote)
    with TestClient(
        make_app(db), base_url=remote, headers={"origin": remote, "x-medivo": "1"}
    ) as p:
        response = p.post("/api/code", json={"patient": A})
        props = response.headers["set-cookie"].lower()
        assert "secure" in props and "httponly" in props and "samesite=strict" in props


def voice_turn(p, text="", action="send", mode="auto", request_id=None):
    from uuid import uuid4

    return p.post(
        "/api/voice/turn",
        json={
            "text": text,
            "action": action,
            "mode": mode,
            "request_id": request_id or str(uuid4()),
        },
    )


def test_draft_privacy_and_expiry(app, db, patient, inbox):
    assert patient.get("/api/voice").status_code == 401
    assert voice_turn(patient, "history").status_code == 401
    before = login(patient, inbox)
    text = "Please book an eye scan tomorrow morning. Private canary text."
    draft = voice_turn(patient, text).json()
    assert draft["fields"]["intent"] == "book"
    assert draft["fields"]["service"] == "scan"
    assert draft["reply"] == "schedule" and draft["answer"]["stage"] == "offer"
    assert patient.get("/api/voice").json() == draft
    other = client(app)
    login(other, inbox, B)
    assert other.get("/api/voice").json() is None
    with db.connect() as c:
        raw = c.execute("SELECT draft FROM intake").fetchone()["draft"]
        assert b"scan" not in raw
        decoded = db.unpack(raw)
        assert set(decoded) == {"reply", "fields", "lang", "misses"}
        assert "canary" not in repr(decoded)
        c.execute("UPDATE intake SET updated=now()-interval '31 minutes'")
    assert patient.get("/api/voice").json() is None
    assert before["visits"] == patient.get("/api/me").json()["visits"]


def test_staff_clinical_authorisation_and_ack(app, db, patient, inbox):
    before = login(patient, inbox)
    assert patient.get("/api/staff").status_code == 401
    assert inbox.get("/api/staff").status_code == 401
    staff = client(app)
    pin = (db.folder / "staff-pin.txt").read_text().strip()
    assert staff.post("/api/staff/unlock", json={"pin": wrong(pin)}).status_code == 403
    assert staff.post("/api/staff/unlock", json={"pin": pin}).status_code == 200
    assert staff.get("/api/voice").status_code == 401
    assert staff.get("/api/staff").json() == []
    draft = voice_turn(patient, "Scan book karo and suggest a medicine").json()
    assert draft["queue"] == "waiting" and draft["reply"] == "clinical"
    assert draft["fields"] == {}
    assert voice_turn(patient, "book a review").json() == draft
    (row,) = staff.get("/api/staff").json()
    assert row["patient"] == A and row["reason"] == "clinical"
    assert set(row) == {
        "patient",
        "reason",
        "requested",
        "case",
        "seen",
        "last_task",
        "resolved",
        "claimed",
    }
    assert row["last_task"] is None
    ack = f"/api/staff/{row['case']}/ack"
    assert patient.post(ack, json={}).status_code == 401
    assert staff.post(ack, json={}).status_code == 200
    assert patient.get("/api/voice").json()["queue"] == "acknowledged"
    assert before["visits"] == patient.get("/api/me").json()["visits"]
    assert staff.post("/api/staff/lock", json={}).status_code == 200
    assert staff.get("/api/staff").status_code == 401


def test_miss_retry_safety_and_duplicate_replay(db, patient, inbox):
    from uuid import uuid4

    login(patient, inbox)
    assert voice_turn(patient, "12 se pehle review chahiye").json()["reply"] == "noon"
    token = str(uuid4())
    first = voice_turn(patient, action="miss", request_id=token).json()
    assert first["reply"] == "retry" and first["misses"] == 1
    assert "deadline" not in first["fields"]
    assert voice_turn(patient, action="miss", request_id=token).json() == first
    second = voice_turn(patient, action="miss").json()
    assert second["reply"] == "uncertain"
    assert second["queue"] == "waiting"
    assert voice_turn(patient, action="miss").json() == second
    assert voice_turn(patient, action="reset").json() is None
    assert patient.get("/api/voice").json() is None
    with db.connect() as c:
        assert db.unpack(
            c.execute("SELECT last_task FROM review_cases").fetchone()["last_task"]
        ) == {"intent": "reschedule"}
        assert c.execute("select count(*) as n from review_cases").fetchone()["n"] == 1


def test_voice_input_rejection_noise_and_fallback(patient, inbox, monkeypatch):
    import io
    import random
    import wave

    from server import speech

    def upload(b):
        return patient.post(
            "/api/voice/transcribe?mode=auto",
            content=b,
            headers={"content-type": "audio/wav"},
        )

    def makewav(samples):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", ""))
            out.writeframes(samples)
        return buf.getvalue()

    assert upload(b"invalid").status_code == 401
    login(patient, inbox)
    assert upload(b"invalid").status_code == 415
    assert upload(bytes(810001)).status_code == 413
    assert upload(makewav(bytes(32000))).json() == {"error": "silence"}
    noise = makewav(random.Random(6).randbytes(64000))
    assert upload(noise).json() == {"error": "silence"}

    def down(*_):
        raise RuntimeError("offline")

    monkeypatch.setattr(speech, "recognize", down)
    assert upload(noise).json() == {"error": "speech_down"}
    assert patient.get("/api/voice").json() is None
    t = voice_turn(patient, "मेरी पिछली मुलाकातें दिखाइए।").json()
    assert t["fields"]["intent"] == "history" and t["lang"] == "hi"
    assert (
        patient.post(
            "/api/voice/speak", json={"reply": "arbitrary sentence", "lang": "hi"}
        ).status_code
        == 422
    )
    speech.synthesize.cache_clear()
    monkeypatch.setattr(speech, "say", down)
    assert patient.post(
        "/api/voice/speak", json={"reply": "ready", "lang": "hi"}
    ).json() == {"error": "speaker_down"}
    assert patient.get("/api/voice").json() == t
