"""Refresh the opportunity library from enabled sources."""
from __future__ import annotations

from .. import store
from . import catalog, grants_gov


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
    for q in qs:
        try:
            for o in grants_gov.fetch(q, rows=rows_per_query, api_key=key):
                _, created = store.upsert_opportunity(o)
                report["grants_gov"]["added" if created else "updated"] += 1
        except Exception as exc:  # noqa: BLE001 - one failing query must not stop the sync
            report["grants_gov"]["errors"].append(f"{q}: {str(exc)[:160]}")
    if not qs:
        report["grants_gov"]["errors"].append("Add research areas or keywords to your lab/researcher profiles to pull matching grants.")
    return report
