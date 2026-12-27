"""Replay only synthetic WAVs against the local pipeline and write a scorecard."""

import json
import statistics
import time
from datetime import date
from pathlib import Path

from server.intake import interpret
from server.speech import SpeechError, recognizer, synthesize, transcribe
from tests.speech_samples import SAMPLES

# Freeze the calendar to compare the words "tomorrow" between runs.
DAY = date(2026, 12, 27)
EXPECTED = [
    {"service": "scan", "period": "am", "date": "2026-12-28"},
    {"service": "scan", "date": "2026-12-28"},
    {"service": "review", "pending": {"hour": 12, "minute": 0, "key": "deadline"}},
    {},
    {},
    {"service": "review"},
    {"date": "2026-12-28", "service": "eye"},
    {"bus": "12:00"},
    {"date": "2026-12-28", "service": "review"},
    {},
    {},
    {"service": "review", "lead": 60},
]


def run():
    start = time.perf_counter()
    recognizer()
    load = round(time.perf_counter() - start, 2)
    rows = []
    for i, (lang, prompt, expected) in enumerate(SAMPLES):
        wav = Path(f"tests/fixtures/in{i}.wav").read_bytes()
        t = time.perf_counter()
        row = {
            "sample": i,
            "language": lang,
            "expected": expected,
            "prompt": prompt,
            "expected_fields": EXPECTED[i],
            "pass_intent": False,
            "pass_fields": False,
            "pass_language": False,
        }
        try:
            r = transcribe(wav, "auto")
            row["recognition_seconds"] = round(time.perf_counter() - t, 2)
            state = interpret({}, r["text"], today=DAY)
            f = state["fields"]
            intent = f.get("intent", state["reply"])
            good = all(f.get(k) == v for k, v in EXPECTED[i].items())
            good = good and (i != 2 or state["reply"] == "noon")
            good = good and (i != 5 or state["reply"] == "time")
            row.update(
                transcript=r["text"],
                detected=r["language"],
                intent=intent,
                fields=f,
                reply=state["reply"],
                pass_intent=intent == expected,
                pass_language=r["language"] == lang,
                pass_fields=good and intent == expected,
                uncertain=r["uncertain"],
            )
            t = time.perf_counter()
            result = synthesize(state["reply"], state["lang"])
            row.update(
                reply_seconds=round(time.perf_counter() - t, 2),
                reply_audio_bytes=len(result),
            )
        except SpeechError as err:
            row.update(failure=err.reason)
        print(
            i,
            lang,
            row.get("detected"),
            expected,
            row.get("intent"),
            row.get("fields"),
            row.get("recognition_seconds"),
            flush=True,
        )
        rows.append(row)
    times = [row["recognition_seconds"] for row in rows if "recognition_seconds" in row]
    summary = {
        "source": "12 synthetic clips. No human calls.",
        "recognizer_load_s": load,
        "median_recognition_s": round(statistics.median(times), 2) if times else None,
        "correct_intents": sum(r["pass_intent"] for r in rows),
        "correct_key_fields_and_intents": sum(r["pass_fields"] for r in rows),
        "language_match": sum(r["pass_language"] for r in rows),
        "nonempty_audio": sum(r.get("reply_audio_bytes", 0) > 1000 for r in rows),
    }
    print(summary, flush=True)
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/voice-results.json").write_text(
        json.dumps({"summary": summary, "results": rows}, ensure_ascii=False, indent=2)
    )
    if (
        summary["correct_intents"] != len(rows)
        or summary["correct_key_fields_and_intents"] != len(rows)
        or summary["nonempty_audio"] != len(rows)
    ):
        raise SystemExit(
            "One or more synthetic regression checks failed. See evidence/voice-results.json."
        )


if __name__ == "__main__":
    run()
