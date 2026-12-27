"""End-to-end speech check against the isolated development server on port 3101."""

import io
import json
import time
import uuid
import wave
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, Request, build_opener

from tests.clinic_samples import CLIPS

BASE = "http://127.0.0.1:3101"
browser = build_opener(HTTPCookieProcessor(CookieJar()))


def call(route, payload=None):
    raw = isinstance(payload, bytes)
    headers = {
        "Origin": BASE,
        "x-medivo": "1",
        "content-type": "audio/wav" if raw else "application/json",
    }
    data = None if payload is None else payload if raw else json.dumps(payload).encode()
    with browser.open(
        Request(BASE + "/api/" + route, data=data, headers=headers), timeout=150
    ) as response:
        return (
            response.read()
            if response.headers.get_content_type() == "audio/wav"
            else json.load(response)
        )


def run():
    pin = Path(".test-browser/inbox-pin.txt").read_text().strip()
    call("inbox/unlock", {"pin": pin})
    call("code", {"patient": "MV-1042"})
    token = next(row["code"] for row in call("inbox") if row["patient"] == "MV-1042")
    call("verify", {"code": token})
    call("inbox/lock", {})
    before = call("me")["visits"]
    results = []
    for i, (lang, _, goal, code) in enumerate(CLIPS):
        call("voice/turn", {"action": "reset", "request_id": str(uuid.uuid4())})
        wav = Path(f"tests/fixtures/clinic{i}.wav").read_bytes()
        start = time.perf_counter()
        cap = call("voice/transcribe?mode=auto", wav)
        mid = time.perf_counter()
        draft = call(
            "voice/turn", {"text": cap["text"], "request_id": str(uuid.uuid4())}
        )
        audio = call(
            "voice/speak",
            {k: draft[k] for k in ("lang", "reply", "task_id", "version")},
        )
        done = time.perf_counter()
        with wave.open(io.BytesIO(audio), "rb") as f:
            duration = f.getnframes() / f.getframerate()
            assert duration > 0.4 and len(set(f.readframes(f.getnframes()))) > 10
        fields = draft["fields"]
        answer = draft.get("answer", {})
        success = (
            cap["language"] == draft["lang"] == lang
            and fields.get("intent") == goal
            and fields.get("service") == code
        )
        if goal == "prep":
            success = (
                success
                and answer["guide"]["desk"] == 2
                and answer["guide"]["service"] == code
                and answer["guide"]["revision"] == 3
                and len(answer["visits"]) == 1
                and answer["guide"]["bring"][("en", "hi", "mix").index(lang)]
                in draft["message"]
            )
        elif goal == "directory":
            success = success and answer["rows"][0]["clinic"][0] == "Jaipur Eye Clinic"
        else:
            success = success and answer["visits"][0]["starts"][11:16] == "09:30"
        row = {
            "sample": i,
            "language": lang,
            "caption": cap["text"],
            "reply": draft["message"],
            "goal": goal,
            "pass": success,
            "asr_s": round(mid - start, 2),
            "reply_s": round(done - mid, 2),
            "spoken_duration_s": round(duration, 2),
        }
        print(i, lang, goal, success, row["asr_s"], row["reply_s"], flush=True)
        results.append(row)
    call("voice/turn", {"action": "reset", "request_id": str(uuid.uuid4())})
    assert call("me")["visits"] == before
    call("logout", {})
    Path("evidence/clinic-audio.json").write_text(
        json.dumps(
            {
                "source": "synthetic speech through authenticated API",
                "results": results,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    assert all(v["pass"] for v in results)


if __name__ == "__main__":
    run()
