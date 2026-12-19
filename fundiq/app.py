"""FundIQ HTTP API + static UI."""
from __future__ import annotations

import contextlib
import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import ASSISTANT_NAME, __version__, config, documents, llm, scheduler, store, thoth
from . import demo as demo_mod
from .matching import Corpus, Match, match_lab, match_researcher, opportunity_text, tokenize
from .prep import MATERIAL_KEYS, build_plan, to_ics
from .readiness import analyze
from .schemas import (
    ApiKeyIn,
    ChatIn,
    DocLinkIn,
    DocTextIn,
    LabProfile,
    LLMSettings,
    LookupIn,
    Opportunity,
    ResearcherProfile,
    TrackUpdate,
)
from .sources import edu as edu_mod
from .sources import reporter
from .sources import sync as sync_mod

_scheduler = scheduler.Scheduler()


@contextlib.asynccontextmanager
async def lifespan(_app):
    _scheduler.start()  # weekly school-funding refresh
    yield
    _scheduler.stop()


app = FastAPI(title="FundIQ", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)


@app.middleware("http")
async def guard(request: Request, call_next):
    tok = config.access_token()
    p = request.url.path
    if tok and p.startswith("/api") and p != "/api/health":
        sent = request.headers.get("x-fundiq-token") or request.headers.get("authorization", "").removeprefix("Bearer ")
        if sent != tok:
            return JSONResponse({"detail": "Missing or invalid access token"}, status_code=401)
    resp = await call_next(request)
    resp.headers["X-Robots-Tag"] = "noai, noimageai, noindex"  # see LICENSE §5 and /ai.txt
    resp.headers["Cache-Control"] = "no-store" if p.startswith("/api") else resp.headers.get("Cache-Control", "no-cache")
    return resp


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__, "assistant": ASSISTANT_NAME, "auth_required": bool(config.access_token())}


# ---- demo data --------------------------------------------------------------

@app.get("/api/demo")
def demo_status():
    return {"active": demo_mod.active()}


@app.post("/api/demo")
def demo_load():
    """Load a fictional lab, researchers and opportunities. Refuses to touch an existing real profile."""
    lab = store.get_lab()
    if not demo_mod.active() and (lab.name or lab.research_areas or store.list_researchers()):
        raise HTTPException(409, "You already have a profile. Demo data only loads into an empty FundIQ.")
    return demo_mod.load()


@app.delete("/api/demo")
def demo_remove():
    return demo_mod.remove()


# ---- profiles -------------------------------------------------------------

@app.get("/api/lab")
def get_lab():
    return store.get_lab()


@app.put("/api/lab")
def put_lab(p: LabProfile):
    return store.save_lab(p)


@app.get("/api/researchers")
def researchers():
    return store.list_researchers()


@app.post("/api/researchers")
def add_researcher(p: ResearcherProfile):
    return store.save_researcher(p)


@app.put("/api/researchers/{rid}")
def edit_researcher(rid: int, p: ResearcherProfile):
    if not store.get_researcher(rid):
        raise HTTPException(404, "Researcher not found")
    return store.save_researcher(p, rid)


@app.delete("/api/researchers/{rid}")
def remove_researcher(rid: int):
    store.delete_researcher(rid)
    return {"ok": True}


# ---- documents: statements, essays, letters, preprint / journal links -------

def _doc(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except documents.DocError as e:
        raise HTTPException(e.status, str(e)) from e


@app.get("/api/documents")
def list_documents(owner: str = "lab"):
    items = _doc(documents.list_docs, owner)
    return {"items": items, "kinds": documents.kind_list(owner), "counts_toward": documents.usage(owner),
            "limits": {"max_mb": documents.MAX_BYTES // (1024 * 1024), "types": sorted(documents.ALLOWED_EXT)}}


@app.get("/api/documents/summary")
def documents_summary():
    return documents.counts_by_owner()


@app.post("/api/documents/file")
async def upload_document(request: Request, owner: str, kind: str, filename: str, title: str = ""):
    """Raw-body upload (the browser sends the file as the request body; no multipart dependency needed)."""
    limit = documents.MAX_BYTES
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(413, f"File is larger than {limit // (1024 * 1024)} MB.")
    buf = bytearray()
    async for chunk in request.stream():
        buf += chunk
        if len(buf) > limit:
            raise HTTPException(413, f"File is larger than {limit // (1024 * 1024)} MB.")
    return _doc(documents.add_file, owner, kind, title, filename, bytes(buf))


@app.post("/api/documents/text")
def add_document_text(d: DocTextIn):
    return _doc(documents.add_text, d.owner, d.kind, d.title, d.text)


@app.post("/api/documents/link")
def add_document_link(d: DocLinkIn):
    return _doc(documents.add_link, d.owner, d.kind, d.url, d.title, d.abstract, d.authors, d.year, d.venue)


@app.post("/api/documents/lookup")
def lookup_document(d: LookupIn):
    """Fill in title/abstract for an arXiv or DOI link. Contacts only arxiv.org / crossref.org with the id you typed."""
    return {"found": bool(info := _doc(documents.lookup, d.url)), **(info or {})}


@app.get("/api/documents/{did}/download")
def download_document(did: int):
    name, mime, data = _doc(documents.get_file, did)
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"})


@app.delete("/api/documents/{did}")
def delete_document(did: int):
    documents.delete_doc(did)
    return {"ok": True}


# ---- opportunities --------------------------------------------------------

@app.get("/api/opportunities")
def opportunities(kind: str | None = None, q: str | None = None):
    items = store.list_opportunities(kind)
    if q:
        needle = q.lower()
        items = [o for o in items if needle in (o.title + " " + o.funder + " " + o.summary).lower()]
    return items


@app.post("/api/opportunities")
def add_opportunity(o: Opportunity):
    o.source = o.source if o.source != "catalog" else "manual"
    oid, created = store.upsert_opportunity(o)
    return {"id": oid, "created": created}


@app.delete("/api/opportunities/{oid}")
def remove_opportunity(oid: int):
    store.delete_opportunity(oid)
    return {"ok": True}


@app.post("/api/opportunities/import")
async def import_opportunities(request: Request):
    """Bulk import: JSON array of opportunities, or CSV with a header row (title,funder,kind,deadline,url,...)."""
    body = (await request.body()).decode("utf-8", "replace")
    items: list[dict]
    try:
        parsed = json.loads(body)
        items = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        items = list(csv.DictReader(io.StringIO(body)))
    added = skipped = 0
    for it in items:
        try:
            for k in ("fields", "career_stages", "citizenship"):
                if isinstance(it.get(k), str):
                    it[k] = [x.strip() for x in it[k].split(";") if x.strip()]
            it = {k: v for k, v in it.items() if v not in ("", None)}
            o = Opportunity.model_validate({**it, "source": "import"})
            store.upsert_opportunity(o)
            added += 1
        except Exception:  # noqa: BLE001
            skipped += 1
    return {"imported": added, "skipped": skipped}


@app.post("/api/opportunities/extract")
async def extract(request: Request):
    data = await request.json()
    try:
        o = thoth.extract_opportunity(str(data.get("text", "")), str(data.get("url", "")))
    except llm.LLMUnavailable as e:
        raise HTTPException(502, str(e)) from e
    return o


@app.post("/api/sync")
def sync():
    return sync_mod.sync_all()


@app.post("/api/sync/school")
def sync_school(profile: str = "lab"):
    """Find funding published on the school's own site, from the profile's email domain."""
    r = store.get_researcher(int(profile[2:])) if profile.startswith("r:") else None
    domain = edu_mod.school_domain(r.email if r else store.get_lab().contact_email)
    if not domain:
        raise HTTPException(422, "Add an academic email (e.g. you@school.edu) to this profile first.")
    out = sync_mod.sync_school(domain)
    store.set_setting(f"school_last:{domain}", datetime.now(timezone.utc).isoformat())
    return out


@app.get("/api/insights/funded")
def funded_insights(profile: str = "lab"):
    """NIH RePORTER: which institutes and mechanisms fund work like yours (awarded projects, not open calls)."""
    lab, r = store.get_lab(), (store.get_researcher(int(profile[2:])) if profile.startswith("r:") else None)
    terms = (r.research_interests + r.keywords if r else lab.research_areas + lab.keywords)[:3]
    if not terms:
        raise HTTPException(422, "Add research interests or areas to your profile first.")
    try:
        projects, seen = [], set()
        for t in terms:  # one search per interest: multi-word AND queries are too strict
            for p in reporter.search(t, limit=20):
                if p.get("project_num") not in seen:
                    seen.add(p.get("project_num"))
                    projects.append(p)
    except Exception as e:
        raise HTTPException(502, f"NIH RePORTER unreachable: {str(e)[:120]}") from e
    return {"query": terms, **reporter.summarize(projects)}


@app.get("/api/settings/school-urls")
def get_school_urls():
    return store.get_school_urls()


@app.put("/api/settings/school-urls")
def put_school_urls(urls: list[str]):
    """Your school's own scholarship/funding pages. Used as extra crawl starting points (same domain only)."""
    return store.set_school_urls(urls)


@app.get("/api/settings/school-refresh")
def get_school_refresh():
    return {"enabled": scheduler.enabled(), "interval_days": scheduler.REFRESH_DAYS, "last": scheduler.last_runs(), "schools": sync_mod.school_domains()}


@app.put("/api/settings/school-refresh")
def put_school_refresh(body: dict):
    store.set_setting("school_refresh", "on" if body.get("enabled") else "off")
    return get_school_refresh()


@app.get("/api/schools")
def schools():
    return sync_mod.school_domains()


# ---- matching -------------------------------------------------------------

def _compute(profile: str, kind: str | None) -> tuple[list[Match], LabProfile, ResearcherProfile | None]:
    lab = store.get_lab()
    allo = store.list_opportunities()
    corpus = Corpus([tokenize(opportunity_text(o)) for o in allo])
    pool = [o for o in allo if not kind or kind == "school" or o.kind == kind]
    if profile.startswith("r:"):
        r = store.get_researcher(int(profile[2:]))
        if not r:
            raise HTTPException(404, "Researcher not found")
        return match_researcher(r, pool, corpus, lab), lab, r
    return match_lab(lab, store.list_researchers(), pool, corpus), lab, None


def _match_json(m: Match, tracker: dict, profile_obj) -> dict:
    d = m.opportunity.model_dump(exclude={"description"})
    d.update(score=m.score, reasons=m.reasons, cautions=m.cautions, days_left=m.days_left,
             track=tracker.get(m.opportunity.id), **analyze(m.opportunity, profile_obj, m.score, m.days_left))
    return d


@app.get("/api/matches")
def matches(profile: str = "lab", kind: str | None = None, limit: int = 60, min_score: float = 0):
    ms, lab, who = _compute(profile, kind)
    tr = store.get_tracker()
    out = [_match_json(m, tr, who or lab) for m in ms if m.score >= min_score]
    if kind == "school":
        out = [m for m in out if m["school_domain"]]
    return out[:limit]


# ---- tracker --------------------------------------------------------------

@app.get("/api/tracker")
def tracker():
    tr = store.get_tracker()
    out = []
    for oid, t in tr.items():
        o = store.get_opportunity(oid)
        if o:
            out.append({**o.model_dump(), "track": t})
    return out


@app.put("/api/tracker/{oid}")
def track(oid: int, t: TrackUpdate):
    if not store.get_opportunity(oid):
        raise HTTPException(404, "Opportunity not found")
    store.set_tracker(oid, t.status, t.note)
    return {"ok": True}


@app.delete("/api/tracker/{oid}")
def untrack(oid: int):
    store.clear_tracker(oid)
    return {"ok": True}


# ---- settings: LLM + API keys ---------------------------------------------

def _public_llm(s: LLMSettings) -> dict:
    d = s.model_dump()
    d["api_key"] = ""
    d["api_key_set"] = bool(s.api_key)
    return d


@app.get("/api/settings/llm")
def get_llm():
    return _public_llm(store.get_llm())


@app.put("/api/settings/llm")
def put_llm(s: LLMSettings):
    store.set_llm(s)
    return _public_llm(store.get_llm())


@app.post("/api/settings/llm/test")
def test_llm():
    try:
        r = llm.chat(store.get_llm(), [{"role": "user", "content": "Reply with the single word: ready"}], temperature=0)
    except llm.LLMUnavailable as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "reply": r.text[:200], "model": r.model, "latency_ms": round(r.latency_ms)}


@app.get("/api/settings/keys")
def keys():
    return store.list_api_keys()


@app.put("/api/settings/keys")
def put_key(k: ApiKeyIn):
    name = k.name.strip().upper()
    if not store.valid_key_name(name):
        raise HTTPException(422, "Key names look like MY_SERVICE_API_KEY (A–Z, 0–9, underscore).")
    if not k.value.strip():
        raise HTTPException(422, "Empty key value")
    store.set_setting(f"apikey:{name}", k.value.strip())
    return {"ok": True}


@app.delete("/api/settings/keys/{name}")
def delete_key(name: str):
    store.del_setting(f"apikey:{name}")
    return {"ok": True}


# ---- Thoth ----------------------------------------------------------------

def _who(profile: str) -> ResearcherProfile | None:
    return store.get_researcher(int(profile[2:])) if profile.startswith("r:") else None


@app.post("/api/thoth/chat")
def thoth_chat(c: ChatIn):
    try:
        opp = store.get_opportunity(c.opportunity_id) if c.opportunity_id else None
        return thoth.chat(c.message, store.get_lab(), _who(c.profile), opp)
    except llm.LLMUnavailable as e:
        raise HTTPException(502, str(e)) from e


def _plan_for(oid: int, profile: str):
    ms, lab, who = _compute(profile, None)
    o = store.get_opportunity(oid)
    if not o:
        raise HTTPException(404, "Opportunity not found")
    m = next((x for x in ms if x.opportunity.id == oid), None)
    fit, days = (m.score, m.days_left) if m else (0.0, None)
    a = analyze(o, who or lab, fit, days)
    return o, lab, who, a, build_plan(o, a)


@app.get("/api/prep/{oid}")
def prep(oid: int, profile: str = "lab"):
    """Dated prep plan counting back from the deadline, built from what you're still missing."""
    o, _, _, a, plan = _plan_for(oid, profile)
    return {"opportunity": {"id": o.id, "title": o.title, "url": o.url}, "verdict": a["verdict_label"], "readiness": a["readiness"], **plan}


@app.get("/api/prep/{oid}/calendar.ics")
def prep_ics(oid: int, profile: str = "lab"):
    o, _, _, _, plan = _plan_for(oid, profile)
    return Response(to_ics(o, plan), media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="fundiq-prep-plan.ics"'})


@app.post("/api/prep/{oid}/done")
def prep_done(oid: int, body: dict, profile: str = "lab"):
    """Tick off a material you now have; it is saved to the profile so every checklist updates."""
    key = str(body.get("key", ""))
    if key not in MATERIAL_KEYS:
        raise HTTPException(422, "That item can't be ticked off — it depends on your history, not a document.")
    if profile.startswith("r:"):
        r = store.get_researcher(int(profile[2:]))
        if not r:
            raise HTTPException(404, "Researcher not found")
        if key not in r.materials_ready:
            r.materials_ready.append(key)
        store.save_researcher(r, r.id)
    else:
        lab = store.get_lab()
        if key not in lab.materials_ready:
            lab.materials_ready.append(key)
        store.save_lab(lab)
    return {"ok": True}


@app.post("/api/prep/{oid}/outline")
def prep_outline(oid: int, body: dict, profile: str = "lab"):
    o, lab, who, _, _ = _plan_for(oid, profile)
    try:
        return thoth.draft_outline(str(body.get("key", "")), o, lab, who)
    except llm.LLMUnavailable as e:
        raise HTTPException(502, str(e)) from e


@app.get("/api/thoth/explain/{oid}")
def thoth_explain(oid: int, profile: str = "lab"):
    ms, lab, r = _compute(profile, None)
    m = next((x for x in ms if x.opportunity.id == oid), None)
    if not m:
        o = store.get_opportunity(oid)
        if not o:
            raise HTTPException(404, "Opportunity not found")
        m = Match(o, 0.0, cautions=["Expired or filtered out of your matches"])
    try:
        return thoth.explain(m, lab, r, analyze(m.opportunity, r or lab, m.score, m.days_left))
    except llm.LLMUnavailable as e:
        raise HTTPException(502, str(e)) from e


app.mount("/", StaticFiles(directory=str(Path(__file__).parent / "static"), html=True), name="ui")
