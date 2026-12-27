"""Synthetic user audio through sign-in, ASR, real dialogue, database and reply TTS."""

import json
import wave
from io import BytesIO
from pathlib import Path

from server.api import make_app
from server.db import ROOT, Store
from tests.test_portal import B, client, login
from tests.test_scheduling import turn


def run():
    db = Store(ROOT / ".test-follow-speech")
    rows = []
    for lang in ("en", "hi", "mix"):
        db.setup(reset=True)
        app = make_app(db)
        p, op = client(app), client(app)
        assert op.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
        login(p, op, B)
        d = None
        for clip, expected in [
            ("reminder", "offer"),
            ("yes", "scheduled"),
            ("pickup", "helper"),
            ("helper", "offer"),
            ("yes", "active"),
        ]:
            b = Path(f"tests/fixtures/follow-{lang}-{clip}.wav").read_bytes()
            result = p.post(
                "/api/voice/transcribe?mode=auto",
                content=b,
                headers={"content-type": "audio/wav"},
            )
            assert result.is_success, result.status_code
            cap = result.json()
            d = turn(p, cap["text"], d, mode="auto")
            a = d.get("answer", {})
            print(lang, clip, cap, d["lang"], a.get("stage"), flush=True)
            assert d["lang"] == lang and a["stage"] == expected, d["message"]
            if expected == "scheduled":
                assert a["lead"] == 60 and a["due"][11:16] == "09:45"
            if expected == "active":
                assert a["helper"] == "kavya" and a["due"][11:16] == "11:15"
            audio = p.post(
                "/api/voice/speak",
                json={k: d[k] for k in ("task_id", "version", "lang", "reply")},
            )
            assert audio.is_success, audio.status_code
            with wave.open(BytesIO(audio.content)) as wav:
                seconds = wav.getnframes() / wav.getframerate()
                assert seconds > 0.6 and len(set(wav.readframes(wav.getnframes()))) > 32
            rows.append(
                {
                    "language": lang,
                    "clip": clip,
                    "caption": cap["text"],
                    "uncertain": cap["uncertain"],
                    "result": expected,
                    "reply": d["message"],
                    "spoken_seconds": round(seconds, 1),
                }
            )
    Path("evidence/phase7-audio.json").write_text(
        json.dumps(
            {
                "source": "Selected synthetic Piper speech, automatic Whisper transcription, unedited captions submitted as separate turns, Piper reply playback checked as PCM.",
                "turns": rows,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    run()
