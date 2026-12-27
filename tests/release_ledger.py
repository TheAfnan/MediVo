"""After closing each E1 browser run, reopen its PostgreSQL files and inspect the ledger."""

import json
import sys

from server.db import ROOT, Store
from tests.test_portal import A, B


def audit(mode):
    db = Store(ROOT / ".rehearsal")
    doc = {
        "scenario": mode,
        "source": "Reopened isolated PostgreSQL cluster, after browser shutdown",
    }
    with db.connect() as c:

        def scalar(sql, *args):
            return c.execute(sql, args).fetchone()["n"]

        doc["review_times"] = []
        for code in [A, B]:
            visits = c.execute(
                """SELECT v.* FROM visits v JOIN people p ON v.owner=p.id WHERE
                p.lookup=%s AND v.state='confirmed' ORDER BY starts""",
                (db.tag("id", code),),
            ).fetchall()
            doc["review_times"].append(
                [db.visit_data(v)["starts"][11:16] for v in visits]
            )
        doc["verified_pairs"] = scalar(
            "SELECT COUNT(*) AS n FROM swap_pairs WHERE state='verified'"
        )
        doc["swapped_history"] = scalar(
            "SELECT count(*) n FROM history WHERE event='swapped'"
        )
        doc["single_view"] = scalar(
            "SELECT count(*) n FROM followups WHERE state='used'"
        )
        doc["delivered"] = scalar("SELECT count(*) n FROM reminder_inbox")
        doc["receipts"] = scalar("SELECT count(*) n FROM follow_receipts")
        doc["matched_after_one_miss"] = scalar(
            "SELECT count(*) n FROM time_checks WHERE status='matched' AND errors=1"
        )
        doc["staff_reasons"] = [
            r["reason"] for r in c.execute("SELECT reason FROM review_cases")
        ]
        doc["approval_owners"] = scalar(
            "SELECT count(distinct owner) n FROM swap_requests WHERE approved IS NOT NULL"
        )
        assert not scalar(
            "SELECT count(*) n FROM swap_pairs WHERE state IN ('pending','open')"
        )
    ok = mode in ("success", "repeat")
    assert doc["review_times"] == (
        [["09:30", "10:45"], ["12:15"]] if ok else [["09:30", "12:15"], ["10:45"]]
    ), doc
    assert (
        doc["verified_pairs"]
        == doc["single_view"]
        == doc["delivered"]
        == doc["matched_after_one_miss"]
        == int(ok)
    ), doc
    assert doc["swapped_history"] == doc["approval_owners"] == 2 * int(ok), doc
    assert doc["receipts"] == 2 * int(ok), doc
    if mode == "delay":
        assert "travel" in doc["staff_reasons"]
    (ROOT / "evidence" / f"phase8-ledger-{mode}.json").write_text(
        json.dumps(doc, indent=2)
    )
    print("PASS", mode, "database read-back", doc, flush=True)


if __name__ == "__main__":
    audit(sys.argv[1])
