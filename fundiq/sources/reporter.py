"""NIH RePORTER connector (https://api.reporter.nih.gov).

RePORTER lists *awarded* NIH projects, not open calls. FundIQ uses it for intelligence — "who funds work like
mine, through which institute and mechanism, and at what size?" — so you can aim at the right program.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

import httpx

URL = "https://api.reporter.nih.gov/v2/projects/search"
FIELDS = ["ProjectTitle", "ProjectNum", "Organization", "AgencyIcAdmin", "AwardAmount", "FiscalYear",
          "ProjectDetailUrl", "ActivityCode", "PrincipalInvestigators", "ProjectStartDate"]


def search(query: str, limit: int = 25, years: list[int] | None = None, client: httpx.Client | None = None) -> list[dict]:
    year = date.today().year
    years = years or [year, year - 1, year - 2]
    own = client is None
    client = client or httpx.Client(timeout=30.0)
    try:
        r = client.post(URL, json={
            "criteria": {"advanced_text_search": {"operator": "and", "search_field": "projecttitle,terms", "search_text": query[:200]},
                         "fiscal_years": years},
            "include_fields": FIELDS, "limit": min(limit, 50), "sort_field": "project_start_date", "sort_order": "desc"})
        r.raise_for_status()
        return [x for x in (r.json().get("results") or []) if isinstance(x, dict)]
    finally:
        if own:
            client.close()


def summarize(projects: list[dict]) -> dict:
    """Aggregate raw projects into funding intelligence."""
    ics, codes, amounts = Counter(), Counter(), []
    examples = []
    for p in projects:
        ic = (p.get("agency_ic_admin") or {}).get("abbreviation") or ""
        if ic:
            ics[(ic, (p.get("agency_ic_admin") or {}).get("name") or "")] += 1
        if p.get("activity_code"):
            codes[p["activity_code"]] += 1
        if isinstance(p.get("award_amount"), (int, float)):
            amounts.append(p["award_amount"])
        num = p.get("project_num") or ""
        examples.append({
            "title": p.get("project_title") or "", "org": (p.get("organization") or {}).get("org_name", ""),
            "institute": ic, "mechanism": p.get("activity_code") or "", "amount": p.get("award_amount"),
            "year": p.get("fiscal_year"), "url": p.get("project_detail_url") or (f"https://reporter.nih.gov/project-details/{num}" if num else ""),
        })
    amounts.sort()
    return {
        "total": len(projects),
        "institutes": [{"abbr": a, "name": n, "projects": c} for (a, n), c in ics.most_common(5)],
        "mechanisms": [{"code": k, "projects": c} for k, c in codes.most_common(5)],
        "median_award": amounts[len(amounts) // 2] if amounts else None,
        "examples": examples[:6],
    }
