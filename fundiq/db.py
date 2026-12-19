"""SQLite storage. One file, zero services — easy for any researcher to run and back up."""
from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS lab (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  data TEXT NOT NULL,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS researchers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  data TEXT NOT NULL,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS opportunities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  uid TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  funder TEXT,
  deadline TEXT,
  source TEXT,
  data TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_opp_kind ON opportunities(kind);
CREATE TABLE IF NOT EXISTS tracker (
  opportunity_id INTEGER PRIMARY KEY REFERENCES opportunities(id) ON DELETE CASCADE,
  status TEXT NOT NULL DEFAULT 'saved',
  note TEXT DEFAULT '',
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner TEXT NOT NULL,            -- 'lab' or 'r:<researcher id>'
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  filename TEXT DEFAULT '',
  mime TEXT DEFAULT '',
  size INTEGER DEFAULT 0,
  url TEXT DEFAULT '',
  meta TEXT DEFAULT '{}',         -- JSON: authors, year, venue, abstract, note
  text TEXT DEFAULT '',           -- text extracted locally; used only for matching
  content BLOB,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_doc_owner ON documents(owner);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

_lock = threading.RLock()          # serialises writes and one-time schema setup
_local = threading.local()         # one SQLite connection per thread (connections are not safe to share)
_ready: set[str] = set()           # database files whose schema is already created


def connect() -> sqlite3.Connection:
    """Return this thread's connection to the current database file."""
    path = str(config.db_path())
    conn = getattr(_local, "conn", None)
    if conn is not None and getattr(_local, "path", None) == path:
        return conn
    if conn is not None:
        conn.close()
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    with _lock:
        if path not in _ready:
            conn.executescript(_SCHEMA)
            conn.commit()
            _ready.add(path)
    _local.conn, _local.path = conn, path
    return conn


@contextmanager
def tx() -> Iterator[sqlite3.Connection]:
    with _lock:
        c = connect()
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def loads(s: str) -> Any:
    return json.loads(s)
