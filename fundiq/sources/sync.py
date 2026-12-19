"""Refresh the opportunity library from enabled sources."""
from __future__ import annotations

import contextlib

from .. import store
from . import catalog, edu, grants_gov


def _queries() -> list[str]:
    lab = store.get_lab()
    terms: list[str] = [*lab.research_areas, *lab.keywords]
    for r in store.list_researchers():
        terms += r.research_interests + r.keywords
    seen, out = set(), []
    for t in terms:
        k = t.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(t.strip())
    return out[:8]


def sync_all(rows_per_query: int = 15) -> dict:
    report = {"catalog": {"added": 0, "updated": 0}, "grants_gov": {"added": 0, "updated": 0, "queries": [], "errors": []}}
    for o in catalog.load():
        _, created = store.upsert_opportunity(o)
        report["catalog"]["added" if created else "updated"] += 1
    key = store.get_api_key("SIMPLER_GRANTS_API_KEY") or None
    qs = _queries()
    report["grants_gov"]["queries"] = qs
    report["grants_gov"]["mode"] = "simpler (API key)" if key else "public search (no key)"
    enriched = 0
    for q in qs:
        try:
            for o in grants_gov.fetch(q, rows=rows_per_query, api_key=key):
                if not key and enriched < 30:  # keyless search returns titles only: pull the full synopsis
                    with contextlib.suppress(Exception):  # enrichment is best-effort
                        o = grants_gov.enrich(o)
                        enriched += 1
                _, created = store.upsert_opportunity(o)
                report["grants_gov"]["added" if created else "updated"] += 1
        except Exception as exc:  # noqa: BLE001 - one failing query must not stop the sync
            report["grants_gov"]["errors"].append(f"{q}: {str(exc)[:160]}")
    report["grants_gov"]["enriched"] = enriched
    report["schools"] = [sync_school(d) for d in school_domains()]
    if not qs:
        report["grants_gov"]["errors"].append("Add research areas or keywords to your lab/researcher profiles to pull matching grants.")
    return report


def school_domains() -> list[str]:
    doms = [edu.school_domain(store.get_lab().contact_email)] + [edu.school_domain(r.email) for r in store.list_researchers()]
    return list(dict.fromkeys(d for d in doms if d))


def sync_school(domain: str, **kw) -> dict:
    """Crawl one school's public funding pages and store what is found."""
    opps, info = edu.discover(domain, brave_key=store.get_api_key("BRAVE_SEARCH_API_KEY"), extra_urls=store.get_school_urls(), **kw)
    added = 0
    for o in opps:
        _, created = store.upsert_opportunity(o)
        added += created
    return {**info, "added": added}
