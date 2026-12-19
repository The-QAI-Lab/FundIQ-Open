# Data sources

| Source | Kind | Key needed? | What you get |
|---|---|---|---|
| **Grants.gov** | Open federal grant calls | No | Title, agency, close date. On sync, the first 30 new hits are *enriched* from the detail endpoint with the full synopsis, eligibility text and award sizes. |
| **Simpler.Grants.gov** | Open federal grant calls | Optional `SIMPLER_GRANTS_API_KEY` | Faster search, award floors/ceilings, richer text. |
| **NIH RePORTER** | Awarded NIH projects (intelligence, not open calls) | No | "📊 Who funds this?" — top institutes, common mechanisms (R01, R21, F31…), median award, example funded projects for your research terms. |
| **Your school's .edu site** | Scholarships, fellowships, internal grants | Optional `BRAVE_SEARCH_API_KEY` | Pages from your own school, shown first when your profile has a school email. |
| **Bundled catalog** | 33 long-running fellowships/scholarships | No | Official links, eligibility basics — always *verify at source*. |
| **Manual / CSV / JSON / paste** | Anything | No | Paste a page and let Thoth fill in the fields. |

## School funding (.edu) — how it works

1. Add a school email (`you@school.edu`) to a **researcher** or the **lab** profile. Only the **domain** is used; the address is never sent anywhere.
2. FundIQ probes well-known funding paths and common subdomains (`financialaid.`, `scholarships.`, `gradschool.`, `research.`…) on that domain, follows on-site links about scholarships, fellowships, grants and awards one level deep, and turns relevant pages into opportunities (title, summary, eligibility sentences, deadline, career stage).
3. Opportunities from your school are shown first (🎓 **My school** tab) and are **only visible to profiles with that school's domain** — another school's internal funding is never ranked for you.
4. Supports `.edu`, `.edu.xx` and `.ac.xx` domains.

**Weekly refresh.** While FundIQ is running, a built-in scheduler re-crawls each profile's school every 7 days (checked hourly, one school at a time). Toggle it in **Settings → School funding pages** or disable it with `FUNDIQ_SCHEDULER=0`. It only runs while the server is up, and a failed or blocked refresh is recorded and retried the following week rather than hammering the site.

**Be a good citizen.** The crawler identifies itself, honours `robots.txt`, rate-limits (≈0.4 s/request), caps total requests, stays on the derived domain, refuses private/internal addresses, and does not try to get around blocks.

**Limits.** Some schools block automated access (e.g. return 403 to any non-browser client) and many scholarship databases sit behind logins or JavaScript. Then FundIQ finds little or nothing. Two fixes:
- **Settings → School funding pages:** paste your school's scholarship/fellowship/funding links; they become crawl starting points.
- **Brave Search key:** adds `site:yourschool.edu` search results as starting points.

Results are pointers extracted heuristically, so check each one on the school's page. Private, login-only portals (e.g. an internal scholarship system) can't be read.

## Adding a connector

Write a function in `fundiq/sources/` that returns `Opportunity` objects (set `source`, `url`, and `verify=True` for anything scraped), read keys with `store.get_api_key("NAME")`, honour the source's terms, and call it from `sources/sync.py` with a mocked-network test.
