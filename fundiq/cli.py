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
    sub.add_parser("sync", help="Refresh the opportunity library")
    sub.add_parser("version")
    args = ap.parse_args()

    if args.cmd == "sync":
        from .sources.sync import sync_all
        print(json.dumps(sync_all(), indent=2))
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
        print(f"\n  FundIQ is running → http://{host}:{port}\n  Assistant: Thoth\n")
        uvicorn.run("fundiq.app:app", host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
