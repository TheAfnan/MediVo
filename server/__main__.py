import argparse
import os

import uvicorn

from .api import make_app
from .db import ROOT, Store


def main():
    parser = argparse.ArgumentParser(description="Medivo synthetic patient portal")
    parser.add_argument(
        "--port", type=int, default=int(os.getenv("MEDIVO_PORT", "3000"))
    )
    parser.add_argument("--host", default=os.getenv("MEDIVO_HOST", "127.0.0.1"))
    parser.add_argument(
        "--test-db", action="store_true", help="Use an isolated browser test cluster"
    )
    parser.add_argument(
        "--reset-demo",
        action="store_true",
        help="Reset only this installation's fictional records, then exit",
    )
    parser.add_argument(
        "--rehearsal",
        action="store_true",
        help="Isolated loopback-only judge demo with a staff scenario switch",
    )
    parser.add_argument(
        "--codespace-demo",
        action="store_true",
        help="Run a dedicated synthetic patient preview in a private GitHub Codespace.",
    )
    args = parser.parse_args()
    if args.codespace_demo:
        if (
            args.test_db
            or args.rehearsal
            or args.host != "127.0.0.1"
            or args.port != 3000
            or os.getenv("CODEX_PREVIEW_HOST")
            or os.getenv("MEDIVO_ORIGIN")
            or os.getenv("CODESPACES") != "true"
            or not os.getenv("CODESPACE_NAME")
            or os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
            != "app.github.dev"
        ):
            parser.error("Use a private Codespace with its default forwarding domain")
        os.environ["MEDIVO_ORIGIN"] = (
            f"https://{os.environ['CODESPACE_NAME']}-3000.app.github.dev"
        )
    if args.rehearsal and (
        args.test_db
        or args.host not in ("127.0.0.1", "localhost")
        or os.getenv("CODEX_PREVIEW_HOST")
        or os.getenv("MEDIVO_ORIGIN")
    ):
        parser.error("Use a separate loopback port for the rehearsal")
    if not args.reset_demo and not (ROOT / "dist/index.html").exists():
        parser.error("Run npm run build first")
    db = Store(
        ROOT
        / (
            ".codespace-demo"
            if args.codespace_demo
            else ".rehearsal"
            if args.rehearsal
            else ".test-browser"
            if args.test_db
            else ".runtime"
        )
    )
    if args.reset_demo:
        db.setup(reset=True)
        print("Local synthetic records reset.")
        return
    from threading import Event, Thread

    from .follow import worker
    from .speech import warmup

    app = make_app(db, args.port, rehearsal=args.rehearsal)
    if args.rehearsal:
        print(
            f"Fictional clinic on http://127.0.0.1:{args.port}/ — staff and helper PINs are local files in .rehearsal/",
            flush=True,
        )
    Thread(target=warmup, daemon=True).start()
    stop = Event()
    runner = Thread(target=worker, args=(db, stop), daemon=True)
    runner.start()
    try:
        uvicorn.run(
            app, host=args.host, port=args.port, access_log=False, proxy_headers=False
        )
    finally:
        stop.set()
        runner.join(timeout=5)


if __name__ == "__main__":
    main()