"""Public patient demonstration. One temporary clinic per browser, one process."""

import os
import re
import secrets
from contextvars import ContextVar
from threading import Event, Lock, Thread
from time import monotonic
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from starlette.concurrency import run_in_threadpool

from . import follow
from .api import fail, make_app
from .db import ROOT, Store


class Clinics(Store):
    # Schema names are generated locally and are never taken from a URL, cookie or header.
    scope = ContextVar("clinic", default=None)
    max_clinics = 48
    lifetime = 2 * 3600

    def __init__(self, path):
        self.guard = Lock()
        self.visitors = {}
        self.passes = {}
        super().__init__(path)
        # Render's free disk is transient. Discard only this demo's orphaned namespaces.
        with super().connect() as c:
            for row in c.execute(
                "SELECT nspname FROM pg_namespace WHERE nspname ~ '^demo_[0-9a-f]{32}$'"
            ).fetchall():
                c.execute(
                    sql.SQL("DROP SCHEMA {} CASCADE").format(
                        sql.Identifier(row["nspname"])
                    )
                )

    def connect(self):
        name = self.scope.get()
        if not name:
            return super().connect()
        return psycopg.connect(
            self.uri,
            row_factory=dict_row,
            connect_timeout=3,
            options="-c search_path=" + name,
        )

    def new_clinic(self):
        with self.guard:
            if len(self.visitors) >= self.max_clinics:
                return None
            token = secrets.token_urlsafe(32)
            name = "demo_" + secrets.token_hex(16)
            with super().connect() as c:
                c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
            marker = self.scope.set(name)
            try:
                self.setup()
            except Exception:
                self.drop(name)
                raise
            finally:
                self.scope.reset(marker)
            self.visitors[token] = (name, monotonic())
            return token

    def drop(self, name):
        with super().connect() as c:
            c.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))

    def pass_pin(self, ref, alias):
        return f"{int(self.tag('demo_pass', str(ref) + '|' + str(alias))[:12], 16) % 100000000:08d}"

    def share_pass(self, ref, alias):
        with self.guard:
            self.passes[str(ref)] = self.scope.get()
        return self.pass_pin(ref, alias)

    async def route(self, request, call_next):
        path = request.url.path
        if path in ("/staff", "/inbox") or path.startswith(
            ("/api/staff", "/api/code", "/api/verify", "/api/voice/transcribe")
        ):
            return fail(404, "unavailable")
        if path.startswith("/api/inbox"):
            if path == "/api/inbox/lock" and request.method == "POST":
                from fastapi.responses import JSONResponse

                return JSONResponse({"ok": True})
            return fail(404, "unavailable")
        if not path.startswith("/api/"):
            return await call_next(request)
        token = request.cookies.get("__Host-mv-demo")
        fresh = False
        if path == "/api/pickup/redeem":
            # A recipient can use the pass in another browser. The only accessible
            # operation is a locked, PIN-checked, single-use redemption.
            try:
                ref = str(UUID((await request.json())["id"]))
            except (ValueError, KeyError, AttributeError, TypeError):
                return fail(403, "unavailable")
            with self.guard:
                name = self.passes.get(ref)
            if not name:
                return fail(403, "unavailable")
        else:
            if (
                path == "/api/demo"
                and request.method == "GET"
                and token not in self.visitors
            ):
                token = await run_in_threadpool(self.new_clinic)
                if not token:
                    return fail(429, "slow")
                fresh = True
            item = self.visitors.get(token)
            if item is None:
                return fail(401, "signed_out")
            name = item[0]
            self.visitors[token] = (name, monotonic())
        marker = self.scope.set(name)
        try:
            response = await call_next(request)
        finally:
            self.scope.reset(marker)
        if fresh:
            response.set_cookie(
                "__Host-mv-demo",
                token,
                secure=True,
                httponly=True,
                samesite="strict",
                path="/",
            )
        return response

    def maintain(self, stop):
        while not stop.wait(8):
            for token, (name, seen) in list(self.visitors.items()):
                if stop.is_set():
                    break
                marker = self.scope.set(name)
                try:
                    if monotonic() - seen > self.lifetime:
                        with self.guard:
                            if self.visitors.get(token) != (name, seen):
                                continue
                            del self.visitors[token]
                            self.passes = {
                                k: v for k, v in self.passes.items() if v != name
                            }
                        self.drop(name)
                    else:
                        follow.tick(self)
                except (psycopg.Error, OSError, ValueError):
                    import logging

                    logging.getLogger("medivo").warning("Demo maintenance interrupted")
                finally:
                    self.scope.reset(marker)


def portal(db, port):
    origin = os.getenv("MEDIVO_ORIGIN", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.onrender\.com", origin) or os.getenv(
        "CODEX_PREVIEW_HOST"
    ):
        raise ValueError("The hosted demo requires its own Render HTTPS origin.")
    return make_app(db, port, public_demo=True)


if __name__ == "__main__":
    import uvicorn

    os.environ["MEDIVO_ORIGIN"] = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
    port = int(os.getenv("PORT", "10000"))
    db = Clinics(ROOT / ".runtime" / "patient-portal")
    app = portal(db, port)
    stop = Event()
    worker = Thread(target=db.maintain, args=(stop,), daemon=True)
    worker.start()
    try:
        uvicorn.run(
            app, host="0.0.0.0", port=port, access_log=False, proxy_headers=False
        )
    finally:
        stop.set()
        worker.join(timeout=5)
