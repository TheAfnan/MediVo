"""Fictional clinic calendar. All capacity decisions and writes use the same transaction."""

from datetime import date, datetime, time, timedelta
from uuid import uuid4

from psycopg.types.json import Jsonb

from . import catalog
from .db import IST

DURATION = 30
GAP = 15
BOARD = 10
WINDOW = 30


def now():
    return datetime.now(IST)


def clock(minutes):
    return f"{minutes // 60:02}:{minutes % 60:02}"


def mins(stamp):
    return int(stamp[:2]) * 60 + int(stamp[3:5])


def view(db, row):
    v = db.visit_data(row)
    return {**v, "revision": row["revision"]}


def future(c, db, owner):
    rows = c.execute(
        "SELECT * FROM visits WHERE owner=%s AND state='confirmed' AND starts>%s ORDER BY starts,id",
        (owner, now()),
    ).fetchall()
    return [view(db, x) for x in rows]


def settings(c):
    # The clinic has one operator policy row. Lock it before day creation and
    # write checks so workers cannot race vacancy creation or change a delay.
    return c.execute(
        "SELECT * FROM clinic_calendar WHERE singleton FOR UPDATE"
    ).fetchone()


def add_open(c, db, service, doctor, stamp):
    c.execute(
        """INSERT INTO visits(id,owner,starts,clinician,state,details)
    VALUES(%s,NULL,%s,%s,'open',%s) ON CONFLICT DO NOTHING""",
        (
            uuid4(),
            stamp,
            doctor,
            db.pack(
                {
                    "service": service,
                    "duration": DURATION,
                    "room": catalog.SERVICES[service][3],
                }
            ),
        ),
    )


def seed_day(c, db, day):
    if not c.execute(
        "INSERT INTO clinic_days VALUES(%s) ON CONFLICT DO NOTHING RETURNING day",
        (day,),
    ).fetchone():
        return
    # The original demo day has only one morning review opening. Other
    # departments and later dates still have routine availability.
    anchor = c.execute("""SELECT (starts AT TIME ZONE 'Asia/Kolkata')::date AS day FROM visits
           WHERE clinician='A' AND (starts AT TIME ZONE 'Asia/Kolkata')::time='12:15'
           ORDER BY starts LIMIT 1""").fetchone()
    special = anchor and day == anchor["day"]
    for service, who, hours in [
        ("scan", "scan", [540, 570, 600, 660, 810, 870, 960]),
        ("consult", "C", [540, 600, 660, 720, 840, 900, 990]),
        ("dental", "D", [570, 630, 690, 810, 930, 990]),
        ("review", "A", ([] if special else [585, 630, 690]) + [840, 930]),
        ("review", "B", ([] if special else [540, 600, 660]) + [780, 900, 960]),
    ]:
        for minute in hours:
            add_open(
                c,
                db,
                service,
                who,
                datetime.combine(day, time(minute // 60, minute % 60), IST),
            )


def travel_limits(f, visits, old, delay):
    end = mins(f["bus"]) - BOARD - f["ride"]
    earliest = max(
        [0]
        + [
            mins(v["starts"][11:16]) + v["duration"] + GAP
            for v in visits
            if v["service"] == "scan" and v["starts"][:10] == old["starts"][:10]
        ]
    )
    return {
        "earliest": clock(earliest),
        "latest": clock(max(0, end - old["duration"] - delay)),
        "leave": clock(max(0, end)),
        "bus": f["bus"],
        "ride": f["ride"],
        "boarding": BOARD,
        "delay": delay,
    }


def margin(trip, v):
    return (
        mins(trip["bus"])
        - trip["ride"]
        - trip["boarding"]
        - trip["delay"]
        - v["duration"]
        - mins(v["starts"][11:16])
    )


def available_for_patient(v, visits, old, delay=0):
    t = datetime.fromisoformat(v["starts"])
    for other in visits:
        if old and other["id"] == old["id"]:
            continue
        stamp = datetime.fromisoformat(other["starts"])
        if t.date() != stamp.date():
            continue
        if t < stamp + timedelta(
            minutes=other["duration"] + GAP
        ) and stamp < t + timedelta(minutes=v["duration"] + GAP + delay):
            return False
        if (v["service"], other["service"]) == ("review", "scan") and t < stamp:
            return False
        if (v["service"], other["service"]) == ("scan", "review") and t > stamp:
            return False
    return True


def choices(c, db, uid, f, old, policy):
    day = date.fromisoformat(f["date"])
    if not now().date() <= day <= now().date() + timedelta(days=WINDOW):
        return [], None, False
    seed_day(c, db, day)
    visits = future(c, db, uid)
    trip = None
    if f["intent"] == "trip":
        trip = travel_limits(f, visits, old, policy["delay_minutes"])
        if margin(trip, old) >= 0 and available_for_patient(
            old, visits, old, trip["delay"]
        ):
            return [], trip, True
    if policy["scenario"] == "full":
        return [], trip, False
    start = datetime.combine(day, time(), IST)
    rows = c.execute(
        """SELECT * FROM visits v WHERE v.state='open'
        AND starts>=%s AND starts<%s AND starts>%s
        AND NOT EXISTS (SELECT 1 FROM visits b WHERE b.clinician=v.clinician AND b.state='confirmed'
            AND b.starts<v.starts+interval '30 minutes' AND v.starts<b.starts+interval '30 minutes')
        ORDER BY starts,clinician""",
        (start, start + timedelta(days=1), now()),
    ).fetchall()
    options = []
    for row in rows:
        v = view(db, row)
        if v["service"] != f["service"] or v["duration"] != DURATION:
            continue
        if v["clinician"] not in (catalog.SERVICES[v["service"]][4] or ["scan"]):
            continue
        if f.get("provider") and v["clinician"] != f["provider"]:
            continue
        if old and v["starts"] == old["starts"]:
            continue
        m = mins(v["starts"][11:16])
        if f.get("deadline") and m >= mins(f["deadline"]):
            continue
        if f.get("period") and ("am" if m < 720 else "pm") != f["period"]:
            continue
        if trip and (margin(trip, v) < 0 or m < mins(trip["earliest"])):
            continue
        if not available_for_patient(v, visits, old, trip["delay"] if trip else 0):
            continue
        options.append(v)
    if f.get("time"):
        options.sort(key=lambda v: abs(mins(v["starts"][11:16]) - mins(f["time"])))
    elif trip:
        options.sort(key=lambda v: v["starts"], reverse=True)
    return options, trip, False


def commit(c, db, uid, task, version, request_id, f, a, policy, events):
    """A confirmation is valid only for the exact records read back to this owner."""
    old = a.get("old")
    slot = a.get("slot")
    if old:
        row = c.execute(
            "SELECT * FROM visits WHERE id=%s AND owner=%s AND state='confirmed' AND starts>%s FOR UPDATE",
            (old["id"], uid, now()),
        ).fetchone()
        if not row or view(db, row) != old:
            return "changed"
    if now() >= datetime.fromisoformat(a["until"]):
        return "expired"
    if slot:
        if policy["scenario"] in ("lose", "backup"):
            removed = c.execute(
                "DELETE FROM visits WHERE id=%s AND state='open' RETURNING starts",
                (slot["id"],),
            ).fetchone()
            if removed and policy["scenario"] == "backup":
                add_open(
                    c,
                    db,
                    "review",
                    "B",
                    removed["starts"].astimezone(IST).replace(hour=10, minute=30),
                )
            c.execute("UPDATE clinic_calendar SET scenario='normal'")
        options, trip, keep = choices(c, db, uid, f, old, policy)
        if slot not in options or trip != a.get("trip") or keep:
            return "conflict"
        row = c.execute(
            "SELECT * FROM visits WHERE id=%s AND state='open' AND owner IS NULL FOR UPDATE",
            (slot["id"],),
        ).fetchone()
        if not row or view(db, row) != slot:
            return "conflict"
    events.extend([["approval", "accepted"], ["availability", "checked"]])
    action = "rescheduled" if slot and old else "cancelled" if old else "confirmed"
    if old:
        updated = c.execute(
            "UPDATE visits SET state=%s,revision=revision+1 WHERE id=%s AND owner=%s AND revision=%s AND state='confirmed'",
            (action, old["id"], uid, old["revision"]),
        )
        from .exchange import visit_changed

        visit_changed(c, db, uid, old["id"])
        if updated.rowcount != 1:
            raise RuntimeError("Original appointment changed during locked write")
        add_open(
            c,
            db,
            old["service"],
            old["clinician"],
            datetime.fromisoformat(old["starts"]),
        )
    if slot:
        row = c.execute(
            """UPDATE visits SET owner=%s,state='confirmed',revision=revision+1
                         WHERE id=%s AND revision=%s AND state='open' RETURNING *""",
            (uid, slot["id"], slot["revision"]),
        ).fetchone()
        if not row:
            raise RuntimeError("Calendar changed during locked write")
    receipt = {
        "action": action,
        "old": old,
        "slot": slot,
        "trip": a.get("trip"),
        "margin": a.get("margin"),
    }
    operation = uuid4()
    c.execute(
        "INSERT INTO history(owner,visit,event,happened) VALUES(%s,%s,%s,now())",
        (uid, (slot or old)["id"], action),
    )
    c.execute(
        """INSERT INTO appointment_changes(operation,owner,task,offer_version,request_id,receipt)
             VALUES(%s,%s,%s,%s,%s,%s)""",
        (operation, uid, task, version, request_id, db.pack(receipt)),
    )
    db.audit(c, db.tag("actor", str(uid)), action)
    events.append(["calendar", action])
    if policy["scenario"] == "timeout":
        events.append(["calendar", "timeout"])
        c.execute("UPDATE clinic_calendar SET scenario='normal'")
    a.clear()
    a.update(kind="schedule", stage="pending", operation=str(operation), **receipt)
    return None


def verify(c, db, uid, a):
    # Invoked after COMMIT. No inference from an HTTP response or client state.
    record = c.execute(
        "SELECT * FROM appointment_changes WHERE operation=%s AND owner=%s FOR UPDATE",
        (a["operation"], uid),
    ).fetchone()
    if not record:
        return
    receipt = db.unpack(record["receipt"])
    if any(a.get(k) != v for k, v in receipt.items()):
        return
    ok = True
    for key in ("slot", "old"):
        expected = receipt[key]
        if not expected:
            continue
        row = c.execute(
            "SELECT * FROM visits WHERE id=%s AND owner=%s", (expected["id"], uid)
        ).fetchone()
        state = "confirmed" if key == "slot" else receipt["action"]
        if not row or view(db, row) != {
            **expected,
            "state": state,
            "revision": expected["revision"] + 1,
        }:
            ok = False
    if not ok and record["verified"]:
        a["stage"] = "obsolete"
        return
    if not record["verified"]:
        mismatch = (
            c.execute("SELECT scenario FROM clinic_calendar").fetchone()["scenario"]
            == "mismatch"
        )
        ok = ok and not mismatch
        if ok:
            c.execute(
                "UPDATE appointment_changes SET verified=now() WHERE operation=%s",
                (a["operation"],),
            )
        c.execute(
            """UPDATE task_steps SET events=events || %s WHERE task=%s AND version=%s
            AND NOT events @> %s""",
            (
                Jsonb([["verification", "verified" if ok else "pending"]]),
                record["task"],
                record["offer_version"] + 1,
                Jsonb([["verification", "verified" if ok else "pending"]]),
            ),
        )
    if ok:
        a["stage"] = "saved"
