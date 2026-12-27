"""Export an anonymized account of a lost booking and a separate delay, on test data only."""

import json
from pathlib import Path

from server.api import make_app
from server.db import ROOT, Store
from tests.test_portal import client, login
from tests.test_scheduling import BUS, answer, check, policy, trace, turn


def show(v):
    return {
        "service": v["service"],
        "department_or_clinician": v["clinician"],
        "start_IST": v["starts"][11:16],
        "duration": v["duration"],
    }


def report(db, mode):
    db.setup(reset=True)
    app = make_app(db)
    p = client(app)
    inbox = client(app)
    assert inbox.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
    login(p, inbox)
    steps = []

    def record(label, d):
        a = d.get("answer", {})
        steps.append(
            {
                "step": label,
                "offer_version_or_result": d.get("version"),
                "status": a.get("stage"),
                "calendar": [show(v) for v in check(p)],
                "proposed_or_verified": show(a["slot"]) if a.get("slot") else None,
                "travel": a.get("trip"),
                "minutes_to_spare": a.get("margin"),
                "events": trace(p, d) if d else [],
            }
        )

    record("Before", {})
    first = turn(p, BUS)
    assert answer(first, "offer")["margin"] == 5
    record("Proposed visit", first)
    policy(db, mode)
    second = turn(p, "confirm", first)
    assert steps[0]["calendar"] == [show(v) for v in check(p)]
    record("First approval revoked after availability changed", second)
    if mode == "backup":
        assert answer(second, "offer")["margin"] == 35
        third = turn(p, "confirm", second)
        assert answer(third, "saved")["slot"]["starts"][11:16] == "10:30"
        assert ["verification", "verified"] in trace(p, third)
        record("New approval and independently verified move", third)
    else:
        answer(second, "blocked")
    return steps


if __name__ == "__main__":
    db = Store(ROOT / ".test-replan")
    result = {mode: report(db, mode) for mode in ["backup", "delay"]}
    Path("evidence/phase4-replan.json").write_text(json.dumps(result, indent=2))
    print("Verified both replanning outcomes.")
