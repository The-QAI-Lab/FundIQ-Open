"""Weekly background refresh of each profile's school funding pages.

Runs inside the FundIQ server (no cron, no extra service). Wakes hourly; any school domain whose last refresh is
older than REFRESH_DAYS is crawled again, politely, one after another. Turn it off in Settings or with
FUNDIQ_SCHEDULER=0. The server must be running for it to fire.
"""
from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timedelta, timezone

from . import store
from .sources import sync

log = logging.getLogger("fundiq.scheduler")
REFRESH_DAYS = 7
CHECK_EVERY_S = 3600


def enabled() -> bool:
    return os.environ.get("FUNDIQ_SCHEDULER", "1") != "0" and store.get_setting("school_refresh", "on") != "off"


def last_runs() -> dict[str, str]:
    return {d: store.get_setting(f"school_last:{d}") for d in sync.school_domains() if store.get_setting(f"school_last:{d}")}


def run_due(now: datetime | None = None, force: bool = False) -> list[dict]:
    """Refresh every stale school domain. Returns one report per domain refreshed."""
    now = now or datetime.now(timezone.utc)
    out = []
    for d in sync.school_domains():
        raw = store.get_setting(f"school_last:{d}")
        if not force and raw and now - datetime.fromisoformat(raw) < timedelta(days=REFRESH_DAYS):
            continue
        try:
            out.append(sync.sync_school(d))
        except Exception as exc:  # noqa: BLE001 - one bad school must not stop the others
            log.warning("school refresh failed for %s: %s", d, exc)
            out.append({"domain": d, "error": str(exc)[:120]})
        store.set_setting(f"school_last:{d}", now.isoformat())  # record even on failure: retry next week, don't hammer
    return out


class Scheduler:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _loop(self) -> None:
        while not self._stop.wait(5 if self._first else CHECK_EVERY_S):
            self._first = False
            try:
                if enabled():
                    run_due()
            except Exception:
                log.exception("scheduler tick failed")

    def start(self) -> None:
        if os.environ.get("FUNDIQ_SCHEDULER", "1") == "0" or self._thread:
            return
        self._first = True
        self._thread = threading.Thread(target=self._loop, name="fundiq-school-refresh", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
