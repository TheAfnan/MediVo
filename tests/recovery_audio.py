"""Two authenticated patients. Recover from a lost swap response and speak the old and correct times."""

import io
import json
import wave
from pathlib import Path

from server.api import make_app
from server.db import ROOT, Store
from tests.test_exchange import AFTER, BEFORE, answer, count, ready, say, times
from tests.test_portal import A, client, send, wrong
from tests.test_recovery import drop, heard, pair, resume


def run():
    db = Store(ROOT / ".test-return-speech")
    evidence = []
    for lang in ("en", "hi", "mix"):
        db.setup(reset=True)
        app = make_app(db)
        op = client(app)
        assert op.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
        m, b = pair(client(app), op, app)
        x, y = ready((m, b))
        answer(say(b, "confirm", y), "accepted")
        assert times((m, b)) == BEFORE
        # No result or receipt from this write is used as input for recovery.
        assert say(m, "confirm", x, mode=lang)
        drop(m)
        code = send(m, op, A)
        assert m.post("/api/verify", json={"code": wrong(code)}).status_code == 400
        assert m.post("/api/voice/recover", json={}).status_code == 401
        assert m.post("/api/verify", json={"code": code}).is_success
        d = resume(m)
        assert answer(d, "verified")["starts"][11:16] == "10:45"
        assert count(db) == 1
        for stage in ("ask", "correct", "matched"):
            cap = {}
            if stage != "ask":
                file = Path("tests/fixtures") / f"repeat-{lang}-{stage}.wav"
                response = m.post(
                    "/api/voice/transcribe?mode=auto",
                    content=file.read_bytes(),
                    headers={"content-type": "audio/wav"},
                )
                assert response.is_success, response.text
                cap = response.json()
                print(lang, stage, cap, flush=True)
                d = heard(m, d, cap["text"], stage)
            assert d["lang"] == lang
            playback = m.post(
                "/api/voice/speak",
                json={k: d[k] for k in ("task_id", "version", "lang", "reply")}
                | {"swap_stage": "verified"},
            )
            assert playback.is_success
            with wave.open(io.BytesIO(playback.content)) as spoken:
                seconds = spoken.getnframes() / spoken.getframerate()
                assert (
                    seconds > 1
                    and len(set(spoken.readframes(spoken.getnframes()))) > 32
                )
            assert times((m, b)) == AFTER and count(db) == 1
            evidence.append(
                {
                    "session": lang,
                    "stage": stage,
                    "response": d["message"],
                    "caption": cap.get("text"),
                    "uncertain": cap.get("uncertain"),
                    "spoken_seconds": round(seconds, 1),
                    "attempts": d["repeat"]["attempts"],
                    "exchanges": count(db),
                }
            )
        steps = m.get("/api/voice/tasks/" + d["task_id"] + "/trace").json()
        print("PASS", lang, flush=True)
        if lang == "hi":
            assert sum(e[0] == "repeat" for step in steps for e in step["events"]) == 2
            Path("evidence/phase6-recovery.json").write_text(
                json.dumps(
                    {
                        "scope": "Fictional two-party exchange followed by fresh authentication",
                        "before": BEFORE,
                        "after": AFTER,
                        "invalid_code_rejected": True,
                        "calendar_writes": count(db),
                        "verified_replacements": 2,
                        "attempts": d["repeat"]["attempts"],
                        "errors": d["repeat"]["errors"],
                        "steps": steps[::-1],
                    },
                    indent=2,
                )
            )
    Path("evidence/phase6-audio.json").write_text(
        json.dumps(
            {
                "source": "Selected synthetic Piper speech. Request text was submitted after local automatic transcription without edits.",
                "turns": evidence,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    run()
