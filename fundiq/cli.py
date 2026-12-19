"""`fundiq` command line."""
from __future__ import annotations

import argparse
import json


def main() -> None:
    ap = argparse.ArgumentParser(prog="fundiq", description="FundIQ — funding discovery for researchers (Thoth inside).")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve", help="Run the web app")
    s.add_argument("--host", default="127.0.0.1", help="Use 0.0.0.0 only with FUNDIQ_ACCESS_TOKEN set")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--open", action="store_true", help="Open the app in your browser")
    sub.add_parser("sync", help="Refresh the opportunity library")
    d = sub.add_parser("demo", help="Load (or --remove) fictional demo data to explore FundIQ")
    d.add_argument("--remove", action="store_true")
    sub.add_parser("version")
    args = ap.parse_args()

    if args.cmd == "sync":
        from .sources.sync import sync_all
        print(json.dumps(sync_all(), indent=2))
    elif args.cmd == "demo":
        from . import demo
        print(json.dumps(demo.remove() if args.remove else demo.load()))
    elif args.cmd == "version":
        from . import __version__
        print(__version__)
    else:
        import uvicorn
        host = getattr(args, "host", "127.0.0.1")
        port = getattr(args, "port", 8787)
        from . import config
        if host not in ("127.0.0.1", "localhost", "::1") and not config.access_token():
            raise SystemExit("Refusing to listen on a network interface without FUNDIQ_ACCESS_TOKEN set.")
        print(f"\n  FundIQ is running → http://{host}:{port}\n  Assistant: Thoth   ·   Data: {config.db_path()}\n  Press Ctrl+C to stop.\n")
        if getattr(args, "open", False):
            import threading
            import webbrowser
            threading.Timer(1.2, lambda: webbrowser.open(f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}")).start()
        uvicorn.run("fundiq.app:app", host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
