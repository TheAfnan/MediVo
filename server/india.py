"""Standalone, synthetic-only Exotel trial. No API keys or outgoing call API."""

import hmac
import os
import re
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

import psycopg
from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool

from .db import ROOT, Store
from .gateway import bye, read_form, xml
from .india_audio import ExotelBoard, sample, wav
from .line import provision


def national(value):
    """Match Indian mobile and landline numbers in domestic and +91 formats."""
    digits = re.sub(r"[- ()]", "", value)
    match = re.fullmatch(r"(?:(?:\+?91)|0)?([1-9][0-9]{9})", digits)
    return match[1] if match else ""


@dataclass(frozen=True)
class Trial:
    origin: str
    key: str = field(repr=False)

    def __post_init__(self):
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", self.origin):
            raise ValueError("Supply a public HTTPS origin without a path.")
        if len(self.key) < 32 or not self.key.isascii():
            raise ValueError("Use a generated MEDIVO_SETUP_KEY.")

    @classmethod
    def load(cls):
        return cls(
            os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/"),
            os.getenv("MEDIVO_SETUP_KEY", "").strip(),
        )

    def tag(self, value):
        return hmac.digest(self.key.encode(), value.encode(), "sha256").hex()

    def demo_pin(self):
        return f"{int(self.tag('demo|1042')[:8], 16) % 1000000:06d}"

    def request(self, route, data):
        # The private initial App URL is bound to the trial SID and both
        # numbers. It is a bearer capability, not a carrier signature.
        sid = data.get("AccountSid", "")
        call = data.get("CallSid", "")
        destination = national(data.get("CallTo", ""))
        caller = national(data.get("CallFrom", ""))
        if not (
            destination
            and caller
            and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", sid)
            and re.fullmatch(r"[a-zA-Z0-9_-]{8,100}", call)
            and data.get("Direction") == "inbound"
        ):
            return
        scope = self.tag(f"exotel|{sid}|{destination}|{caller}")
        if route.startswith("incoming/"):
            if not hmac.compare_digest(route[9:], scope) or data.get("DigitsPressed"):
                return
            route = "incoming"
        elif not re.fullmatch(r"step/[a-zA-Z0-9_-]{32}", route):
            return
        # Subsequent actions carry single-step random tokens. A different
        # caller, account or destination cannot continue the same session.
        return route, {
            "CallSid": scope + "|" + call,
            "From": caller,
            "Digits": data.get("DigitsPressed", ""),
        }


def exoml(payload):
    """Translate the shared keypad prompts into Exotel response XML."""
    root = ET.fromstring(payload)
    for say in root.iter("Say"):
        say.set("voice", "woman")
        say.set("language", "hi" if say.get("language") == "hi-IN" else "en")
    for gather in root.iter("Gather"):
        for attr in ("input", "actionOnEmptyResult"):
            gather.attrib.pop(attr, None)
    return xml(root)


def make_trial(db, cfg):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    board = ExotelBoard(db, cfg)
    provision(db, "MV-1042", demo_pin=cfg.demo_pin())
    headers = {
        "Cache-Control": "no-store",
        "Content-Security-Policy": (
            "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
            "connect-src 'none'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"
        ),
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    }

    @app.get("/healthz")
    def health():
        with db.connect() as c:
            c.execute("SELECT 1 FROM line_access LIMIT 1")
        return {"ok": True}

    setup_page = (
        (ROOT / "server/india.html")
        .read_text(encoding="utf-8")
        .replace("{key_check}", cfg.tag("check|" + cfg.origin))
    )

    @app.get("/")
    def setup():
        return Response(
            setup_page,
            media_type="text/html",
            headers=headers,
        )

    @app.get("/india.js")
    def script():
        return Response(
            (ROOT / "server/india.js").read_bytes(),
            media_type="text/javascript",
            headers=headers,
        )

    def recording(r, data):
        if data is None:
            return Response(status_code=404, headers=headers)
        size = len(data)
        meta = {
            **headers,
            "Accept-Ranges": "bytes",
            "Content-Security-Policy": "default-src 'none'; media-src 'self'; frame-ancestors 'none'",
        }
        status = 200
        if r.method == "GET" and (requested := r.headers.get("range")):
            match = re.fullmatch(r"bytes=([0-9]{0,12})-([0-9]{0,12})", requested)
            start, end = 0, -1
            if match and match[1]:
                start = int(match[1])
                end = min(size - 1, int(match[2])) if match[2] else size - 1
            elif match and match[2]:
                start, end = max(size - int(match[2]), 0), size - 1
            if start > end:
                return Response(
                    status_code=416,
                    headers={**meta, "Content-Range": f"bytes */{size}"},
                )
            status = 206
            meta["Content-Range"] = f"bytes {start}-{end}/{size}"
            data = data[start : end + 1]
        meta["Content-Length"] = str(len(data))
        return Response(
            b"" if r.method == "HEAD" else data,
            status_code=status,
            media_type="audio/wav",
            headers=meta,
        )

    @app.api_route("/media/{token}.wav", methods=["GET", "HEAD"])
    def media(token: str, r: Request):
        if r.url.query or not re.fullmatch(r"[a-zA-Z0-9_-]{32}", token):
            return recording(r, None)
        return recording(r, board.audio(token))

    @app.api_route("/samples/{lang}.wav", methods=["GET", "HEAD"])
    def samples(lang: str, r: Request):
        # A fixed public menu preview only. No session or patient lookup.
        parts = sample(lang)
        return recording(r, wav(parts) if parts else None)

    @app.post("/voice/{route:path}")
    async def voice(route: str, r: Request):
        if not re.fullmatch(r"incoming/[0-9a-f]{64}|step/[a-zA-Z0-9_-]{32}", route):
            return Response(status_code=404)
        fields = await read_form(r)
        turn = cfg.request(route, fields) if fields else None
        if not turn:
            return Response(status_code=403)
        try:
            payload = await run_in_threadpool(board.dispatch, *turn)
        except psycopg.Error:
            payload = bye()
        return Response(exoml(payload), media_type="text/xml", headers=headers)

    return app


if __name__ == "__main__":
    import uvicorn

    config = Trial.load()
    uvicorn.run(
        make_trial(Store(ROOT / ".runtime" / "india-trial"), config),
        host=os.getenv("MEDIVO_LINE_HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "3109")),
        proxy_headers=False,
        access_log=False,
    )
