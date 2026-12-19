# HTTP API

Interactive docs at `/api/docs` while the server runs. If `FUNDIQ_ACCESS_TOKEN` is set, send `X-FundIQ-Token: <token>` (or `Authorization: Bearer <token>`) on every `/api` call except `/api/health`.

| Method | Path | Purpose |
|---|---|---|
| GET/PUT | `/api/lab` | Lab profile |
| GET/POST | `/api/researchers` | List / add researchers |
| PUT/DELETE | `/api/researchers/{id}` | Edit / remove |
| GET | `/api/opportunities?kind=&q=` | Browse the library |
| POST | `/api/opportunities` | Add one |
| POST | `/api/opportunities/import` | Bulk import (JSON array or CSV body) |
| POST | `/api/opportunities/extract` | `{text, url}` → structured opportunity (uses Thoth if connected) |
| POST | `/api/sync` | Refresh from catalog + Grants.gov |
| GET | `/api/matches?profile=lab\|r:<id>&kind=&limit=&min_score=` | Ranked, explained matches |
| GET/PUT/DELETE | `/api/tracker`, `/api/tracker/{id}` | Saved opportunities and status |
| GET/PUT | `/api/settings/llm` · POST `/api/settings/llm/test` | Thoth connection |
| GET/PUT/DELETE | `/api/settings/keys` | Data-source API keys (values never returned) |
| GET | `/api/prep/{id}?profile=` · `/api/prep/{id}/calendar.ics` | Dated prep plan; calendar export |
| POST | `/api/prep/{id}/done` · `/api/prep/{id}/outline` | Mark a material done; outline a missing document |
| POST | `/api/thoth/chat` · GET `/api/thoth/explain/{id}` | Assistant |

CSV import columns: `title` (required), `funder`, `kind`, `deadline` (YYYY-MM-DD), `url`, `summary`, `description`, `eligibility`, and `fields` / `career_stages` / `citizenship` as `;`-separated lists.
