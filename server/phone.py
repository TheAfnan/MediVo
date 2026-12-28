"""Authenticated keypad calls. Menus are transient. The clinic owns every write."""

import io
import wave
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from . import calendar_service as cal
from . import catalog, speech
from .answers import MONTHS

SERVICES = ("scan", "review", "consult", "dental")
MENU = (
    ("Book an appointment", "मुलाकात बुक करें", "अपॉइंटमेंट बुक करें"),
    ("Check appointments", "अपनी मुलाकातें सुनें", "अपॉइंटमेंट चेक करें"),
    ("Reschedule a visit", "समय बदलें", "अपॉइंटमेंट का टाइम बदलें"),
    ("Cancel a visit", "मुलाकात रद्द करें", "अपॉइंटमेंट कैंसल करें"),
    ("Clinic & directions", "क्लिनिक का पता और निर्देश", "क्लिनिक की लोकेशन और विज़िट गाइड"),
)


def menu_audio(text, lang):
    """Hindi speakers can discover the language key before the English menu."""
    body = speech.public_answer(text, lang)
    if lang != "en":
        return body
    try:
        intro = speech.public_answer("हिन्दी के लिए आठ दबाएँ।", "hi")
        output = io.BytesIO()
        with (
            wave.open(io.BytesIO(intro), "rb") as first,
            wave.open(io.BytesIO(body), "rb") as rest,
            wave.open(output, "wb") as combined,
        ):
            combined.setparams(rest.getparams())
            if first.getparams()[:3] != rest.getparams()[:3]:
                return body
            combined.writeframes(first.readframes(first.getnframes()))
            combined.writeframes(rest.readframes(rest.getnframes()))
        return output.getvalue()
    except (speech.SpeechError, wave.Error, EOFError):
        # An English-only local installation can still read the main prompt.
        return body


class Dial(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channel: Literal["simulator", "line"] = "simulator"
    lang: Literal["en", "hi", "mix"] = "en"


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call: UUID
    sequence: int = Field(ge=0)


class Press(Step):
    digit: str = Field(pattern=r"^[0-9*#]$")


class Entry(Step):
    digits: str = Field(pattern=r"^(?:[0-9]{4}|[0-9]{6})$")


class Interrupted(Exception):
    def __init__(self, response):
        self.response = response


@dataclass
class Call:
    owner: UUID | None
    session: str
    lang: str
    id: UUID = field(default_factory=uuid4)
    until: float = field(default_factory=lambda: monotonic() + 600)
    sequence: int = 0
    stage: str = "menu"
    op: str = ""
    service: str = ""
    old: dict | None = None
    draft: dict | None = None
    page: int = 0
    rows: list = field(default_factory=list)
    detail: str = ""
    title: str = ""
    options: dict = field(default_factory=dict)
    lock: Lock = field(default_factory=Lock)

    def t(self, en, hi, mix=None):
        if self.lang == "mix":
            return mix or hi
        return hi if self.lang == "hi" else en

    def day(self, day):
        d = date.fromisoformat(day[:10])
        return self.t(f"{d:%a}, {d.day} {d:%b}", f"{d.day} {MONTHS[d.month - 1]}")

    def visit(self, row, short=False):
        dt = datetime.fromisoformat(row["starts"])
        when = self.t(
            dt.strftime("%I:%M %p").lstrip("0"),
            ("सुबह " if dt.hour < 12 else "दोपहर ") + dt.strftime("%I:%M").lstrip("0"),
        )
        doc = self.t(*catalog.PROVIDERS.get(row["clinician"], ("Imaging", "इमेजिंग")))
        if short:
            return f"{when} · {doc}"
        name = self.t(*catalog.SERVICES[row["service"]][0])
        return f"{name} · {self.day(row['starts'])} · {when}"

    def show(self, stage, title, detail="", options=None):
        self.stage, self.title, self.detail = stage, title, detail
        self.options = options or {}

    def home(self):
        self.draft, self.old, self.rows, self.page = None, None, [], 0
        self.op = self.service = ""
        self.show(
            "menu",
            self.t("How can we help?", "आपको क्या करना है?", "हम आपकी कैसे हेल्प करें?"),
            "",
            {str(i): self.t(*label) for i, label in enumerate(MENU, 1)},
        )

    def items(self, stage, title, rows, detail="", page=0):
        self.rows, self.page = rows, page
        choices = {str(i + 1): v[0] for i, v in enumerate(rows[page : page + 5])}
        if page:
            choices["6"] = self.t("Previous options", "पिछले विकल्प")
        if page + 5 < len(rows):
            choices["7"] = self.t("More options", "और विकल्प", "और ऑप्शन")
        self.show(stage, title, detail, choices)

    def render(self):
        return {
            "call": str(self.id),
            "sequence": self.sequence,
            "lang": self.lang,
            "stage": self.stage,
            "title": self.title,
            "detail": self.detail,
            "options": self.options,
        }

    def spoken(self):
        # The client can request only the current, server-generated prompt.
        parts = [self.title, self.detail]
        for digit, label in self.options.items():
            key = self.t("hash", "हैश") if digit == "#" else digit
            parts.append(
                self.t(f"Press {key} for {label}", f"{label} के लिए {key} दबाएँ")
            )
        if self.stage == "menu":
            parts.append(
                self.t(
                    "Zero for staff. Nine to repeat. Eight for Hindi.",
                    "स्टाफ़ के लिए शून्य। दोहराने के लिए नौ। हिंग्लिश के लिए आठ।",
                    "स्टाफ़ के लिए ज़ीरो। रिपीट के लिए नाइन। इंग्लिश के लिए एट।",
                )
            )
        else:
            parts.append(
                self.t(
                    "Star to go back. Nine to repeat.",
                    "पीछे जाने के लिए स्टार। दोहराने के लिए नौ।",
                    "बैक जाने के लिए स्टार। रिपीट के लिए नाइन।",
                )
            )
        return ". ".join(x.replace("·", ",").replace("&", "and") for x in parts if x)

    def days(self):
        start = cal.now().date()
        days = [
            (start + timedelta(days=n)).isoformat() for n in range(1, cal.WINDOW + 1)
        ]
        self.items(
            "dates",
            self.t("Choose a date", "तारीख चुनें", "डेट चुनें"),
            [(self.day(d), d) for d in days],
            self.t(*catalog.SERVICES[self.service][0]),
        )

    def services(self):
        self.items(
            "services",
            self.t("Choose a service", "सेवा चुनें", "सर्विस चुनें"),
            [(self.t(*catalog.SERVICES[k][0]), k) for k in SERVICES],
        )

    def visits(self, db):
        with db.connect() as c:
            rows = cal.future(c, db, self.owner)
        if not rows:
            self.show(
                "info",
                self.t("No upcoming visits", "कोई आगामी मुलाकात नहीं"),
                self.t(
                    "There are no confirmed appointments.", "अभी कोई मुलाकात तय नहीं है।"
                ),
            )
            return
        self.items(
            "visits",
            self.t(*MENU[int(self.op) - 1]),
            [(self.visit(v), v) for v in rows],
        )

    def guide(self, db, visit=None):
        try:
            with db.connect() as c:
                if visit and visit not in cal.future(c, db, self.owner):
                    self.changed()
                    return
                location = catalog.directory(c, self.service, None)[0]
                guide = catalog.lookup(c, "guide", self.service)
        except (catalog.SourceProblem, IndexError):
            self.show(
                "issue",
                self.t("Guide unavailable", "निर्देश उपलब्ध नहीं"),
                self.t("Use 0 to request staff help.", "स्टाफ़ की मदद के लिए 0 दबाएँ।"),
            )
            return
        self.show(
            "guide",
            self.visit(visit) if visit else self.t(*location["name"]),
            self.guide_detail(location, guide),
        )

    def guide_detail(self, location, guide):
        i = int(self.lang != "en")
        info = [
            location["clinic"][i],
            location["area"][i],
            self.t(
                f"Desk {guide['desk']}, room {location['room']}",
                f"काउंटर {guide['desk']}, कमरा {location['room']}",
            ),
            guide["bring"][2 if self.lang == "mix" else i],
        ]
        return ". ".join(info)

    def changed(self):
        self.show(
            "issue",
            self.t("Check the calendar", "मुलाकात फिर से जाँचें"),
            self.t(
                "The request changed. Check your visits before trying again.",
                "अनुरोध बदल गया है। फिर कोशिश करने से पहले अपनी मुलाकातें जाँचें।",
            ),
        )

    def offer(self):
        a = self.draft["answer"]
        current = a.get("slot") or a["old"]
        who = self.t(*catalog.PROVIDERS.get(current["clinician"], ("Imaging", "इमेजिंग")))
        clinic = catalog.DENTAL if current["service"] == "dental" else catalog.EYE
        detail = self.visit(current) + " · " + who + " · " + self.t(*clinic)
        if self.op == "3":
            detail = (
                self.t("From ", "पहले ")
                + self.visit(a["old"])
                + self.t(". To ", "। अब ")
                + detail
            )
        labels = {
            "1": ("Confirm booking", "बुकिंग पक्की करें", "बुकिंग कन्फर्म करें"),
            "3": ("Confirm new time", "नया समय पक्का करें", "नया टाइम कन्फर्म करें"),
            "4": ("Confirm cancellation", "रद्द करने की पुष्टि करें", "कैंसलेशन कन्फर्म करें"),
        }
        self.show(
            "confirm",
            self.t(*MENU[int(self.op) - 1]),
            detail,
            {
                "#": self.t(*labels[self.op]),
                "1": self.t("Keep calendar unchanged", "कोई बदलाव नहीं"),
            },
        )

    def availability(self, send, day):
        if self.op == "1":
            send("begin", "book")
            send("send", "option " + str(SERVICES.index(self.service) + 1))
        else:
            send("begin", "reschedule", self.old["id"])
            if self.draft.get("answer", {}).get("old") != self.old:
                self.changed()
                return
        if self.draft.get("queue"):
            self.changed()
            return
        send("send", day)
        a = self.draft.get("answer", {})
        if a.get("stage") == "empty":
            self.show(
                "empty",
                self.t("No openings", "खाली समय नहीं है"),
                self.t("Go back for a different date.", "दूसरी तारीख के लिए पीछे जाएँ।"),
            )
        elif a.get("stage") in ("times", "offer") and a.get("options"):
            self.items(
                "slots",
                self.t("Choose a time", "समय चुनें", "टाइम चुनें"),
                [(self.visit(v, True), v) for v in a["options"][:10]],
                self.day(day),
            )
        else:
            self.changed()

    def key(self, digit, db, send):
        if digit == "9":
            return
        if digit == "0":
            self.show(
                "help",
                self.t(
                    "Request staff help?", "स्टाफ़ की मदद चाहिए?", "स्टाफ़ से हेल्प चाहिए?"
                ),
                self.t(
                    "This sends a request to the clinic demo desk.",
                    "डेमो क्लिनिक के स्टाफ़ को अनुरोध भेजा जाएगा।",
                ),
                {"#": self.t("Send request", "अनुरोध भेजें")},
            )
            return
        if digit == "*":
            if self.stage in ("slots", "empty"):
                self.days()
            elif self.stage == "dates":
                self.services() if self.op == "1" else self.visits(db)
            elif self.stage == "guide":
                self.services() if self.op == "5" else self.visits(db)
            elif self.stage == "confirm":
                self.visits(db) if self.op == "4" else self.days()
            else:
                self.home()
            return
        if self.stage == "menu" and digit == "8":
            self.lang = self.t("hi", "mix", "en")
            self.home()
            return
        if digit not in self.options:
            return
        if self.stage == "menu":
            self.op = digit
            self.services() if digit in ("1", "5") else self.visits(db)
            return
        if self.stage == "help":
            send("staff", "")
            if self.draft.get("queue") in ("waiting", "acknowledged", "claimed"):
                self.show(
                    "staff",
                    self.t("Request sent", "अनुरोध भेजा गया"),
                    self.t(
                        "Your request is with the clinic staff.",
                        "अनुरोध क्लिनिक के स्टाफ़ के पास है।",
                    ),
                )
            else:
                self.changed()
            return
        if self.stage == "confirm":
            if digit != "#":
                self.home()
                return
            send("send", "confirm")
            a = self.draft.get("answer", {})
            if a.get("stage") == "saved":
                titles = {
                    "confirmed": (
                        "Appointment booked",
                        "बुकिंग पक्की हुई",
                        "अपॉइंटमेंट बुक हो गया",
                    ),
                    "rescheduled": ("Appointment moved", "समय बदल गया", "टाइम बदल गया"),
                    "cancelled": (
                        "Appointment cancelled",
                        "मुलाकात रद्द हुई",
                        "अपॉइंटमेंट कैंसल हो गया",
                    ),
                }
                self.show(
                    "saved",
                    self.t(*titles[a["action"]]),
                    self.visit(a.get("slot") or a["old"]),
                )
            elif a.get("stage") == "offer":
                self.show(
                    "issue",
                    self.t("Offer changed", "विकल्प बदल गया"),
                    self.t(
                        "Choose a fresh time. Nothing was confirmed.",
                        "फिर से समय चुनें। कोई बदलाव पक्का नहीं हुआ है।",
                    ),
                )
            else:
                self.changed()
            return
        if digit in ("6", "7"):
            self.items(
                self.stage,
                self.title,
                self.rows,
                self.detail,
                self.page + (5 if digit == "7" else -5),
            )
            return
        index = self.page + int(digit) - 1
        selected = self.rows[index][1]
        if self.stage == "services":
            self.service = selected
            self.guide(db) if self.op == "5" else self.days()
        elif self.stage == "visits":
            self.old = selected
            self.service = selected["service"]
            if self.op == "2":
                self.guide(db, selected)
            elif self.op == "3":
                self.days()
            else:
                send("begin", "cancel", selected["id"])
                a = self.draft.get("answer", {})
                self.offer() if a.get("stage") == "offer" and a.get(
                    "old"
                ) == selected else self.changed()
        elif self.stage == "dates":
            self.availability(send, selected)
        elif self.stage == "slots":
            send("send", f"option {index + 1}")
            a = self.draft.get("answer", {})
            if (
                a.get("stage") == "offer"
                and a.get("slot") == selected
                and not a.get("notice")
            ):
                self.offer()
            else:
                self.changed()


def install(app, db, patient, key, fail, run_turn, Turn):
    # Single-process simulator only. No telephone numbers or PINs are stored.
    calls = {}
    guard = Lock()

    def identity(r, category, rate):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                raise Interrupted(fail(401, "signed_out"))
            if db.throttled(c, p["lookup"], category, rate, "1 minute"):
                raise Interrupted(fail(429, "slow"))
            return p["id"], key(r, "patient")

    def find(r, body, audio=False):
        uid, session = identity(
            r, "phone_audio" if audio else "phone_keys", 60 if audio else 150
        )
        with guard:
            call = calls.get(body.call)
        if (
            not call
            or call.owner != uid
            or call.session != session
            or call.until < monotonic()
        ):
            raise Interrupted(fail(410, "expired"))
        return call

    @app.post("/api/phone/dial")
    def dial(body: Dial, r: Request):
        try:
            uid, session = identity(r, "phone_dials", 20)
        except Interrupted as exc:
            return exc.response
        if body.channel == "line":
            from .line import Incoming

            call = Incoming(uid, session, body.lang)
            call.start(rehearsal=True)
        else:
            call = Call(uid, session, body.lang)
            call.home()
        with guard:
            for k in list(calls):
                if calls[k].until < monotonic():
                    del calls[k]
            if len(calls) >= 256:
                return fail(503, "busy")
            calls[call.id] = call
        return call.render()

    def abandon(call, resolve):
        # Clear only this call's pending offer. A concurrent web turn owns a
        # different task or version and is protected by the existing checks.
        ref = call.draft
        if not ref or ref.get("answer", {}).get("stage") not in (
            "offer",
            "times",
            "empty",
        ):
            return
        run_turn(
            Turn(
                action="new",
                task_id=ref["task_id"],
                version=ref["version"],
                request_id=uuid4(),
            ),
            resolve,
        )
        call.draft = None

    def advance(call, digit, resolve):
        def send(action, text, visit_id=None):
            # Route through the same version, permission and post-write
            # receipt checks as the voice assistant. Never accept client
            # supplied task IDs, confirmations, visit IDs or prompt text.
            ref = call.draft if action == "send" else None
            result = run_turn(
                Turn(
                    action=action,
                    text=text,
                    mode=call.lang,
                    visit_id=visit_id,
                    task_id=ref["task_id"] if ref else None,
                    version=ref["version"] if ref else None,
                    request_id=uuid4(),
                ),
                resolve,
            )
            if isinstance(result, Response):
                raise Interrupted(result)
            call.draft = result

        if digit in ("*", "0") or (call.stage == "confirm" and digit == "1"):
            abandon(call, resolve)
        call.sequence += 1
        call.key(digit, db, send)

    # The optional carrier process uses these same operations. Its credential
    # resolver is never accepted from an HTTP request.
    app.state.advance_call = advance
    app.state.end_call = abandon

    @app.post("/api/phone/entry")
    def enter(body: Entry, r: Request):
        from .line import Incoming

        try:
            call = find(r, body)
            with call.lock:
                if (
                    not isinstance(call, Incoming)
                    or call.sequence != body.sequence
                    or call.until < monotonic()
                    or call.width != len(body.digits)
                ):
                    return fail(409, "changed")
                advance(call, body.digits, lambda c: patient(c, r))
                return call.render()
        except Interrupted as exc:
            return exc.response

    @app.post("/api/phone/key")
    def press(body: Press, r: Request):
        try:
            call = find(r, body)
            with call.lock:
                if call.sequence != body.sequence or call.until < monotonic():
                    return fail(409, "changed")

                advance(call, body.digit, lambda c: patient(c, r))
                return call.render()
        except Interrupted as exc:
            return exc.response

    @app.post("/api/phone/end")
    def end(body: Step, r: Request):
        try:
            call = find(r, body)
        except Interrupted as exc:
            return exc.response
        with call.lock:
            call.until = 0
            with guard:
                calls.pop(call.id, None)
            abandon(call, lambda c: patient(c, r))
        return {"ended": True}

    @app.post("/api/phone/speak")
    def play(body: Step, r: Request):
        try:
            call = find(r, body, True)
        except Interrupted as exc:
            return exc.response
        with call.lock:
            if call.sequence != body.sequence or call.until < monotonic():
                return fail(409, "changed")
            text = call.spoken()
            lang = "hi" if call.stage == "language" else call.lang
            public = call.stage == "menu"
        try:
            synth = menu_audio if public else speech.speak_answer
            data = synth(text, lang)
        except speech.SpeechError as exc:
            return fail(exc.status, exc.reason)
        with call.lock:
            if call.sequence != body.sequence or call.until < monotonic():
                return fail(409, "changed")
        with db.connect() as c:
            p = patient(c, r)
            if not p or p["id"] != call.owner:
                return fail(401, "signed_out")
        return Response(data, media_type="audio/wav")
