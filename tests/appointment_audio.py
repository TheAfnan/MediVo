"""Exercise the complete recognition → schedule → playback chain with the test database."""

import io
import json
import time
import uuid
import wave
from pathlib import Path

from tests.appointment_samples import CLIPS, path
from tests.clinic_audio import call


def run():
    pin = Path(".test-browser/inbox-pin.txt").read_text().strip()
    call("inbox/unlock", {"pin": pin})
    call("code", {"patient": "MV-3010"})
    code = next(t["code"] for t in call("inbox") if t["patient"] == "MV-3010")
    call("verify", {"code": code})
    call("inbox/lock", {})
    assert not [v for v in call("me")["visits"] if v["state"] == "confirmed"]
    logs = []
    for i, (lang, intent, _) in enumerate(CLIPS[:9]):
        last = None
        for j in [i, 9 + i // 3]:
            started = time.monotonic()
            cap = call("voice/transcribe?mode=auto", path(j).read_bytes())
            stamp = time.monotonic()
            # Submitting a reviewed caption is a separate patient event.
            draft = call(
                "voice/turn",
                {
                    "request_id": str(uuid.uuid4()),
                    "text": cap["text"],
                    **({k: last[k] for k in ("task_id", "version")} if last else {}),
                },
            )
            a = draft.get("answer", {})
            stage = "saved" if last else "offer"
            print(i, j, cap, draft["lang"], a.get("stage"), draft["fields"], flush=True)
            assert (
                a.get("stage") == stage
                and draft["lang"] == lang
                and draft["fields"]["intent"] == intent
            ), draft
            assert draft["fields"]["service"] == "scan"
            if intent != "cancel":
                assert (a["slot"]["starts"][11:13] < "12") == (intent == "book"), a
            if last:
                assert (
                    a["action"]
                    == {
                        "book": "confirmed",
                        "reschedule": "rescheduled",
                        "cancel": "cancelled",
                    }[intent]
                )
            current = [v for v in call("me")["visits"] if v["state"] == "confirmed"]
            assert len(current) == (
                int(intent != "cancel") if last else int(intent != "book")
            )
            if last and current:
                assert current[0]["starts"] == a["slot"]["starts"]
            wav = call(
                "voice/speak",
                {k: draft[k] for k in ("lang", "reply", "task_id", "version")},
            )
            with wave.open(io.BytesIO(wav)) as clip:
                duration = clip.getnframes() / clip.getframerate()
                assert (
                    duration > 1 and len(set(clip.readframes(clip.getnframes()))) > 20
                )
            logs.append(
                {
                    "language": lang,
                    "action": intent,
                    "stage": stage,
                    "input": j,
                    "caption": cap["text"],
                    "flagged": cap["uncertain"],
                    "matched": True,
                    "recognition_s": round(stamp - started, 2),
                    "turn_and_playback_s": round(time.monotonic() - stamp, 2),
                    "spoken_s": round(duration, 2),
                }
            )
            last = draft
    assert [v["event"] for v in call("me")["history"]][:9] == [
        "cancelled",
        "rescheduled",
        "confirmed",
    ] * 3
    call("logout", {})
    Path("evidence/phase4-audio.json").write_text(
        json.dumps(
            {
                "input": "Synthetic prompts in auto mode. Submitted captions, including flagged ones, with explicit second-turn confirmations.",
                "turns": logs,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print("PASS", len(logs))


if __name__ == "__main__":
    run()
