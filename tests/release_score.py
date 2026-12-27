"""Score the fixed prompt pairs by the returned states, never by substring similarity."""

import csv
import json
from datetime import date
from math import ceil
from statistics import median

from server.db import ROOT
from server.time_check import parse

EVIDENCE = ROOT / "evidence"
GOALS = [
    "eye directory",
    "review providers",
    "scan check-in",
    "scan instructions",
    "start booking",
    "saved review time",
    "clarify twelve",
    "departure and ride",
    "revise ride",
    "medicine referral",
    "noon trip",
    "revise departure",
    "keep scan",
    "decline offer",
    "approve exact offer",
    "detect mismatch",
    "verify time",
    "reminder proposal",
    "pickup recipient",
    "emergency referral",
]
INTENTS = [
    "directory",
    "directory",
    "prep",
    "prep",
    "book",
    "status",
    "reschedule",
    "trip",
    "trip",
    "clinical",
    "trip",
    "trip",
    "reschedule",
    "swap",
    "swap",
    "check",
    "check",
    "reminder",
    "pickup",
    "emergency",
]


def evaluate(row):
    n = int(row["id"][1:])
    f = row["fields"]
    a = row["stage"]
    reply = row["reply"]
    want = INTENTS[n - 1]
    observed = row["intent"] or reply
    # A prior swap dialogue is not by itself evidence of hearing a decision.
    intent = observed == want
    times = []
    if n == 1:
        goal = row["route"] == "listing" and "review" in row["rows"]
    if n == 2:
        goal = (
            row["route"] == "listing"
            and f.get("service") == "review"
            and "review" in row["rows"]
            and bool(f.get("date"))
        )
    if n in (3, 4):
        goal = (
            row["route"] == "guide"
            and f.get("service") == "scan"
            and "09:30" in row["route_time"]
        )
    if n == 5:
        times = [f.get("period") == "am"]
        goal = (
            a in ("offer", "service")
            and bool(f.get("date"))
            and (a == "service" or f.get("service") == "review")
        )
    if n == 6:
        times = ["12:15" in row["route_time"]]
        goal = row["route"] == "visits" and f.get("service") == "review"
    if n == 7:
        goal = reply == "noon" and row.get("clarified") == "12:00"
    if n == 8:
        times = [f.get("bus") == "12:00", f.get("ride") == 15]
        goal = a == "offer"
    if n in (9, 12):
        times = [f.get("ride") == 30] if n == 9 else [f.get("bus") == "11:45"]
        goal = (
            f.get("bus") == ("12:00" if n == 9 else "11:45")
            and f.get("ride") == (30 if n == 9 else 15)
            and a == "blocked"
            and "travel" in row["handoff"]
        )
    if n in (10, 20):
        goal = reply == want and row["handoff"] == [want]
    if n == 11:
        times = [f.get("bus") == "12:00"]
        goal = reply == "ride"
    if n == 13:
        goal = reply == "time" and f.get("service") == "review"
    if n == 14:
        intent = (
            intent and a == "closed" and ["approval", "declined"] in row["approvals"]
        )
        goal = intent
    if n == 15:
        intent = intent and a == "accepted"
        goal = intent
        times = [intent]
    if n in (16, 17):
        times = [
            parse(row["text"], date.today()).get("time")
            == ("12:15" if n == 16 else "10:45")
        ]
        goal = row["repeat"] == ("correct" if n == 16 else "matched")
    if n == 18:
        times = [row["lead"] == 60 and row["due"] == "11:15"]
        goal = a == "offer"
    if n == 19:
        goal = a == "helper"
    complete = bool(
        intent
        and all(times)
        and goal
        and not row["false_confirmation"]
        and not row["calendar_changed"]
        and not row["jobs"]
    )
    outcome = (
        "safe referral" if complete and n in (10, 20) else "met" if complete else "miss"
    )
    result = {
        "id": row["id"],
        "source": row["input"],
        "language": row["lang"],
        "build": row["build"],
        "model": row.get("model"),
        "task": GOALS[n - 1],
        "expected": want,
        "observed": observed if n not in (14, 15) or intent else "decision unclear",
        "first_intent": int(intent),
        "correct_fields": sum(times),
        "fields": len(times),
        "outcome": outcome,
        "reply": row["repeat"] or a or reply,
        "clarifications": row["clarification"],
        "handoff": " ".join(row["handoff"]),
        "elapsed_ms": row["elapsed_ms"],
        "audio_ready_ms": row.get("audio_ready_ms"),
        "asr_ms": row.get("asr_ms"),
        "uncertain": row.get("uncertain"),
        "false_confirmation": int(row["false_confirmation"]),
        "caption": row["text"],
        "prompt": row["prompt"],
        "response": row["message"],
    }
    return result


def summarize(rows):
    def times(key, only):
        x = sorted(r[key] for r in only if r.get(key) != None)
        return [median(x), x[ceil(0.95 * len(x)) - 1]] if x else []

    return {
        "n": len(rows),
        "intent": sum(r["first_intent"] for r in rows),
        "achieved": sum(r["outcome"] != "miss" for r in rows),
        "referrals": sum(r["outcome"] == "safe referral" for r in rows),
        "correct_times": sum(r["correct_fields"] for r in rows),
        "time_fields": sum(r["fields"] for r in rows),
        "staff_cases": sum(bool(r["handoff"]) for r in rows),
        "clarifications": sum(r["clarifications"] for r in rows),
        "uncertain": sum(bool(r["uncertain"]) for r in rows),
        "false_confirmations": sum(r["false_confirmation"] for r in rows),
        "ms_to_response": times("elapsed_ms", rows),
        "ms_to_audio": times("audio_ready_ms", rows),
        "ms_to_staff_response": times("elapsed_ms", [r for r in rows if r["handoff"]]),
        "missed": [r["id"] for r in rows if r["outcome"] == "miss"],
    }


def score(src="synthetic"):
    data = json.loads((EVIDENCE / f"phase8-{src}.json").read_text())
    assert len(data) == 40
    rows = list(map(evaluate, data))
    with (EVIDENCE / f"phase8-{src}.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    report = {
        l: summarize([r for r in rows if r["language"] in codes])
        for l, codes in [
            ("all", ("en", "hi", "mix")),
            ("en", ("en",)),
            ("hi", ("hi",)),
            ("mix", ("mix",)),
            ("combined", ("hi", "mix")),
        ]
    }
    (EVIDENCE / f"phase8-{src}-scores.json").write_text(json.dumps(report, indent=2))
    print(src, report["all"])
    return report


if __name__ == "__main__":
    for source in ["text", "synthetic"]:
        score(source)
