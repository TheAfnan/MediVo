import hmac
import json
import os
import secrets
from datetime import datetime, time, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import psycopg
from cryptography.fernet import Fernet
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
IST = ZoneInfo("Asia/Kolkata")
PROFILES = {
    "MV-1042": ("patient", "Meera Sharma", "मीरा शर्मा"),
    "MV-2086": ("patient", "Arjun Mehta", "अर्जुन मेहता"),
    "ST-0001": ("staff", "Desk operator", "कर्मचारी"),
    "HP-0001": ("helper", "Pickup helper", "सहायक"),
}


def secret_file(path, create):
    if not path.exists():
        with path.open("xb") as f:
            path.chmod(0o600)
            f.write(create() + b"\n")
    return path.read_bytes().strip()


class Store:
    """One private Unix-socket Postgres cluster per isolated local installation."""

    def __init__(self, folder=ROOT / ".runtime"):
        self.folder = folder.resolve()
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.folder.chmod(0o700)
        os.environ["XDG_RUNTIME_DIR"] = str(self.folder)
        import pgserver

        db = self.folder / "pg"
        db.mkdir(mode=0o700, exist_ok=True)
        if len(str(db)) > 86 or " " in str(db):
            raise ValueError(
                "Use a shorter install directory without spaces for the private PostgreSQL socket."
            )
        self.server = pgserver.get_server(db)
        self.uri = self.server.get_uri()
        self.cipher = Fernet(
            secret_file(self.folder / "fields.key", Fernet.generate_key)
        )
        self.mac = secret_file(
            self.folder / "index.key", lambda: secrets.token_hex(32).encode()
        )
        self.pin = secret_file(
            self.folder / "inbox-pin.txt",
            lambda: f"{secrets.randbelow(10**8):08}".encode(),
        )
        self.setup()

    def connect(self):
        return psycopg.connect(self.uri, row_factory=dict_row, connect_timeout=3)

    def pack(self, data):
        return self.cipher.encrypt(json.dumps(data, ensure_ascii=False).encode())

    def unpack(self, data):
        return json.loads(self.cipher.decrypt(bytes(data)))

    def tag(self, namespace, value):
        return hmac.digest(self.mac, f"{namespace}|{value}".encode(), "sha256").hex()

    def setup(self, reset=False):
        with self.connect() as c:
            c.execute("SELECT pg_advisory_xact_lock(122933)")
            c.execute("CREATE TABLE IF NOT EXISTS migration(name text PRIMARY KEY)")
            for p in sorted((ROOT / "server/migrations").glob("*.sql")):
                if not c.execute(
                    "SELECT 1 FROM migration WHERE name=%s", (p.name,)
                ).fetchone():
                    c.execute(p.read_text())
                    if p.name == "004.sql":
                        from .catalog import seed_catalog

                        seed_catalog(c)
                    c.execute("INSERT INTO migration VALUES(%s)", (p.name,))
            if reset:
                c.execute(
                    "TRUNCATE line_access,reminder_inbox,follow_receipts,followups,call_returns,time_checks,swap_requests,swap_pairs,appointment_changes,clinic_days,clinic_calendar,task_steps,clinic_sources,demo_conditions,intake,review_cases,staff_sessions,history,visits,sessions,challenges,audit,people RESTART IDENTITY"
                )
                from .catalog import seed_catalog

                seed_catalog(c)
                c.execute("INSERT INTO clinic_calendar(singleton) VALUES(true)")
            if not c.execute("SELECT 1 FROM people LIMIT 1").fetchone():
                self.seed(c)
            else:
                # Detect lost keys at startup instead of silently reseeding unrelated records.
                profile = c.execute(
                    "SELECT profile FROM people WHERE lookup=%s",
                    (self.tag("id", "MV-1042"),),
                ).fetchone()
                if not profile:
                    raise RuntimeError("Local key does not match this demo database")
                self.unpack(profile["profile"])

            c.execute(
                "INSERT INTO people VALUES (%s,'helper',%s,%s) ON CONFLICT (lookup) DO NOTHING",
                (
                    uuid4(),
                    self.tag("id", "HP-0002"),
                    self.pack(
                        {"code": "HP-0002", "en": "Second helper", "hi": "दूसरे सहायक"}
                    ),
                ),
            )
            c.execute(
                "INSERT INTO people VALUES (%s,'patient',%s,%s) ON CONFLICT (lookup) DO NOTHING",
                (
                    uuid4(),
                    self.tag("id", "MV-3010"),
                    self.pack(
                        {"code": "MV-3010", "en": "Riya Singh", "hi": "रिया सिंह"}
                    ),
                ),
            )

    def seed(self, c):
        now = datetime.now(IST)
        day = now.date() + timedelta(days=3)
        if day.weekday() == 6:
            day += timedelta(days=1)
        people = {}
        for code, (role, en, hi) in PROFILES.items():
            people[code] = uuid4()
            c.execute(
                "INSERT INTO people VALUES (%s,%s,%s,%s)",
                (
                    people[code],
                    role,
                    self.tag("id", code),
                    self.pack({"code": code, "en": en, "hi": hi}),
                ),
            )

        def visit(code, hr, minute, kind, clinician, days_ago=None, ago=1):
            visit_id = uuid4()
            date = day if days_ago is None else now.date() - timedelta(days=days_ago)
            start = datetime.combine(date, time(hr, minute), IST)
            state = "open" if not code else "completed" if days_ago else "confirmed"
            payload = self.pack(
                {"service": kind, "duration": 30, "room": 2 if kind == "scan" else 5}
            )
            c.execute(
                "INSERT INTO visits VALUES (%s,%s,%s,%s,%s,%s)",
                (visit_id, people.get(code), start, clinician, state, payload),
            )
            if code:
                timestamp = (
                    start + timedelta(minutes=30)
                    if days_ago
                    else now - timedelta(hours=ago)
                )
                c.execute(
                    "INSERT INTO history(owner,visit,event,happened) VALUES (%s,%s,%s,%s)",
                    (people[code], visit_id, state, timestamp),
                )

        visit("MV-1042", 9, 30, "scan", "scan", ago=28)
        visit("MV-1042", 12, 15, "review", "A", ago=27)
        visit("MV-2086", 10, 45, "review", "A", ago=12)
        visit(None, 11, 0, "review", "B")
        visit("MV-1042", 14, 0, "consult", "A", days_ago=12)

    def audit(self, c, key, event):
        c.execute("INSERT INTO audit(bucket,event) VALUES (%s,%s)", (key, event))

    def throttled(self, c, bucket, event, maximum, period):
        # Serialize the count and append across concurrent requests for this bucket.
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (bucket,))
        n = c.execute(
            """SELECT count(*) AS n FROM audit WHERE bucket=%s AND event=%s
            AND happened > now() - %s::interval""",
            (bucket, event, period),
        ).fetchone()["n"]
        if n >= maximum:
            self.audit(c, bucket, "throttled")
            return True
        self.audit(c, bucket, event)
        return False

    def expire(self, c):
        c.execute("DELETE FROM challenges WHERE expires <= now()")
        c.execute("DELETE FROM sessions WHERE expires <= now()")
        c.execute("DELETE FROM audit WHERE happened < now()-interval '7 days'")

    def visit_data(self, row):
        return dict(
            id=str(row["id"]),
            starts=row["starts"].astimezone(IST).isoformat(),
            clinician=row["clinician"],
            state=row["state"],
            **self.unpack(row["details"]),
        )
