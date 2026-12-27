"""Run D1 against real stored clinic records. Export only redacted timings and policy decisions."""

import csv
import json
from itertools import product
from pathlib import Path

from server import calendar_service as cal
from server import catalog
from server import exchange as ex
from server.api import make_app
from server.db import ROOT, Store
from tests.test_exchange import (
    AFTER,
    BEFORE,
    MORNING,
    NOON,
    answer,
    count,
    get,
    prepare,
    say,
    times,
)
from tests.test_portal import A, B, client, login


def record(db):
    app = make_app(db)
    inbox = client(app)
    assert inbox.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).is_success
    patients = (client(app), client(app))
    for person, code in zip(patients, (A, B)):
        login(person, inbox, code)
    out = {}

    def snapshot():
        return {
            "review_starts_IST": [v[-1] for v in times(patients)],
            "committed_exchanges": count(db),
        }

    out["initial"] = snapshot()
    m, n = patients
    answer(prepare(m, MORNING), "waiting")
    out["opted_in"] = snapshot()
    second = prepare(n, NOON)
    first = get(m)
    out["private_readbacks"] = [d["message"] for d in (first, second)]
    answer(say(m, "confirm", first), "accepted")
    assert times(patients) == BEFORE
    out["one_approval"] = snapshot()
    answer(say(n, "confirm", second), "verified")
    answer(get(m), "verified")
    assert times(patients) == AFTER
    out["both_approved_and_verified"] = snapshot()
    with db.connect() as c:
        out["policy_log"] = [
            v["event"]
            for v in c.execute(
                "SELECT event FROM audit WHERE bucket='exchange' ORDER BY id"
            )
        ]
    Path("evidence/phase5-consent.json").write_text(json.dumps(out, indent=2))


def compare(db):
    db.setup(reset=True)
    cases = []
    with db.connect() as c:
        uids = [
            c.execute(
                "SELECT id FROM people WHERE lookup=%s", (db.tag("id", code),)
            ).fetchone()["id"]
            for code in (A, B)
        ]
        a, b = uids
        meera, other = [
            next(v for v in cal.future(c, db, uid) if v["service"] == "review")
            for uid in uids
        ]
        day = meera["starts"][:10]
        source = catalog.directory(c, "review", None)[0]["revision"]
        cal.settings(c)
        cal.seed_day(c, db, cal.date.fromisoformat(day))
        for delay, bus, ride, open_slot, opt in product(
            (0, 15, 30),
            ("11:45", "12:00", "12:30"),
            (15, 30),
            (False, True),
            (False, True),
        ):
            with c.transaction(force_rollback=True):
                c.execute("UPDATE clinic_calendar SET delay_minutes=%s", (delay,))
                if not open_slot:
                    c.execute(
                        "DELETE FROM visits WHERE state='open' AND clinician='B' AND starts AT TIME ZONE 'Asia/Kolkata'=%s::timestamp",
                        (day + " 11:00",),
                    )
                rule = cal.settings(c)
                req = {
                    "bus": bus,
                    "ride": ride,
                    "date": day,
                    "intent": "trip",
                    "service": "review",
                }
                opts, trip, keep = cal.choices(c, db, a, req, meera, rule)
                regular = meera if keep else opts[0] if opts else None
                before = regular["starts"][11:16] if regular else None
                after = before
                why = "vacancy" if before else "opted_out" if not opt else "travel"
                if not regular and opt:
                    peer = {
                        "old": other,
                        "source": source,
                        "low": "12:00",
                        "high": "12:59",
                    }
                    ex.join(c, db, b, peer, rule)
                    pref = {
                        "old": meera,
                        "source": source,
                        "low": trip["earliest"],
                        "high": trip["latest"],
                        "travel": {"bus": bus, "ride": ride},
                    }
                    joined = ex.join(c, db, a, pref, rule)
                    view = ex.project(c, db, a, joined)
                    if view["stage"] == "offered":
                        assert (
                            ex.project(c, db, b, {"ref": str(ex.find(c, b)["id"])})[
                                "starts"
                            ][11:16]
                            == "12:15"
                        )
                        after = view["starts"][11:16]
                        why = "exchange"
                # Independent arithmetic using the fixture durations, not the application's margin function.
                h, m = map(int, bus.split(":"))
                latest = h * 60 + m - ride - 10 - 30 - delay
                expected = "11:00" if open_slot and latest >= 660 else None
                expected_swap = expected or ("10:45" if opt and latest >= 645 else None)
                assert (before, after) == (expected, expected_swap), (
                    delay,
                    bus,
                    ride,
                    open_slot,
                    opt,
                    before,
                    after,
                )

                def slack(stamp, cutoff=latest):
                    if not stamp:
                        return None
                    hh, mm = map(int, stamp.split(":"))
                    return cutoff - hh * 60 - mm

                cases.append(
                    [
                        delay,
                        bus,
                        ride,
                        open_slot,
                        opt,
                        before or "no safe vacancy",
                        slack(before),
                        after or "no eligible time",
                        slack(after),
                        why,
                        int(bool(after)) - int(bool(before)),
                    ]
                )
    with Path("evidence/phase5-delay.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "delay_min",
                "bus_IST",
                "ride_min",
                "vacancy_available",
                "other_opt_in",
                "vacancy_only",
                "ordinary_margin_min",
                "with_matching",
                "matching_margin_min",
                "reason",
                "additional_fit",
            ]
        )
        writer.writerows(cases)
    assert len(cases) == 72
    for delay in [0, 15, 30]:
        subset = [v for v in cases if v[0] == delay]
        print(
            delay,
            len(subset),
            sum(v[6] is not None for v in subset),
            sum(v[8] is not None for v in subset),
            flush=True,
        )


if __name__ == "__main__":
    store = Store(ROOT / ".test-exchange-report")
    store.setup(reset=True)
    record(store)
    compare(store)
