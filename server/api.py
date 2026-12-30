import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import follow, time_check
from .db import ROOT, Store


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Input):
    patient: str = Field(pattern=r"^MV-[0-9]{4}$")


class Verify(Input):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Unlock(Input):
    pin: str = Field(pattern=r"^[0-9]{8}$")


def fail(status, reason):
    return JSONResponse({"error": reason}, status_code=status)


def make_app(db: Store, port=3000, *, rehearsal=False, public_demo=False):
    app = FastAPI(docs_url=None, openapi_url=None, redoc_url=None)
    local = {f"http://{h}:{port}" for h in ["localhost", "127.0.0.1"]}
    origin = os.getenv("MEDIVO_ORIGIN", "").rstrip("/")
    if not origin and os.getenv("CODEX_PREVIEW_HOST"):
        origin = "https://" + os.environ["CODEX_PREVIEW_HOST"]
    if rehearsal and (origin or db.folder.name != ".rehearsal"):
        raise ValueError("Rehearsal requires its own local database")
    allowed = {origin} if public_demo else local | ({origin} if origin else set())
    # Only the patient page of the configured Cloud preview is embeddable.
    # Never enable framing on a normal installation or the operator pages.
    preview = os.getenv("CODEX_PREVIEW_HOST", "")
    in_preview = (
        preview.endswith("--preview.chatgpt.site") and origin == "https://" + preview
    )
    preview_parents = "'self' https://chatgpt.com https://chat.openai.com https://codex.openai.com app://- app://codex"

    def panel_request(r):
        return (
            in_preview
            and r.headers.get("x-medivo-panel") == "1"
            # Some preview gateways omit Fetch Metadata. Writes still require the
            # configured Origin, both request headers and normal CSRF checks.
            and r.headers.get("sec-fetch-site") in (None, "same-origin")
            and r.headers.get("origin", origin) == origin
            and not r.url.path.startswith(("/api/staff", "/api/inbox"))
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return fail(422, "invalid")

    @app.middleware("http")
    async def safeguards(r: Request, call_next):
        # No cross-origin API clients. Require a custom header and a matching Origin on writes.
        api = r.url.path.startswith("/api/")
        src = r.headers.get("origin")
        if api and (
            r.headers.get("x-medivo") != "1"
            or (src and src not in allowed)
            or r.headers.get("sec-fetch-site") == "cross-site"
            or (r.method == "POST" and src not in allowed)
        ):
            response = fail(403, "forbidden")
        elif api and (
            not r.headers.get("content-length", "0").isdigit()
            or int(r.headers.get("content-length", "0"))
            > (810000 if r.url.path == "/api/voice/transcribe" else 2048)
        ):
            response = fail(413, "invalid")
        else:
            try:
                response = (
                    await db.route(r, call_next) if public_demo else await call_next(r)
                )
            except psycopg.Error:
                response = fail(503, "unavailable")
        parents = (
            preview_parents
            if in_preview
            and r.url.path
            in ("/", "/index.html", "/meera", "/pickup", "/phone", "/line")
            and response.status_code == 200
            else "'none'"
        )
        patient_page = r.url.path in ("/", "/index.html", "/meera") and not api
        geo = "(self)" if patient_page else "()"
        tiles = " https://tile.openstreetmap.org" if patient_page else ""
        services = (
            " https://overpass-api.de https://routing.openstreetmap.de"
            if patient_page
            else ""
        )
        response.headers.update(
            {
                "Cache-Control": "no-store"
                if api or "." not in r.url.path or r.url.path == "/index.html"
                else "private, max-age=3600",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Permissions-Policy": f"camera=(), microphone=(self), geolocation={geo}",
                "Content-Security-Policy": f"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:{tiles}; connect-src 'self'{services}; font-src 'self' data:; frame-ancestors {parents}; base-uri 'none'; form-action 'self'",
            }
        )
        if public_demo:
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    def cookie(response, r, name, token, ttl):
        if (
            name == "patient"
            and ttl == 0
            and r.headers.get("x-medivo-demo-tab")
            and auto_meera()
        ):
            # Closing an isolated Meera tab must leave a second demo patient alone.
            return
        # A cross-site frame cannot use a SameSite=Strict login. Keep its
        # credentials in a browser partition dedicated to this top-level site.
        panel = panel_request(r) and name not in ("staff", "inbox")
        response.set_cookie(
            ("mv_panel_" if panel else "mv_") + name,
            token,
            httponly=True,
            secure=r.headers.get("origin") not in local,
            samesite="none" if panel else "strict",
            max_age=ttl,
            path="/api/" + name if name in ("inbox", "staff") else "/api",
        )

        if panel:
            # Python 3.12 SimpleCookie cannot emit the Partitioned attribute.
            header, value = response.raw_headers[-1]
            assert header == b"set-cookie"
            response.raw_headers[-1] = (header, value + b"; Partitioned")

    def key(r, kind):
        if (
            kind == "patient"
            and (tab := r.headers.get("x-medivo-demo-tab"))
            and auto_meera()
        ):
            return db.tag("meera_tab", tab)
        prefix = (
            "mv_panel_"
            if panel_request(r) and kind not in ("staff", "inbox")
            else "mv_"
        )
        return db.tag(kind, r.cookies.get(prefix + kind, ""))

    def client(r):
        return db.tag("ip", r.client.host if r.client else "local")

    def grant(c, r, kind, owner, ttl, *, meera_tab=False):
        token = secrets.token_urlsafe(32)
        if not meera_tab:
            c.execute("DELETE FROM sessions WHERE digest=%s", (key(r, kind),))
        c.execute(
            "INSERT INTO sessions(digest,owner,kind,expires) VALUES (%s,%s,%s,%s)",
            (
                db.tag("meera_tab" if meera_tab else kind, token),
                owner,
                kind,
                datetime.now(UTC) + timedelta(seconds=ttl),
            ),
        )
        if meera_tab:
            # Only a new, synthetic Meera session can use tab-local delivery.
            # No existing session cookie or operator access is exposed.
            return JSONResponse({"tab": token})
        response = JSONResponse({"ok": True})
        cookie(response, r, kind, token, ttl)
        return response

    def patient(c, r):
        return c.execute(
            """SELECT p.id,p.profile,p.lookup,s.expires,s.issued FROM sessions s JOIN people p ON s.owner=p.id
              WHERE s.digest=%s AND s.kind='patient' AND s.expires>now() AND p.role='patient'""",
            (key(r, "patient"),),
        ).fetchone()

    @app.get("/healthz")
    def health():
        with db.connect() as c:
            c.execute("SELECT 1 FROM migration").fetchone()
        return {"ok": True}

    # Private, locally enabled demo only. A normal install never registers this
    # endpoint. No staff identity, OTP, return ticket or session ID comes from a URL.
    demo_switch = db.folder / "private-patient-demo"
    meera_switch = db.folder / "private-meera-demo"

    # The optional Codespaces demo uses its own synthetic database and origin.
    # A normal install never enables direct access, even on the same host.
    codespace = os.getenv("CODESPACE_NAME", "")
    phone_demo = bool(
        db.folder == ROOT / ".codespace-demo"
        and codespace
        and os.getenv("CODESPACES") == "true"
        and port == 3000
        and origin == f"https://{codespace}-3000.app.github.dev"
    )

    def auto_meera():
        if phone_demo or public_demo:
            return True
        # Separate, reversible opt-in for this exact private preview. It does
        # not extend the two-hour window for the other demo profile.
        try:
            return in_preview and meera_switch.read_text().strip() == preview
        except (OSError, UnicodeError):
            return False

    def demo_open():
        if public_demo:
            return True
        if not in_preview:
            return False
        try:
            age = datetime.now(UTC).timestamp() - demo_switch.stat().st_mtime
            return 0 <= age < 7200 and demo_switch.read_text().strip() == preview
        except OSError:
            return False

    @app.get("/api/demo")
    def demo_status(r: Request):
        status = {"direct": demo_open() or rehearsal}
        if public_demo:
            status["publicDemo"] = True
            if r.cookies.get("mv_patient"):
                with db.connect() as c:
                    status["signedIn"] = patient(c, r) is not None
        if rehearsal:
            status["rehearsal"] = True
        if auto_meera():
            status["autoMeera"] = True
        return status

    if (
        public_demo
        or rehearsal
        or phone_demo
        or (in_preview and (demo_switch.is_file() or meera_switch.is_file()))
    ):

        @app.get("/meera")
        def meera_entry():
            if not auto_meera():
                return fail(404, "unavailable")
            return FileResponse(ROOT / "dist/index.html")

        @app.post("/api/demo/start")
        def start_demo(body: Login, r: Request):
            automatic = body.patient == "MV-1042" and auto_meera()
            tab = r.headers.get("x-medivo-demo-tab") == "new"
            if tab and not automatic:
                return fail(403, "forbidden")
            if not automatic and not rehearsal and not demo_open():
                return fail(410, "expired")
            src = r.headers.get("origin")
            local_preview = (
                (automatic or rehearsal)
                and src in local
                and src == "http://" + r.headers.get("host", "")
            )
            if public_demo and local_preview:
                return fail(403, "forbidden")
            if (src != origin and not local_preview) or body.patient not in (
                "MV-1042",
                "MV-2086",
                *(("MV-3010",) if public_demo else ()),
            ):
                return fail(403, "forbidden")
            with db.connect() as c:
                current = patient(c, r)
                if current:
                    return (
                        {"ok": True}
                        if current["lookup"] == db.tag("id", body.patient)
                        else fail(409, "signed_in")
                    )
                db.expire(c)
                if db.throttled(
                    c,
                    client(r),
                    "meera_entry" if automatic else "private_demo",
                    60 if automatic else 12,
                    "10 minutes",
                ):
                    return fail(429, "slow")
                account = c.execute(
                    "SELECT id FROM people WHERE role='patient' AND lookup=%s",
                    (db.tag("id", body.patient),),
                ).fetchone()
                if not account:
                    return fail(404, "unknown")
                uid = account["id"]
                # Keep a matching call in the Meera preview or isolated demo.
                # Recovery still checks the owner, new session and expiry.
                keep_return = (automatic or public_demo) and c.execute(
                    """SELECT 1 FROM call_returns WHERE digest=%s AND owner=%s
                       AND redeemed_by IS NULL AND interrupted>now()-interval '30 minutes'""",
                    (key(r, "return"), uid),
                ).fetchone()
                if not keep_return:
                    c.execute(
                        "DELETE FROM call_returns WHERE digest=%s", (key(r, "return"),)
                    )
                c.execute(
                    "DELETE FROM challenges WHERE ticket=%s AND owner=%s",
                    (key(r, "challenge"), uid),
                )
                db.audit(c, db.tag("actor", str(uid)), "demo_started")
                response = grant(c, r, "patient", uid, 1800, meera_tab=tab)
                cookie(response, r, "challenge", "", 0)
                if not keep_return:
                    cookie(response, r, "return", "", 0)
                return response

    @app.post("/api/code")
    def send(body: Login, r: Request):
        if body.patient == "MV-1042" and auto_meera():
            return fail(409, "direct_only")
        ident = db.tag("id", body.patient)
        with db.connect() as c:
            db.expire(c)
            if db.throttled(
                c, client(r), "code_request", 24, "10 minutes"
            ) or db.throttled(c, ident, "code_request", 6, "10 minutes"):
                return fail(429, "slow")
            p = c.execute(
                "SELECT id FROM people WHERE lookup=%s AND role='patient'", (ident,)
            ).fetchone()
            if not p:
                return fail(404, "unknown")
            ticket = secrets.token_urlsafe(32)
            digest = db.tag("challenge", ticket)
            code = f"{secrets.randbelow(1000000):06d}"
            c.execute("DELETE FROM challenges WHERE owner=%s", (p["id"],))
            c.execute(
                """INSERT INTO challenges(ticket,owner,code_hash,inbox,expires)
                VALUES (%s,%s,%s,%s,now()+interval '5 minutes')""",
                (digest, p["id"], db.tag(digest, code), db.pack(code)),
            )
            response = JSONResponse({"ok": True})
            cookie(response, r, "challenge", ticket, 300)
            return response

    @app.post("/api/verify")
    def verify(body: Verify, r: Request):
        digest = key(r, "challenge")
        with db.connect() as c:
            row = c.execute(
                """SELECT * FROM challenges WHERE ticket=%s AND expires>now()
                   AND NOT used AND attempts<5 FOR UPDATE""",
                (digest,),
            ).fetchone()
            if not row:
                return fail(410, "expired")
            if not hmac.compare_digest(db.tag(digest, body.code), row["code_hash"]):
                c.execute(
                    """UPDATE challenges SET attempts=attempts+1,
                          inbox=CASE WHEN attempts>=4 THEN NULL ELSE inbox END WHERE ticket=%s""",
                    (digest,),
                )
                db.audit(c, digest, "code_rejected")
                return (
                    fail(410, "expired") if row["attempts"] >= 4 else fail(400, "wrong")
                )
            account = c.execute(
                "SELECT id FROM people WHERE id=%s AND role='patient'", (row["owner"],)
            ).fetchone()
            if not account:
                return fail(403, "forbidden")
            c.execute(
                "UPDATE challenges SET inbox=NULL, used=true WHERE ticket=%s", (digest,)
            )
            db.audit(c, db.tag("actor", str(row["owner"])), "verified")
            response = grant(c, r, "patient", row["owner"], 1800)
            cookie(response, r, "challenge", "", 0)
            return response

    @app.post("/api/logout")
    def logout(r: Request):
        with db.connect() as c:
            c.execute("DELETE FROM sessions WHERE digest=%s", (key(r, "patient"),))
            c.execute("DELETE FROM challenges WHERE ticket=%s", (key(r, "challenge"),))
            db.audit(c, key(r, "patient"), "logout")
        response = JSONResponse({"ok": True})
        for name in ("patient", "challenge"):
            cookie(response, r, name, "", 0)
        return response

    @app.get("/api/me")
    def profile(r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            rows = c.execute(
                "SELECT * FROM visits WHERE owner=%s ORDER BY starts", (p["id"],)
            ).fetchall()
            events = c.execute(
                """SELECT event,happened,visit FROM history JOIN visits ON visits.id=history.visit
                WHERE history.owner=%s AND visits.owner=history.owner ORDER BY happened DESC""",
                (p["id"],),
            ).fetchall()
            return {
                "patient": db.unpack(p["profile"]),
                "visits": [db.visit_data(v) for v in rows],
                "history": events,
                "checks": time_check.history(c, db, p["id"]),
                "expires": p["expires"],
            }

    @app.get("/api/visits/{visit_id}")
    def visit(visit_id: UUID, r: Request):
        with db.connect() as c:
            p = patient(c, r)
            if not p:
                return fail(401, "signed_out")
            row = c.execute(
                "SELECT * FROM visits WHERE owner=%s AND id=%s", (p["id"], visit_id)
            ).fetchone()
            if not row:
                db.audit(c, p["lookup"], "visit_denied")
                return fail(404, "not_found")
            return db.visit_data(row)

    @app.post("/api/code/inline")
    def own_code(body: Unlock, r: Request):
        # Show only this browser's pending sign-in challenge. No operator
        # session is issued and the full inbox stays outside the patient UI.
        with db.connect() as c:
            if db.throttled(c, client(r), "inbox_attempt", 10, "5 minutes"):
                return fail(429, "slow")
            if not hmac.compare_digest(db.pin, body.pin.encode()):
                return fail(403, "locked")
            row = c.execute(
                """SELECT inbox FROM challenges WHERE ticket=%s AND expires>now()
                AND NOT used AND attempts<5 AND inbox IS NOT NULL""",
                (key(r, "challenge"),),
            ).fetchone()
            if not row:
                return fail(410, "expired")
            return {"code": db.unpack(row["inbox"])}

    @app.post("/api/inbox/unlock")
    def unlock(body: Unlock, r: Request):
        with db.connect() as c:
            db.expire(c)
            if db.throttled(c, client(r), "inbox_attempt", 10, "5 minutes"):
                return fail(429, "slow")
            if not hmac.compare_digest(db.pin, body.pin.encode()):
                return fail(403, "locked")
            return grant(c, r, "inbox", None, 900)

    @app.get("/api/inbox")
    def inbox(r: Request):
        with db.connect() as c:
            match = c.execute(
                """SELECT 1 FROM sessions WHERE digest=%s
                    AND kind='inbox' AND expires>now()""",
                (key(r, "inbox"),),
            ).fetchone()
            if not match:
                return fail(401, "locked")
            rows = c.execute("""SELECT p.profile,t.inbox,t.expires FROM challenges t JOIN people p ON p.id=t.owner
                   WHERE t.expires>now() AND t.inbox IS NOT NULL AND NOT t.used ORDER BY t.expires DESC""").fetchall()
            return [
                {
                    "patient": db.unpack(v["profile"])["code"],
                    "code": db.unpack(v["inbox"]),
                    "expires": v["expires"],
                }
                for v in rows
            ]

    @app.post("/api/inbox/lock")
    def lock(r: Request):
        with db.connect() as c:
            c.execute("DELETE FROM sessions WHERE digest=%s", (key(r, "inbox"),))
        response = JSONResponse({"ok": True})
        cookie(response, r, "inbox", "", 0)
        return response

    follow.install(app, db, patient, client, fail)
    from .voice_api import install

    install(
        app,
        db,
        patient,
        key,
        client,
        cookie,
        fail,
        Unlock,
        rehearsal=rehearsal,
        simulator=not public_demo,
    )

    @app.get("/line")
    @app.get("/phone")
    def practice_phone():
        if public_demo:
            return RedirectResponse("/", status_code=303)
        return index()

    @app.get("/pickup")
    @app.get("/staff")
    @app.get("/inbox")
    def index():
        return FileResponse(ROOT / "dist/index.html")

    @app.get("/")
    def start(r: Request):
        if phone_demo and r.query_params.get("dashboard") != "1":
            return RedirectResponse("/phone")
        return index()

    if (ROOT / "dist").exists():
        app.mount("/", StaticFiles(directory=ROOT / "dist"))
    return app
