"""Demonstrate the approved 10:45 follow-up using isolated synthetic visits only."""

import json

from server import follow
from server.api import make_app
from server.db import ROOT, Store
from tests.test_exchange import get, ready, say
from tests.test_follow import advance, mine, open_pass
from tests.test_portal import client
from tests.test_recovery import heard, pair
from tests.test_scheduling import answer, turn


def run():
    db = Store(ROOT / ".test-follow-evidence")
    db.setup(reset=True)
    app = make_app(db)
    op = client(app)
    assert op.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
    m, b = pair(client(app), op, app)
    x, y = ready((m, b))
    answer(say(b, "confirm", y), "accepted")
    say(m, "confirm", x)
    confirmed = get(m)
    assert answer(confirmed, "verified")["starts"][11:16] == "10:45"
    d = heard(m, confirmed, "ten forty five in the morning", "matched")
    d = turn(m, "Kavya ko review ka pickup pass bhejo", d)
    answer(d, "offer")
    d = turn(m, "haan confirm kar do", d)
    grant = answer(d, "active")
    assert len(mine(m)) == 1 and mine(m)[0]["topic"] == "pickup"
    assert not mine(b)
    wrong = open_pass(app, db, grant["id"], "dev")
    helper = open_pass(app, db, grant["id"])
    again = open_pass(app, db, grant["id"])
    assert (
        set(helper.json()) == {"gate", "time"}
        and helper.json()["time"][11:16] == "11:15"
    )
    assert (
        wrong.status_code == again.status_code == 403 and again.json() == wrong.json()
    )
    d = turn(m, "Remind me one hour before the review", d)
    answer(d, "offer")
    d = turn(m, "Yes, confirm", d)
    sms = answer(d, "scheduled")
    assert sms["due"][11:16] == "09:45" and not follow.tick(db)
    assert advance(m, sms["id"], db).is_success
    assert follow.tick(db) == 1 and follow.tick(db) == 0
    saved = answer(get(m), "delivered")
    assert sms["receipt"] == saved["receipt"]
    assert "10:45" in saved["sms"]
    doc = {
        "source": "Synthetic follow-up after two independent swap approvals and a verified repeat-back. Local test clock advanced for one job only.",
        "appointment": grant["visit"]["starts"],
        "reminders_after_pass_consent": 0,
        "wrong_helper_http": wrong.status_code,
        "authorized_helper_response": helper.json(),
        "second_attempt_http": again.status_code,
        "second_attempt_response": again.json(),
        "scheduling_receipt": {
            k: sms[k] for k in ("stage", "receipt", "channel", "target", "due", "lead")
        },
        "delivery_receipt": {
            k: saved[k]
            for k in (
                "stage",
                "receipt",
                "simulated",
                "delivered_at",
                "sms",
                "attempts",
            )
        },
        "messages_after_second_worker_tick": 1,
        "other_patient_followups": len(mine(b)),
    }
    (ROOT / "evidence/phase7-receipts.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2)
    )
    print(
        "PASS verified 10:45 review, single 11:15 pickup, separate 09:45 SMS and delivery receipt"
    )


if __name__ == "__main__":
    run()
