<div align="center">

<img src="docs/assets/banner.svg" alt="FundIQ — find the funding that fits you" width="100%">

# FundIQ

**Describe your lab and your researchers once. FundIQ finds the grants, fellowships and scholarships that fit — and shows its work.**

[![License: QAI-NC-26](https://img.shields.io/badge/license-QAI--NC--26-6d28d9.svg)](./LICENSE)
[![Free for research](https://img.shields.io/badge/free%20for-research%20%26%20education-0f9d6b.svg)](./LICENSE)
[![No AI training](https://img.shields.io/badge/AI%20training-prohibited-d1384f.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![Runs offline-first](https://img.shields.io/badge/data-stays%20on%20your%20machine-4f46e5.svg)](#privacy-by-design)
[![Assistant: Thoth](https://img.shields.io/badge/assistant-Thoth-b45309.svg)](./docs/THOTH.md)

</div>

---

## Why FundIQ

Funding discovery is a tax on researchers: dozens of portals, unclear eligibility, deadlines that hide in PDFs. FundIQ turns it into three steps.

| | |
|---|---|
| **1. Build your profiles** | A **lab profile** (mission, research areas, methods, preferred funders, typical award size) plus a **researcher profile** for each person (career stage, field, citizenship, interests). |
| **2. Find funding** | One click pulls live federal grants from Grants.gov and merges them with a curated catalog of long-running fellowships and scholarships. Add anything else by link, paste, CSV or JSON. |
| **3. Get ranked, explained matches** | Every opportunity gets a 0–100 score *with reasons and cautions* — "topic overlap: biomechanics, sensors", "citizenship requirement satisfied", "career stage may not qualify". Save, track, and ask **Thoth** for a fit assessment. |

No account, no cloud, no database server. One `pip install`, one SQLite file.

## Quick start

```bash
git clone https://github.com/The-QAI-Lab/FundIQ-Open.git
cd FundIQ-Open
python -m venv .venv && source .venv/bin/activate
pip install -e .
fundiq serve            # → http://127.0.0.1:8787
```

Then in the browser: **Profiles** → fill in your lab → add yourself → **Matches** → **Find new funding**.

Prefer containers? `cp .env.example .env`, set `FUNDIQ_ACCESS_TOKEN`, then `docker compose up -d`.

## Features

- **Lab + researcher profiles** drive everything. Match for the *whole lab* (grants) or for *one researcher* (fellowships, scholarships, early-career awards).
- **"Should I apply?" in one glance** — each opportunity gets a fit score, a readiness %, a verdict, and a **"What you're missing"** checklist (GPA, essay, letters, papers, experience, registrations…) with the next step to close each gap. [How →](./docs/MATCHING.md)
- **📅 Prep plan** — a dated checklist counting back from the deadline, with lead times, a "is this feasible?" verdict, Thoth outlines for essays and plans, and `.ics` calendar export.
- **Explainable matching** — transparent TF-IDF relevance + eligibility (career stage, citizenship, institution type) + preferences. No black box, no embeddings download. [How it works →](./docs/MATCHING.md)
- **Grants, fellowships, scholarships** in one library: live Grants.gov search (auto-enriched with full synopsis, eligibility and award sizes), a bundled catalog of 33 long-running programs, manual add, CSV/JSON import.
- **🎓 Your school's own funding.** Add a `.edu` (or `.ac.xx`) email to a profile and FundIQ finds scholarships, fellowships and internal grants on *your school's* site and shows them first, refreshing weekly while FundIQ runs — only the domain is used. [How →](./docs/SOURCES.md)
- **📊 Who funds this? (NIH RePORTER)** See which institutes and mechanisms fund work like yours, and at what size, so you aim at the right program.
- **Thoth**, your funding assistant, connects to **your own LLM** — Ollama, vLLM, LM Studio, llama.cpp, LiteLLM, or your own agent over a webhook. FundIQ ships no model and phones no cloud. [Connect Thoth →](./docs/THOTH.md)
- **Data-source API keys** in Settings (or environment variables) to strengthen discovery — e.g. a Simpler.Grants.gov key adds award sizes and richer text. Keys are stored owner-only and never shown again.
- **Tracker** — Saved → Preparing → Submitted → Awarded / Declined / Passed.
- **Simple by design** — three tabs (Matches, Profiles, Settings) and one assistant drawer.
- **Hardened defaults** — binds to localhost, refuses network binding without an access token, all web text rendered as plain text, assistant treats scraped text as untrusted data.

## How the pieces fit

```mermaid
flowchart LR
  P["Lab + researcher profiles"] --> M["Matching engine<br/>(explainable, local)"]
  S1["Grants.gov / Simpler"] --> L[("Opportunity library<br/>SQLite")]
  S4["Your school's .edu site"] --> L
  R["NIH RePORTER"] -. insights .-> UI
  S2["Bundled catalog"] --> L
  S3["Manual · CSV · JSON · paste"] --> L
  L --> M --> UI["Matches · Tracker"]
  M -. optional .-> T["Thoth"]
  T --> LLM["Your LLM / agent<br/>Ollama · vLLM · webhook"]
```

## Thoth + your own LLM

In **Settings → Thoth**, choose a provider and enter your server's address:

| Provider | Talks to | Example address |
|---|---|---|
| Ollama | `/api/chat` | `http://my-server:11434` |
| OpenAI-compatible | `/v1/chat/completions` (vLLM, LM Studio, llama.cpp, TGI, LiteLLM) | `http://gpu-box:8000/v1` |
| Agent webhook | `POST {messages, model}` → `{text}` | `https://agents.lab.edu/thoth` |
| Off | built-in heuristic explanations | — |

Thoth is **read-only**: it sees your profiles and the opportunity you ask about, and answers. It has no tools and cannot change your data. Without an LLM, FundIQ still works fully — you simply get the built-in explanations.

## Strengthen it with API keys

| Key | What it unlocks |
|---|---|
| `SIMPLER_GRANTS_API_KEY` | Simpler.Grants.gov search: award floors/ceilings, eligibility text, better ranking |
| `BRAVE_SEARCH_API_KEY` | Adds `site:yourschool.edu` search results to school-funding discovery |
| *Your own* `MY_SOURCE_API_KEY` | Stored for custom connectors you add under `fundiq/sources/` |

Set them in **Settings → Data-source API keys** or as environment variables (environment wins).

## Privacy by design

- Everything lives in one SQLite file under `~/.fundiq` (override with `FUNDIQ_DATA_DIR`).
- Nothing leaves your machine except searches to the sources you sync and requests to the LLM *you* configure.
- Self-identified background fields are optional and used only to surface programs you may qualify for.
- Exposed beyond localhost? Set `FUNDIQ_ACCESS_TOKEN` and put TLS in front. See [SECURITY.md](./SECURITY.md).

## Project layout

```
fundiq/
  matching.py      explainable scoring (TF-IDF + eligibility + preferences)
  thoth.py         assistant prompts, fit assessments, opportunity extraction
  llm.py           bring-your-own-LLM transport (Ollama / OpenAI-compatible / webhook)
  store.py         profiles, library, tracker, settings, API-key vault
  sources/         grants_gov.py · reporter.py · edu.py · catalog.py · sync.py   ← add connectors here
  app.py           FastAPI routes + security middleware
  static/          the entire UI (HTML, CSS, vanilla JS — no build step)
  data/catalog.json
tests/             matching, API, LLM transport (mocked), security
docs/              MATCHING · SOURCES · THOTH · API · LICENSE-FAQ
```

## Roadmap

- [ ] More connectors: NSF awards, CORDIS (EU), foundation RSS feeds
- [ ] Smarter school discovery (sitemaps, PDF scholarship lists)
- [ ] Optional local embeddings for semantic matching (still offline)
- [ ] Lab-wide shared server mode with per-person logins
- [ ] Application checklist generator (eligibility → required documents)

Ideas and sources welcome via issues.

## License — free for research, not for sale, not for AI extraction

FundIQ is released under **QAI-NC-26** (QAI Lab Non-Commercial, No-AI-Extraction License).

- ✅ Free for researchers, students, universities, non-profits and public labs — use, modify, share.
- 🚫 No selling, no paid hosting/SaaS, no bundling into paid products, no for-profit business use.
- 🚫 No training, tuning, distilling or cloning AI models with the source or outputs, and no using AI to reverse-engineer or reimplement it.
- 📬 Need commercial rights? Open a *Commercial licensing* issue.

This is a **source-available** license, not an OSI "open source" license. Plain-English guide: [docs/LICENSE-FAQ.md](./docs/LICENSE-FAQ.md). Contributions are welcome under [LICENSE §7](./LICENSE) — see [CONTRIBUTING.md](./CONTRIBUTING.md).

<div align="center"><sub>Powered by FundIQ · assistant Thoth · © 2026 QAI Lab</sub></div>
