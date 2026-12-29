"""Exercise the real voice-note endpoints against a running Medivo demo.

Set PORTAL_URL. Sends only the synthetic test files and no external booking.
"""

import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def verify(base, mode):
    local = urlsplit(base).hostname in {"localhost", "127.0.0.1"}
    with httpx.Client(
        base_url=base,
        timeout=110,
        verify=not local,
        headers={"origin": base, "x-medivo": "1"},
    ) as client:
        assert client.get("/api/demo").json()["publicDemo"]
        client.post("/api/demo/start", json={"patient": "MV-1042"}).raise_for_status()
        visits = client.get("/api/me").json()["visits"]
        clip = Path(__file__).parent / "fixtures" / f"lucknow-{mode}-exam.wav"
        result = client.post(
            "/api/voice/transcribe",
            params={"mode": mode},
            content=clip.read_bytes(),
            headers={"content-type": "audio/wav"},
        )
        result.raise_for_status()
        transcript = result.json()
        print(mode, transcript["text"], flush=True)
        assert transcript["language"] == mode and transcript["uncertain"]
        d = {}

        def turn(words):
            data = {"mode": mode, "text": words, "request_id": str(uuid4())}
            if d:
                data.update({k: d[k] for k in ("task_id", "version")})
            r = client.post("/api/voice/turn", json=data)
            r.raise_for_status()
            d.update(r.json())
            assert d["lang"] == mode
            return d["answer"]

        a = turn(transcript["text"])
        assert a.get("guide") == "exam" and len(a["ids"]) == 7
        assert a["ids"][:3] == ["lko-kgmu", "lko-aliganj", "lko-sam"]
        assert sum(row["city"] == "Lucknow" for row in a["catalog"]) == 102
        audio = client.post(
            "/api/voice/speak",
            json={k: d[k] for k in ("task_id", "version", "lang", "reply")},
            headers={"accept": "audio/wav"},
        )
        assert (
            audio.status_code == 200
            and audio.content.startswith(b"RIFF")
            and len(audio.content) > 44100
        )
        a = turn({"en": "Aliganj", "hi": "हज़रतगंज", "mix": "government hospital"}[mode])
        assert a["ids"] == [
            {"en": "lko-aliganj", "hi": "lko-sam", "mix": "lko-kgmu"}[mode]
        ]
        a = turn({"en": "Book it", "hi": "अपॉइंटमेंट बुक करो", "mix": "book karo"}[mode])
        assert (
            a["stage"] == "portal"
            and a["portal"]["kind"]
            == {"en": "provider", "hi": "request", "mix": "ors"}[mode]
        )
        assert turn("no")["stage"] == "declined"
        assert client.get("/api/me").json()["visits"] == visits
        print(
            "PASS",
            mode,
            "audio upload, exam list, voice reply, filter and booking declined",
            flush=True,
        )


if __name__ == "__main__":
    for language in ("en", "hi", "mix"):
        verify(os.environ["PORTAL_URL"], language)
