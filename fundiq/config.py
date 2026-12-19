"""Runtime configuration. Everything is overridable by environment variables."""
from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    d = Path(os.environ.get("FUNDIQ_DATA_DIR", Path.home() / ".fundiq")).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path() -> Path:
    return Path(os.environ.get("FUNDIQ_DB", data_dir() / "fundiq.db"))


def access_token() -> str | None:
    """Optional shared token protecting /api when you expose FundIQ beyond localhost."""
    return os.environ.get("FUNDIQ_ACCESS_TOKEN") or None
