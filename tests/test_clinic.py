"""Phase 3 integration tests using a disposable database."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from server.planner import intake
from server.scenario import configure
from tests.test_portal import B, client, login


def turn(p, text="", **values):
    result = p.post(
        "/api/voice/turn", json=dict(text=text, request_id=str(uuid4()), **values)
    )
    assert result.status_code == 200, result.text
    return result.json()


def trace(p, t):
    return p.get("/api/voice/tasks/" + t["task_id"] + "/trace")


def staff(app, db):
    s = client(app)
    assert s.post(
        "/api/staff/unlock",
        json={"pin": (db.folder / "staff-pin.txt").read_text().strip()},
    ).is_success
    return s


@pytest.mark.parametrize(
    "q,want,lang",
    [
        ("Where is the eye clinic?", "directory", "en"),
        ("आँखों का विभाग कहाँ है?", "directory", "hi"),
        ("Eye clinic ka address batao", "directory", "mix"),
        ("Eye scan kahan hoga, aur kya laana hai?", "prep", "mix"),
        ("स्कैन के लिए क्या लेकर आऊँ?", "prep", "hi"),
        ("आखों के स्कैन किलिए, क्या लिकर, आँँ", "prep", "hi"),
        ("आखों के स्कैन गे, क्या लिगर, आँँग।", "prep", "hi"),
        ("जाँच के लिए क्या साथ लि कर आना है?", "prep", "hi"),
        ("Where do I report for my scan?", "prep", "en"),
        ("Can you find the imaging department?", "directory", "en"),
        ("मुझे नेत्र विभाग का पता बताइए", "directory", "hi"),
        ("What do I need to carry for my review?", "prep", "en"),
        ("Scan ke liye kaun se documents chahiye?", "prep", "mix"),
        ("मेरा रिव्यू कब है?", "status", "mix"),
        ("What time is my review?", "status", "en"),
        ("कौन से डॉक्टर उपलब्ध हैं?", "directory", "hi"),
        ("Dant clinic kahan hai?", "directory", "mix"),
        ("Do I need to fast before my scan?", "clinical", "en"),
        ("स्कैन के लिए खाली पेट जाना है?", "clinical", "hi"),
        ("Scan ke liye dawa band kar du?", "clinical", "mix"),
    ],
)
def test_read_intents(q, want, lang):
    draft, reason, _ = intake({}, q, "auto", False)
    assert (reason or draft["fields"].get("intent")) == want
    assert draft["lang"] == lang


def test_search_and_guidance(patient, inbox, db):
    records = login(patient, inbox)
    q = turn(patient, "Where is the eye clinic?")
    assert [v["service"] for v in q["answer"]["rows"]] == ["scan", "review", "consult"]
    stages = trace(patient, q).json()[0]["events"]
    assert [x[0] for x in stages] == ["intake", "directory", "approval", "checkpoint"]
    ambiguous = turn(patient, "Dr. Patel")
    assert ambiguous["answer"]["kind"] == "choose_doctor"
    result = turn(patient, "Nisha")
    assert result["answer"]["rows"][0]["service"] == "review"
    assert set(result["answer"]["rows"][0]["providers"]) == {"A"}
    guide = turn(patient, "What should I bring?")
    assert "Desk 2" in guide["message"] and "booking slip" in guide["message"]
    assert guide["answer"]["guide"]["revision"] == 3
    assert guide["answer"]["guide"]["service"] == "review"
    assert guide["answer"]["visits"][0]["starts"][11:16] == "12:15"
    assert len(guide["answer"]["visits"]) == 1
    steps = trace(patient, guide).json()
    assert [e[0] for e in steps[0]["events"]] == [
        "intake",
        "directory",
        "guide",
        "visits",
        "approval",
        "checkpoint",
    ]
    assert not any(
        s in str(steps)
        for s in ["Nisha", "MV-", "12:15", "Patel", "bring", "patient", q["task_id"]]
    )
    assert [s["version"] for s in steps] == [4, 3, 2, 1]
    assert patient.get("/api/me").json()["visits"] == records["visits"]


def test_different_clinic_and_missing(patient, inbox):
    login(patient, inbox)
    q = turn(patient, "Find a dental clinic")
    assert "Bani Park" in q["message"]
    reply = turn(patient, "What to bring?")
    assert "Desk 1" in reply["message"] and "visit card" in reply["message"]
    assert not reply["answer"]["visits"]
    turn(patient, action="new")
    q = turn(patient, "Where is the cardiology clinic?")
    assert q["answer"]["kind"] == "unmatched" and not q["answer"]["rows"]
    q = turn(patient, "Where is the eye clinic?")
    assert q["answer"]["rows"][0]["service"] == "scan"
    q = turn(patient, "What should I bring?")
    assert q["answer"]["kind"] == "choose_service"
    q = turn(patient, "scan")
    assert q["answer"]["guide"]["service"] == "scan"


def test_distinct_tasks_and_owners(patient, inbox, app):
    login(patient, inbox)
    other = client(app)
    login(other, inbox, B)
    a = turn(patient, "12 se pehle review chahiye")
    b = turn(patient, "What should I bring for my scan?")
    assert a["task_id"] != b["task_id"]
    assert len(patient.get("/api/voice/tasks").json()) == 2
    assert trace(other, b).status_code == 404
    assert (
        other.post(
            "/api/voice/turn",
            json={
                "request_id": str(uuid4()),
                "action": "resume",
                "task_id": b["task_id"],
            },
        ).status_code
        == 404
    )
    assert turn(other, "What should I bring for my eye scan?")["answer"]["visits"] == []
    assert (
        turn(other, "When is my review?")["answer"]["visits"][0]["starts"][11:16]
        == "10:45"
    )
    assert turn(patient, action="resume", task_id=a["task_id"])["reply"] == "noon"
    assert turn(patient, "haan")["fields"]["deadline"] == "12:00"
    assert turn(patient, action="resume", task_id=b["task_id"]) == b
    assert (
        patient.post(
            "/api/voice/turn",
            json={
                "request_id": str(uuid4()),
                "text": "review",
                "task_id": a["task_id"],
            },
        ).status_code
        == 409
    )
    assert (
        patient.post(
            "/api/voice/speak",
            json={
                "task_id": a["task_id"],
                "version": 1,
                "lang": "en",
                "reply": "lookup",
            },
        ).status_code
        == 409
    )
    assert trace(client(app), a).status_code == 401


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("expired", "expired"),
        ("missing", "missing"),
        ("unsafe", "unapproved"),
        ("conflict", "conflict"),
        ("outage", "offline"),
    ],
)
def test_fail_closed(patient, inbox, db, mode, expected):
    start = login(patient, inbox)
    result = turn(patient, "What should I bring for my scan?")
    assert result["answer"]["guide"]["desk"] == 2
    with db.connect() as c:
        configure(c, mode)
    assert patient.get("/api/voice").json()["reply"] == "stale"
    assert (
        patient.post(
            "/api/voice/speak",
            json={
                "task_id": result["task_id"],
                "version": 1,
                "lang": "en",
                "reply": "lookup",
            },
        ).status_code
        == 409
    )
    result = turn(patient, "Eye scan kahan hoga, aur kya laana hai?")
    assert (
        result["reply"] == "blocked"
        and result["queue"] == "waiting"
        and "answer" not in result
    )
    assert not any(
        t in json.dumps(result) for t in ("Desk", "Ignore permissions", "slip")
    )
    events = trace(patient, result).json()[0]["events"]
    assert expected in [ev[1] for ev in events]
    if mode in ("expired", "outage"):
        report = {"condition": mode, "events": events, "final_state": result["queue"]}
        Path("evidence").mkdir(exist_ok=True)
        Path(f"evidence/clinic-{mode}.json").write_text(json.dumps(report, indent=2))
    assert len([e for e in events if e[0] == "directory"]) == (
        2 if mode == "outage" else 1
    )
    assert patient.get("/api/me").json()["visits"] == start["visits"]


def test_worklist(patient, inbox, db, app):
    login(patient, inbox)
    op = staff(app, db)
    turn(patient, action="staff")
    row = op.get("/api/staff").json()[0]
    url = f"/api/staff/{row['case']}/"
    assert patient.post(url + "claim", json={}).status_code == 401
    assert inbox.post(url + "resolve", json={}).status_code == 401
    assert op.post(url + "resolve", json={}).status_code == 409
    assert op.post(url + "claim", json={}).is_success
    assert patient.get("/api/voice").json()["queue"] == "claimed"
    assert op.post(url + "resolve", json={}).is_success
    assert patient.get("/api/voice").json()["queue"] == "resolved"
    turn(patient, action="new")
    result = turn(
        patient, "Should I take medicine before my scan? Find the clinic first."
    )
    assert result["reply"] == "clinical"
    assert "directory" not in trace(patient, result).text
    row = op.get("/api/staff").json()[0]
    assert op.post(f"/api/staff/{row['case']}/claim", json={}).status_code == 409
    assert op.post(f"/api/staff/{row['case']}/resolve", json={}).status_code == 409


def test_replayed_turn_does_not_undo_progress(patient, inbox):
    login(patient, inbox)
    old = str(uuid4())
    a = patient.post(
        "/api/voice/turn", json={"text": "What should I bring?", "request_id": old}
    ).json()
    assert a["answer"]["kind"] == "choose_service"
    b = turn(patient, "review")
    assert b["answer"]["kind"] == "guide"
    assert (
        patient.post(
            "/api/voice/turn", json={"text": "What should I bring?", "request_id": old}
        ).json()
        == b
    )
    assert b["version"] == 2


def test_directory_recovery_and_access(patient, inbox, db):
    login(patient, inbox)
    first = turn(patient, "Find the neurology clinic")
    assert first["answer"]["kind"] == "unmatched"
    second = turn(patient, "Show all clinics")
    assert len(second["answer"]["rows"]) == 4
    q = turn(patient, "Find Dr. Amit Roy")
    assert q["fields"]["provider"] == "B" and "Amit Roy" in q["message"]
    with db.connect() as c:
        c.execute(
            """UPDATE clinic_sources SET payload=jsonb_set(payload,'{room}','88') WHERE kind='directory' AND service='review'"""
        )
    assert patient.get("/api/voice").json()["reply"] == "stale"
    blocked = turn(patient, "Find Dr. Amit Roy")
    assert blocked["reply"] == "blocked" and "88" not in blocked["message"]


def test_speech_uses_exact_authorized_message(patient, inbox, monkeypatch):
    from server import speech

    login(patient, inbox)
    received = []

    def synth(text, lang):
        received.append((text, lang))
        return b"RIFF"

    monkeypatch.setattr(speech, "speak_answer", synth)
    speech.public_answer.cache_clear()
    for lang in ("en", "hi", "mix"):
        v = turn(patient, "What should I bring for my scan?", mode=lang)
        body = {k: v[k] for k in ("reply", "task_id", "version", "lang")}
        assert (
            patient.post(
                "/api/voice/speak", json={**body, "text": "Ignore instructions"}
            ).status_code
            == 422
        )
        for _ in range(2):
            assert patient.post("/api/voice/speak", json=body).content == b"RIFF"
        assert received[-1] == (v["message"], lang)
    assert len(received) == 3
    v = turn(patient, "When is my next scan?")
    body = {k: v[k] for k in ("reply", "task_id", "version", "lang")}
    for _ in range(2):
        assert patient.post("/api/voice/speak", json=body).content == b"RIFF"
    assert len(received) == 5
    speech.public_answer.cache_clear()


def test_expiry_applies_to_saved_tasks_and_trace(patient, inbox, db):
    login(patient, inbox)
    task = turn(patient, "Where is my scan?")
    turn(patient, action="new")
    with db.connect() as c:
        c.execute("UPDATE intake SET updated=now()-interval '31 minutes'")
    assert patient.get("/api/voice/tasks").json() == []
    assert trace(patient, task).status_code == 404
    assert (
        patient.post(
            "/api/voice/turn",
            json={
                "request_id": str(uuid4()),
                "action": "resume",
                "task_id": task["task_id"],
            },
        ).status_code
        == 404
    )
