"""Use the authenticated speech, conversation, calendar and playback APIs on isolated records."""

import io
import json
import wave
from pathlib import Path

from server.api import make_app
from server.db import ROOT, Store
from tests.exchange_samples import LINES, clip
from tests.test_exchange import AFTER, BEFORE, count, get, say, times
from tests.test_portal import A, B, client, login
from tests.test_scheduling import answer


def run():
    db = Store(ROOT / ".test-swap-audio")
    evidence = []
    for n, lang in enumerate(("en", "hi", "mix")):
        db.setup(reset=True)
        app = make_app(db)
        inbox = client(app)
        assert inbox.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
        pair = (client(app), client(app))
        for p, name in zip(pair, (A, B)):
            login(p, inbox, name)

        def speak(side, i, expected, pair=pair, n=n, lang=lang):
            p = pair[side]
            index = n * 5 + i
            response = p.post(
                "/api/voice/transcribe?mode=auto",
                content=clip(index).read_bytes(),
                headers={"content-type": "audio/wav"},
            )
            assert response.is_success, response.text
            cap = response.json()
            draft = get(p)
            if draft is None:
                from tests.test_scheduling import turn

                result = turn(p, cap["text"])
            else:
                result = say(p, cap["text"], draft)
            print(
                index,
                lang,
                side,
                cap,
                result.get("answer", {}).get("stage"),
                flush=True,
            )
            a = answer(result, expected)
            assert result["lang"] == lang and result["fields"]["intent"] == "swap"
            playback = {k: result[k] for k in ("lang", "reply", "task_id", "version")}
            wav = p.post(
                "/api/voice/speak",
                json={
                    **playback,
                    "swap_token": a.get("token"),
                    "swap_stage": a["stage"],
                },
            )
            assert wav.is_success, wav.text[:30]
            with wave.open(io.BytesIO(wav.content)) as audio:
                secs = audio.getnframes() / audio.getframerate()
                assert secs > 1 and len(set(audio.readframes(audio.getnframes()))) > 25
            assert times(pair) == (AFTER if expected == "verified" else BEFORE)
            evidence.append(
                {
                    "language": lang,
                    "session": side + 1,
                    "fixture": index,
                    "goal": LINES[index][1],
                    "caption": cap["text"],
                    "flagged": cap["uncertain"],
                    "stage": expected,
                    "spoken_seconds": round(secs, 1),
                }
            )

        def offers(pair=pair, speak=speak):
            speak(0, 0, "preferences")
            speak(0, 2, "waiting")
            speak(1, 1, "preferences")
            speak(1, 2, "offered")
            assert answer(get(pair[0]), "offered")["starts"][11:16] == "10:45"
            assert answer(get(pair[1]), "offered")["starts"][11:16] == "12:15"
            speak(0, 3, "accepted")

        offers()
        speak(1, 4, "closed")
        answer(get(pair[0]), "closed")
        assert not count(db)
        offers()
        speak(1, 3, "verified")
        answer(get(pair[0]), "verified")
        assert count(db) == 1
        Path("evidence/phase5-audio.json").write_text(
            json.dumps(
                {
                    "scope": "Selected synthetic utterances, auto mode, each submitted separately after transcription. Includes flagged captions.",
                    "turns": evidence,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    print("PASS", len(evidence))


if __name__ == "__main__":
    run()
