"""Phone call entry. Only the clinic console can issue a real phone PIN."""

import argparse
import hmac
import re
import secrets
from dataclasses import dataclass, field
from time import monotonic
from uuid import UUID, uuid4

from .phone import Call

GREETING = (
    ("hi", "मेडिवो में आपका स्वागत है। हिन्दी के लिए एक दबाएँ।"),
    ("en", "For English, press two."),
    ("hi", "हिंग्लिश के लिए तीन दबाएँ।"),
)
LANGS = {"1": "hi", "2": "en", "3": "mix"}


def provision(db, code, revoke=False, *, demo_pin=None):
    """Issue or rotate access for a synthetic patient, invalidating existing calls."""
    with db.connect() as c:
        person = c.execute(
            "SELECT id,lookup FROM people WHERE lookup=%s AND role='patient' FOR UPDATE",
            (db.tag("id", code),),
        ).fetchone()
        if not person:
            raise ValueError("Unknown patient")
        if revoke:
            c.execute("DELETE FROM line_access WHERE owner=%s", (person["id"],))
            db.audit(c, person["lookup"], "line_revoked")
            return
        if demo_pin is not None and (
            code != "MV-1042" or not re.fullmatch("[0-9]{6}", demo_pin)
        ):
            raise ValueError("Expected a six-digit trial PIN for the demo patient.")
        pin = demo_pin if demo_pin is not None else f"{secrets.randbelow(1000000):06d}"
        revision = uuid4()
        c.execute(
            """INSERT INTO line_access VALUES(%s,%s,%s)
            ON CONFLICT (owner) DO UPDATE SET verifier=excluded.verifier, revision=excluded.revision""",
            (person["id"], db.tag("line_pin", str(revision) + pin), revision),
        )
        db.audit(c, person["lookup"], "line_issued")
        return pin


@dataclass
class Incoming(Call):
    # A browser rehearsal is already bound to a patient session. Its temporary
    # practice PIN cannot be presented on the carrier line.
    practice: str = field(default="", repr=False)
    lookup: str = field(default="", repr=False)
    revision: UUID | None = None
    verified: bool = False
    attempts: int = 0
    misses: int = 0

    def start(self, rehearsal=False):
        if rehearsal:
            self.practice = f"{secrets.randbelow(1000000):06d}"
        self.show(
            "language",
            "Choose a language",
            "",
            {"1": "हिन्दी", "2": "English", "3": "Hinglish"},
        )

    @property
    def width(self):
        return {"member": 4, "pin": 6}.get(self.stage, 1)

    def render(self):
        screen = super().render()
        screen["verified"] = self.verified
        if self.practice and self.stage in ("member", "pin"):
            screen["practice"] = self.practice
        return screen

    def spoken(self):
        if self.stage == "language":
            return "मेडिवो में आपका स्वागत है। हिन्दी के लिए एक, इंग्लिश के लिए दो, हिंग्लिश के लिए तीन दबाएँ।"
        if self.stage in ("member", "pin", "closed"):
            return self.detail
        return super().spoken()

    def welcome(self):
        self.show(
            "welcome",
            self.t("Welcome to Medivo", "मेडिवो में आपका स्वागत है", "मेडिवो में आपका वेलकम है"),
            self.t("This is a demo clinic.", "यह एक डेमो क्लिनिक है।"),
            {
                "1": self.t("My appointments", "मेरी मुलाकातें", "मेरे अपॉइंटमेंट"),
                "5": self.t("Clinic directions", "क्लिनिक का पता", "क्लिनिक की लोकेशन"),
            },
        )

    def identify(self, retry=False):
        self.lookup = ""
        prefix = (
            self.t(
                "We couldn't verify those details. ",
                "जानकारी सही नहीं है। ",
                "डिटेल्स मैच नहीं हुईं। ",
            )
            if retry
            else ""
        )
        self.show(
            "member",
            self.t("Patient ID", "मरीज़ की आईडी", "पेशेंट आईडी"),
            prefix
            + self.t(
                "Enter the four digits of your patient ID.",
                "मरीज़ की आईडी के चार अंक दबाएँ।",
                "पेशेंट आईडी के चार डिजिट दबाएँ।",
            ),
        )

    def credential(self, c):
        if not self.verified or not self.revision or self.until <= monotonic():
            return None
        return c.execute(
            """SELECT p.id,p.lookup FROM people p JOIN line_access a ON p.id=a.owner
            WHERE p.role='patient' AND p.id=%s AND a.revision=%s FOR SHARE OF a""",
            (self.owner, self.revision),
        ).fetchone()

    def authenticate(self, db, digits):
        if self.practice:
            # This path never queries or modifies real phone PINs.
            with db.connect() as c:
                own = c.execute(
                    "SELECT 1 FROM people WHERE id=%s AND lookup=%s AND role='patient'",
                    (self.owner, self.lookup),
                ).fetchone()
            return bool(own) and hmac.compare_digest(self.practice, digits)
        with db.connect() as c:
            if db.throttled(c, self.lookup, "line_attempt", 8, "15 minutes"):
                return False
            row = c.execute(
                """SELECT p.id,a.verifier,a.revision FROM people p
                         JOIN line_access a ON p.id=a.owner
                         WHERE p.lookup=%s AND p.role='patient'""",
                (self.lookup,),
            ).fetchone()
            revision = row["revision"] if row else uuid4()
            check = db.tag("line_pin", str(revision) + digits)
            if (
                not hmac.compare_digest(check, row["verifier"] if row else "0" * 64)
                or not row
            ):
                db.audit(c, self.lookup, "line_denied")
                return False
            self.owner, self.revision = row["id"], revision
            db.audit(c, self.lookup, "line_verified")
            return True

    def close(self):
        self.practice = self.lookup = ""
        self.verified = False
        self.show(
            "closed",
            self.t("Call ended", "कॉल समाप्त"),
            self.t(
                "The call has ended. Please contact the clinic for help.",
                "कॉल समाप्त हो गई है। सहायता के लिए क्लिनिक से संपर्क करें।",
                "कॉल खत्म हो गई है। हेल्प के लिए क्लिनिक से कॉन्टैक्ट करें।",
            ),
        )

    def key(self, digit, db, send):
        if self.stage == "closed":
            return
        if self.verified:
            return super().key(digit, db, send)
        if self.stage == "language":
            if digit in LANGS:
                self.lang = LANGS[digit]
                self.welcome()
            return
        if self.stage == "welcome":
            if digit == "*":
                self.start()
            elif digit == "1":
                self.identify()
            elif digit == "5":
                self.op = "5"
                self.services()
            return
        if self.stage in ("member", "pin"):
            if digit == "*":
                self.lookup = ""
                self.welcome()
                return
            if len(digit) != self.width or not re.fullmatch("[0-9]+", digit):
                return
            if self.stage == "member":
                self.lookup = db.tag("id", "MV-" + digit)
                self.show(
                    "pin",
                    self.t("Phone PIN", "फ़ोन पिन"),
                    self.t(
                        "Enter your six digit clinic phone PIN.",
                        "क्लिनिक से मिले फ़ोन पिन के छह अंक दबाएँ।",
                        "अपना छह डिजिट का क्लिनिक पिन डालें।",
                    ),
                )
                return
            if self.authenticate(db, digit):
                self.verified = True
                self.practice = self.lookup = ""
                self.home()
            else:
                self.attempts += 1
                if self.attempts >= 3:
                    self.close()
                else:
                    self.identify(True)
            return
        # Explicit public allowlist. Never dispatch a guest to patient actions.
        if digit == "*":
            if self.stage == "guide":
                self.services()
            else:
                self.welcome()
        elif self.stage == "services" and digit in self.options:
            self.service = self.rows[int(digit) - 1][1]
            self.guide(db)
            if self.stage == "issue":
                self.detail = self.t("Contact the clinic.", "क्लिनिक से संपर्क करें।")


def main():
    from .db import Store

    parser = argparse.ArgumentParser(
        description="Manage demo phone access on the clinic computer."
    )
    parser.add_argument("action", choices=["issue", "revoke"])
    parser.add_argument("patient", help="Patient ID, for example MV-1042")
    args = parser.parse_args()
    try:
        pin = provision(Store(), args.patient, args.action == "revoke")
    except ValueError as e:
        parser.error(str(e))
    if pin:
        print(f"New clinic phone PIN for {args.patient} is {pin}. Share privately.")
    else:
        print("Phone access revoked.")


if __name__ == "__main__":
    main()
