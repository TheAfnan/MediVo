"""Inbound-only Twilio Voice gateway. Single worker, one session per CallSid."""

import os
import re
import secrets
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

import psycopg
from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool
from twilio.request_validator import RequestValidator

from .api import make_app
from .line import GREETING, Incoming
from .phone import Interrupted


@dataclass(frozen=True)
class Settings:
    origin: str
    account: str
    token: str = field(repr=False)
    number: str = field(repr=False)

    def __post_init__(self):
        if not (
            re.fullmatch(r"https://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", self.origin)
            and not self.origin.endswith((".chatgpt.site", ".app.github.dev"))
            and re.fullmatch("AC[0-9a-fA-F]{32}", self.account)
            and len(self.token) >= 24
            and re.fullmatch(r"\+[1-9][0-9]{7,14}", self.number)
        ):
            raise ValueError(
                "Set the public HTTPS origin, Twilio account, auth token and voice number."
            )

    @classmethod
    def load(cls):
        return cls(
            *(
                os.environ.get(name, "").strip()
                for name in (
                    "MEDIVO_VOICE_ORIGIN",
                    "TWILIO_ACCOUNT_SID",
                    "TWILIO_AUTH_TOKEN",
                    "MEDIVO_VOICE_NUMBER",
                )
            )
        )


def say(parent, lang, text):
    voice, locale = (
        ("Polly.Raveena", "en-IN") if lang == "en" else ("Polly.Aditi", "hi-IN")
    )
    ET.SubElement(parent, "Say", voice=voice, language=locale).text = text


def xml(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def bye(call=None, failure=False):
    root = ET.Element("Response")
    if call and failure:
        say(
            root,
            call.lang,
            call.t(
                "The call was interrupted. Check your appointments before trying again.",
                "कॉल रुक गई। दोबारा कोशिश करने से पहले अपनी मुलाकातें जाँचें।",
                "कॉल रुक गई। फिर से ट्राई करने से पहले अपॉइंटमेंट चेक करें।",
            ),
        )
    elif call and call.stage == "closed":
        say(root, call.lang, call.detail)
    ET.SubElement(root, "Hangup")
    return xml(root)


def prompt(call, action, warning=""):
    root = ET.Element("Response")
    if warning:
        say(root, call.lang, warning)
    # Play the complete offer before collecting consent. Set finishOnKey to
    # empty so that # arrives as the digit itself, even though it is normally
    # the terminating key for a Twilio Gather.
    confirm = call.stage in ("confirm", "help")
    if confirm:
        say(root, call.lang, (call.title + ". " + call.detail).replace("·", ","))
    gather = ET.SubElement(
        root,
        "Gather",
        input="dtmf",
        numDigits=str(call.width),
        finishOnKey="",
        method="POST",
        timeout="10" if call.width > 1 else "7",
        actionOnEmptyResult="true",
        action=action,
    )
    if call.stage == "language":
        for lang, text in GREETING:
            say(gather, lang, text)
    elif confirm:
        label = call.options["#"]
        say(
            gather,
            call.lang,
            call.t(
                f"Press hash to {label}. Star to go back. Nine to repeat.",
                f"{label}। इसके लिए हैश दबाएँ। पीछे जाने के लिए स्टार। फिर सुनने के लिए नौ।",
                f"{label}। हैश दबाएँ। बैक के लिए स्टार। रिपीट के लिए नाइन।",
            ),
        )
    else:
        say(gather, call.lang, call.spoken())
    ET.SubElement(root, "Hangup")
    return xml(root)


@dataclass
class Session:
    call: Incoming
    token: str = ""
    previous: str = ""
    last_request: str = ""
    result: bytes = field(default=b"", repr=False)
    ended: bool = False
    # Only the Exotel adapter attaches expiring audio to the current turn.
    media: dict = field(default_factory=dict, repr=False)


class Switchboard:
    def __init__(self, db, cfg):
        self.db, self.cfg = db, cfg
        # Register the same domain operations as the patient portal without
        # exposing any browser, patient, inbox or staff routes on this server.
        operations = make_app(db).state
        self.advance = operations.advance_call
        self.abandon = operations.end_call
        self.sessions = {}
        self.guard = Lock()

    def render(self, session, action, warning):
        return prompt(session.call, action, warning)

    def finish(self, session, failed=False):
        call = session.call
        session.ended = True
        session.result = b""
        try:
            if call.verified:
                self.abandon(call, call.credential)
        except (Interrupted, psycopg.Error):
            pass
        answer = bye(call, failed)
        call.close()
        call.draft = call.old = call.owner = call.revision = None
        call.rows = []
        return answer

    def dispatch(self, route, form):
        db = self.db
        key = db.tag("line_session", form["CallSid"])
        caller = db.tag("line_caller", form.get("From") or "unknown")
        with self.guard:
            now = monotonic()
            for k in list(self.sessions):
                if self.sessions[k].call.until <= now:
                    del self.sessions[k]
            session = self.sessions.get(key)
            if not session and route == "incoming" and len(self.sessions) < 512:
                with db.connect() as c:
                    if db.throttled(c, caller, "line_dial", 15, "10 minutes"):
                        return bye()
                session = Session(Incoming(None, caller, "en"))
                session.call.start()
                self.sessions[key] = session
        if not session or session.call.session != caller:
            return bye()
        call = session.call
        with call.lock:
            if session.ended or call.until <= monotonic():
                return bye()
            try:
                if route == "status":
                    if form.get("CallStatus") in (
                        "completed",
                        "failed",
                        "canceled",
                        "busy",
                        "no-answer",
                    ):
                        self.finish(session)
                    return b""
                if call.verified:
                    with db.connect() as c:
                        if not call.credential(c):
                            return self.finish(session, True)
                digits = form.get("Digits", "")
                digest = db.tag("line_step", route + "|" + digits)
                if route == session.previous and session.last_request == digest:
                    return session.result
                if session.token:
                    if route != "step/" + session.token:
                        return bye()
                elif route != "incoming":
                    return bye()
                warning = ""
                if route != "incoming":
                    with db.connect() as c:
                        if db.throttled(c, caller, "line_keys", 100, "1 minute"):
                            return self.finish(session, True)
                    if call.width > 1:
                        valid = digits == "*" or (
                            len(digits) == call.width
                            and digits.isascii()
                            and digits.isdigit()
                        )
                    else:
                        valid = (
                            digits in call.options
                            or digits in ("*", "9")
                            or (
                                call.verified
                                and (
                                    digits == "0"
                                    or (call.stage == "menu" and digits == "8")
                                )
                            )
                        )
                    if not valid:
                        call.misses += 1
                        if call.misses >= 3:
                            return self.finish(session, True)
                        warning = call.t(
                            "Please try again.", "फिर से कोशिश करें।", "फिर से ट्राई करें।"
                        )
                    else:
                        call.misses = 0
                        self.advance(call, digits, call.credential)
                        if call.stage == "closed":
                            return self.finish(session)
                session.token = secrets.token_urlsafe(24)
                session.previous = route
                session.last_request = digest
                session.result = self.render(
                    session, self.cfg.origin + "/voice/step/" + session.token, warning
                )
                return session.result
            except (Interrupted, psycopg.Error):
                return self.finish(session, True)


async def read_form(r: Request):
    # Validate the configured public URL instead of trusting proxy host headers.
    if (
        r.url.query
        or r.scope["raw_path"] != r.url.path.encode()
        or r.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/x-www-form-urlencoded"
    ):
        return
    raw = bytearray()
    async for chunk in r.stream():
        if len(raw) + len(chunk) > 16384:
            return
        raw.extend(chunk)
    try:
        pairs = parse_qsl(
            raw.decode("utf8"),
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=128,
            errors="strict",
        )
    except ValueError:
        return
    form = dict(pairs)
    if len(form) != len(pairs):
        return
    return form


async def signed_form(r: Request, cfg):
    if len(r.headers.getlist("x-twilio-signature")) != 1:
        return
    form = await read_form(r)
    if not form:
        return
    if not RequestValidator(cfg.token).validate(
        cfg.origin + r.url.path, form, r.headers["x-twilio-signature"]
    ):
        return
    if (
        form.get("AccountSid") != cfg.account
        or form.get("To") != cfg.number
        or form.get("Direction", "inbound") != "inbound"
        or not re.fullmatch("CA[0-9a-fA-F]{32}", form.get("CallSid", ""))
    ):
        return
    return form


def make_gateway(db, cfg):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    switch = Switchboard(db, cfg)

    @app.get("/healthz")
    def health():
        with db.connect() as c:
            c.execute("SELECT 1 FROM line_access LIMIT 1")
        return {"ok": True}

    @app.post("/voice/{route:path}")
    async def voice(route: str, r: Request):
        if not re.fullmatch(r"incoming|status|step/[A-Za-z0-9_-]{32}", route):
            return Response(status_code=404)
        form = await signed_form(r, cfg)
        if not form:
            return Response(status_code=403)
        try:
            data = await run_in_threadpool(switch.dispatch, route, form)
        except psycopg.Error:
            data = bye()
        if route == "status":
            return Response(status_code=204)
        return Response(
            data,
            media_type="application/xml",
            headers={"Cache-Control": "no-store"},
        )

    return app


if __name__ == "__main__":
    import uvicorn

    from .db import Store

    cfg = Settings.load()
    uvicorn.run(
        make_gateway(Store(), cfg),
        host=os.getenv("MEDIVO_LINE_HOST", "127.0.0.1"),
        port=3109,
        proxy_headers=False,
        access_log=False,
    )
