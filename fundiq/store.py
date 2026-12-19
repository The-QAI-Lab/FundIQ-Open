"""Persistence helpers: profiles, opportunities, tracker, settings, API keys."""
from __future__ import annotations

import hashlib
import os
import re
import stat

from . import config, db, documents
from .schemas import LabProfile, LLMSettings, Opportunity, ResearcherProfile

# ---- settings & secrets ---------------------------------------------------

KNOWN_KEYS = {
    "SIMPLER_GRANTS_API_KEY": "Simpler.Grants.gov API key (richer, faster federal grant search)",
    "BRAVE_SEARCH_API_KEY": "Brave Search API key (finds more scholarship/fellowship pages on school .edu sites)",
}


def get_setting(key: str, default: str = "") -> str:
    row = db.connect().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with db.tx() as c:
        c.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
    _tighten_db_permissions()


def del_setting(key: str) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM settings WHERE key=?", (key,))


def _tighten_db_permissions() -> None:
    try:
        os.chmod(config.db_path(), stat.S_IRUSR | stat.S_IWUSR)  # keys live in this file: owner-only
    except OSError:
        pass


def get_api_key(name: str) -> str:
    """Environment variable wins over the value saved in the UI."""
    return os.environ.get(name) or get_setting(f"apikey:{name}")


def list_api_keys() -> list[dict]:
    names = set(KNOWN_KEYS)
    for r in db.connect().execute("SELECT key FROM settings WHERE key LIKE 'apikey:%'"):
        names.add(r["key"].split(":", 1)[1])
    out = []
    for n in sorted(names):
        v = get_api_key(n)
        out.append({
            "name": n,
            "description": KNOWN_KEYS.get(n, "Custom key"),
            "set": bool(v),
            "preview": mask(v),
            "from_env": bool(os.environ.get(n)),
        })
    return out


def mask(v: str) -> str:
    if not v:
        return ""
    return "•" * 8 + v[-4:] if len(v) > 8 else "•" * len(v)


def valid_key_name(n: str) -> bool:
    return bool(re.fullmatch(r"[A-Z][A-Z0-9_]{2,63}", n))


def get_llm() -> LLMSettings:
    raw = get_setting("llm")
    s = LLMSettings.model_validate(db.loads(raw)) if raw else LLMSettings()
    env_key = os.environ.get("THOTH_LLM_API_KEY")
    if env_key:
        s.api_key = env_key
    return s


def set_llm(s: LLMSettings) -> None:
    prev = get_llm()
    if not s.api_key:  # blank = keep existing secret
        s.api_key = prev.api_key
    set_setting("llm", db.dumps(s.model_dump()))


# ---- profiles -------------------------------------------------------------

def get_lab() -> LabProfile:
    row = db.connect().execute("SELECT data FROM lab WHERE id=1").fetchone()
    lab = LabProfile.model_validate(db.loads(row["data"])) if row else LabProfile()
    documents.attach_lab(lab)
    return lab


def save_lab(p: LabProfile) -> LabProfile:
    with db.tx() as c:
        c.execute(
            "INSERT INTO lab(id,data) VALUES(1,?) ON CONFLICT(id) DO UPDATE "
            "SET data=excluded.data, updated_at=CURRENT_TIMESTAMP",
            (db.dumps(p.model_dump()),),
        )
    return p


def list_researchers() -> list[ResearcherProfile]:
    out = []
    for r in db.connect().execute("SELECT id,data FROM researchers ORDER BY id"):
        p = ResearcherProfile.model_validate(db.loads(r["data"]))
        p.id = r["id"]
        documents.attach_researcher(p, p.id)
        out.append(p)
    return out


def get_researcher(rid: int) -> ResearcherProfile | None:
    r = db.connect().execute("SELECT id,data FROM researchers WHERE id=?", (rid,)).fetchone()
    if not r:
        return None
    p = ResearcherProfile.model_validate(db.loads(r["data"]))
    p.id = r["id"]
    documents.attach_researcher(p, p.id)
    return p


def save_researcher(p: ResearcherProfile, rid: int | None = None) -> ResearcherProfile:
    data = db.dumps(p.model_dump(exclude={"id"}))
    with db.tx() as c:
        if rid is None:
            rid = c.execute("INSERT INTO researchers(data) VALUES(?)", (data,)).lastrowid
        else:
            c.execute("UPDATE researchers SET data=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (data, rid))
    p.id = rid
    return p


def delete_researcher(rid: int) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM researchers WHERE id=?", (rid,))
        c.execute("DELETE FROM documents WHERE owner=?", (f"r:{rid}",))


# ---- opportunities --------------------------------------------------------

def make_uid(o: Opportunity) -> str:
    base = f"{o.source}|{o.url}|{o.funder}|{o.title}"
    return hashlib.sha1(base.strip().lower().encode()).hexdigest()[:20]


def upsert_opportunity(o: Opportunity) -> tuple[int, bool]:
    """Insert or update by stable uid. Returns (id, created)."""
    o.uid = o.uid or make_uid(o)
    data = db.dumps(o.model_dump(exclude={"id"}))
    with db.tx() as c:
        row = c.execute("SELECT id FROM opportunities WHERE uid=?", (o.uid,)).fetchone()
        if row:
            c.execute(
                "UPDATE opportunities SET kind=?,title=?,funder=?,deadline=?,source=?,data=? WHERE id=?",
                (o.kind, o.title, o.funder, o.deadline, o.source, data, row["id"]),
            )
            return row["id"], False
        cur = c.execute(
            "INSERT INTO opportunities(uid,kind,title,funder,deadline,source,data) VALUES(?,?,?,?,?,?,?)",
            (o.uid, o.kind, o.title, o.funder, o.deadline, o.source, data),
        )
        return cur.lastrowid, True


def _row_to_opp(r) -> Opportunity:
    o = Opportunity.model_validate(db.loads(r["data"]))
    o.id = r["id"]
    return o


def list_opportunities(kind: str | None = None) -> list[Opportunity]:
    q, args = "SELECT id,data FROM opportunities", ()
    if kind:
        q, args = q + " WHERE kind=?", (kind,)
    return [_row_to_opp(r) for r in db.connect().execute(q, args)]


def get_opportunity(oid: int) -> Opportunity | None:
    r = db.connect().execute("SELECT id,data FROM opportunities WHERE id=?", (oid,)).fetchone()
    return _row_to_opp(r) if r else None


def delete_opportunity(oid: int) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM opportunities WHERE id=?", (oid,))


def get_tracker() -> dict[int, dict]:
    return {
        r["opportunity_id"]: {"status": r["status"], "note": r["note"]}
        for r in db.connect().execute("SELECT opportunity_id,status,note FROM tracker")
    }


def set_tracker(oid: int, status: str, note: str) -> None:
    with db.tx() as c:
        c.execute(
            "INSERT INTO tracker(opportunity_id,status,note) VALUES(?,?,?) ON CONFLICT(opportunity_id) "
            "DO UPDATE SET status=excluded.status, note=excluded.note, updated_at=CURRENT_TIMESTAMP",
            (oid, status, note),
        )


def clear_tracker(oid: int) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM tracker WHERE opportunity_id=?", (oid,))


def get_school_urls() -> list[str]:
    raw = get_setting("school_urls")
    return db.loads(raw) if raw else []


def set_school_urls(urls: list[str]) -> list[str]:
    clean = list(dict.fromkeys(u.strip() for u in urls if u.strip().startswith(("http://", "https://"))))[:25]
    set_setting("school_urls", db.dumps(clean))
    return clean
