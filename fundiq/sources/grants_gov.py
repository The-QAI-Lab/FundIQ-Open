"""Grants.gov connector.

* Without a key: the public Grants.gov search endpoint (no signup needed).
* With SIMPLER_GRANTS_API_KEY: Simpler.Grants.gov, which is faster and carries award sizes.
"""
from __future__ import annotations

import re
from datetime import datetime

import httpx

from ..schemas import Opportunity

LEGACY_URL = "https://api.grants.gov/v1/api/search2"
SIMPLER_URL = "https://api.simpler.grants.gov/v1/opportunities/search"


def _iso(s: str | None) -> str | None:
    if not s:
        return None
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def parse_legacy(hit: dict) -> Opportunity:
    oid = str(hit.get("id", ""))
    return Opportunity(
        kind="grant",
        title=str(hit.get("title") or "Untitled opportunity").strip(),
        funder=str(hit.get("agency") or hit.get("agencyCode") or "").strip(),
        summary=f"Opportunity {hit.get('number', '')} · CFDA {', '.join(hit.get('cfdaList') or []) or 'n/a'}",
        deadline=_iso(hit.get("closeDate")),
        url=f"https://www.grants.gov/search-results-detail/{oid}" if oid else "https://www.grants.gov",
        source="grants.gov",
    )


def parse_simpler(hit: dict) -> Opportunity:
    s = hit.get("summary") or {}
    oid = str(hit.get("opportunity_id", ""))
    return Opportunity(
        kind="grant",
        title=str(hit.get("opportunity_title") or "Untitled opportunity").strip(),
        funder=str(hit.get("agency_name") or hit.get("agency") or hit.get("agency_code") or "").strip(),
        summary=str(s.get("summary_description") or "")[:1500],
        eligibility=str(s.get("applicant_eligibility_description") or "")[:1500],
        amount_min=_num(s.get("award_floor")),
        amount_max=_num(s.get("award_ceiling")),
        deadline=_iso(s.get("close_date")),
        url=f"https://simpler.grants.gov/opportunity/{oid}" if oid else "https://simpler.grants.gov",
        source="simpler.grants.gov",
    )


def fetch(query: str, rows: int = 25, api_key: str | None = None, client: httpx.Client | None = None) -> list[Opportunity]:
    own = client is None
    client = client or httpx.Client(timeout=30.0)
    try:
        if api_key:
            r = client.post(SIMPLER_URL, headers={"X-API-Key": api_key}, json={
                "query": query[:100],
                "filters": {"opportunity_status": {"one_of": ["posted", "forecasted"]}},
                "pagination": {"page_offset": 1, "page_size": rows,
                               "sort_order": [{"order_by": "post_date", "sort_direction": "descending"}]},
            })
            r.raise_for_status()
            return [parse_simpler(h) for h in (r.json().get("data") or []) if isinstance(h, dict)]
        r = client.post(LEGACY_URL, json={"keyword": query[:100], "rows": rows, "oppStatuses": "forecasted|posted"})
        r.raise_for_status()
        hits = ((r.json().get("data") or {}).get("oppHits")) or []
        return [parse_legacy(h) for h in hits if isinstance(h, dict)]
    finally:
        if own:
            client.close()


DETAIL_URL = "https://api.grants.gov/v1/api/fetchOpportunity"
_TAGS = re.compile(r"<[^>]+>")


def _clean(html: str | None, n: int) -> str:
    return re.sub(r"\s+", " ", _TAGS.sub(" ", html or "")).strip()[:n]


def enrich(o: Opportunity, client: httpx.Client | None = None) -> Opportunity:
    """Fill description, eligibility and award sizes from the Grants.gov detail endpoint (no key needed)."""
    oid = o.url.rstrip("/").rsplit("/", 1)[-1]
    if not oid.isdigit():
        return o
    own = client is None
    client = client or httpx.Client(timeout=30.0)
    try:
        r = client.post(DETAIL_URL, json={"opportunityId": int(oid)})
        r.raise_for_status()
        syn = ((r.json().get("data") or {}).get("synopsis")) or {}
    finally:
        if own:
            client.close()
    o.description = _clean(syn.get("synopsisDesc"), 4000) or o.description
    o.eligibility = _clean(syn.get("applicantEligibilityDesc"), 1500) or o.eligibility
    o.amount_min = _num(syn.get("awardFloor")) if _num(syn.get("awardFloor")) else o.amount_min
    o.amount_max = _num(syn.get("awardCeiling")) if _num(syn.get("awardCeiling")) else o.amount_max
    o.summary = o.summary if "CFDA" not in o.summary else (o.description[:300] or o.summary)
    return o
