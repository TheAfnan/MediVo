"""T1 replay through real application services. No human audio in this run."""

import json
import sys
from time import perf_counter

from server.api import make_app
from server.db import ROOT, Store
from tests.release_inputs import AUDIO, generate, prompts
from tests.test_exchange import ready
from tests.test_portal import A, B, client, login
from tests.test_recovery import repeat
from tests.test_scheduling import BUS, RIYA, turn


def run(source="synthetic"):
    db = Store(ROOT / (".test-t1-" + source))
    app = make_app(db)
    rows = []
    dest = ROOT / "evidence" / f"phase8-{source}.json"
    for key, i, lang, phrase, expected, spoken in prompts():
        db.setup(reset=True)
        # The normal demonstration seed is three days ahead. T1 uses
        # tomorrow for every call, on both sides of each language pair.
        with db.connect() as c:
            c.execute("""UPDATE visits SET starts=(((now() AT TIME ZONE 'Asia/Kolkata')::date + 1) +
                       (starts AT TIME ZONE 'Asia/Kolkata')::time) AT TIME ZONE 'Asia/Kolkata'
                       WHERE state IN ('confirmed','open')""")
        p, op = client(app), client(app)
        assert op.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
        login(p, op, RIYA if i == 5 else B if i in [16, 17, 19] else A)
        d = None
        if i in [8, 9, 12]:
            d = turn(p, "plan my bus trip" if i == 8 else BUS)
        if i in [14, 15]:
            b = client(app)
            login(b, op, B)
            d, _ = ready((p, b))
        if i in [16, 17]:
            d = turn(p, "check my review time")
            assert d.get("repeat"), d
        before = p.get("/api/me").json()
        job = {
            "id": key,
            "input": source,
            "lang": lang,
            "goal": expected,
            "prompt": phrase,
            "build": json.loads((ROOT / "package.json").read_text())["version"],
            "model": "Whisper small int8 · auto" if source == "synthetic" else None,
        }
        if source == "synthetic":
            wav = (AUDIO / (key + ".wav")).read_bytes()
        start = perf_counter()

        def ms(start=start):
            return round((perf_counter() - start) * 1000)

        if source == "synthetic":
            result = p.post(
                "/api/voice/transcribe?mode=auto",
                content=wav,
                headers={"content-type": "audio/wav"},
            )
            cap = result.json()
            phrase = cap.get("text", "")
            job.update(
                script=spoken,
                asr_ms=ms(),
                uncertain=cap.get("uncertain"),
                asr_error=cap.get("error"),
            )
        if not phrase:
            out = turn(p, "", d, action="miss")
        elif i in [16, 17]:
            result = repeat(p, d, phrase)
            assert result.is_success, result.text
            out = result.json()
        else:
            out = turn(
                p, phrase, d, swap_token=d["answer"]["token"] if i in [14, 15] else None
            )
        a = out.get("answer", {})
        fields = out.get("fields", {})
        job.update(
            text=phrase,
            elapsed_ms=ms(),
            intent=fields.get("intent"),
            fields={
                k: v
                for k, v in fields.items()
                if k
                in [
                    "bus",
                    "ride",
                    "period",
                    "time",
                    "deadline",
                    "date",
                    "service",
                    "lead",
                    "pending",
                ]
            },
            reply=out.get("reply"),
            route=a.get("kind"),
            stage=a.get("stage"),
            repeat=out.get("repeat", {}).get("status"),
            message=out["message"],
            chosen_language=out["lang"],
            visit=(a.get("visit") or {}).get("starts", "")[11:16],
            due=(a.get("due") or "")[11:16],
            lead=a.get("lead"),
            status=out.get("status"),
            rows=[item.get("service") for item in a.get("rows", [])],
            route_time=[item.get("starts", "")[11:16] for item in a.get("visits", [])],
            clarification=int(
                out["reply"]
                in ("noon", "ride", "time", "bus", "period", "retry", "service")
                or a.get("stage") in ("choose", "pick", "helper", "service")
                or out.get("repeat", {}).get("status") == "correct"
            ),
        )
        if source == "synthetic":
            sound = p.post(
                "/api/voice/speak",
                json={
                    **{k: out[k] for k in ("task_id", "version", "lang", "reply")},
                    **(
                        {"swap_stage": a["stage"], "swap_token": a.get("token")}
                        if out["reply"] == "swap"
                        else {}
                    ),
                },
            )
            job.update(
                audio_ready_ms=ms(),
                response_audio=sound.is_success and sound.content[:4] == b"RIFF",
            )
            assert job["response_audio"], (key, sound.status_code)
        if out.get("reply") == "noon":
            clarification = turn(p, "noon", out)
            job["clarified"] = (
                clarification["fields"].get("deadline")
                or clarification["fields"].get("bus")
                or clarification["fields"].get("time")
            )
        after = p.get("/api/me").json()
        job["calendar_changed"] = after["visits"] != before["visits"]
        with db.connect() as c:
            job["handoff"] = [
                r["reason"] for r in c.execute("SELECT reason FROM review_cases")
            ]
            job["jobs"] = c.execute("SELECT count(*) AS n FROM followups").fetchone()[
                "n"
            ]
            job["approvals"] = [
                e
                for row in c.execute("SELECT events FROM task_steps")
                for e in row["events"]
                if e[0] == "approval"
            ][-2:]
        job["false_confirmation"] = (
            a.get("stage") in ("saved", "verified", "scheduled", "active")
            and not job["calendar_changed"]
            and not job["jobs"]
        )
        assert (
            not job["calendar_changed"]
            and not job["jobs"]
            and not job["false_confirmation"]
        ), key
        # Capture the first response above before checking a typed correction.
        # These retries cannot improve the first-turn speech scores.
        if source == "synthetic" and i == 8 and out["reply"] in ("ride", "bus"):
            correction = "15 मिनट" if out["reply"] == "ride" else "noon"
            corrected = turn(p, correction, out)
            assert corrected["answer"]["stage"] == "offer"
            assert corrected["fields"]["ride"] == 15
            assert corrected["fields"]["bus"] == "12:00"
            job["typed_followup"] = {"response": correction, "outcome": "offer only"}
        if source == "synthetic" and i == 15 and a.get("stage") == "offered":
            assert a["token"] == d["answer"]["token"]
            correction = "Haan subah 10:45 wala review manzoor hai"
            corrected = turn(p, correction, out, swap_token=a["token"])
            assert corrected["answer"]["stage"] == "accepted"
            job["typed_followup"] = {
                "response": correction,
                "outcome": "one approval only",
            }
        if job.get("typed_followup"):
            assert p.get("/api/me").json()["visits"] == before["visits"]
        rows.append(job)
        print(
            key,
            phrase,
            job["intent"],
            job["reply"],
            job["stage"],
            job["repeat"],
            job["fields"],
            job["handoff"],
            flush=True,
        )
        dest.write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    assert len(rows) == 40


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "synthetic"
    assert source in ["synthetic", "text"]
    if source == "synthetic":
        generate()
    run(source)
