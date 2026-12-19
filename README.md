<div align="center">

<img src="docs/assets/banner.svg" alt="FundIQ — find the funding that fits you" width="100%">

# FundIQ

**Describe your lab and your researchers once. FundIQ finds the grants, fellowships and scholarships that fit — shows its work — and tells you what you're still missing.**

[![License: QAI-NC-26](https://img.shields.io/badge/license-QAI--NC--26-6d28d9.svg)](./LICENSE)
[![Free for research](https://img.shields.io/badge/free%20for-research%20%26%20education-0f9d6b.svg)](./LICENSE)
[![No AI training](https://img.shields.io/badge/AI%20training-prohibited-d1384f.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![Local-first](https://img.shields.io/badge/data-stays%20on%20your%20machine-4f46e5.svg)](#privacy-and-security)
[![Assistant: Thoth](https://img.shields.io/badge/assistant-Thoth-b45309.svg)](./docs/THOTH.md)

</div>

<p align="center">
  <img src="docs/assets/screenshot-matches.jpg" alt="FundIQ matches: fit score, verdict and a 'what you're missing' checklist" width="86%">
</p>

<p align="center"><b>⭐ If FundIQ saves you time, please <a href="https://github.com/The-QAI-Lab/FundIQ-Open">star this repo</a></b> — it helps other researchers find it.</p>

---

## Contents

1. [What FundIQ does](#what-fundiq-does)
2. [Quick start](#quick-start-pick-one) — running in about two minutes
3. [Run it locally, step by step](#run-it-locally-step-by-step) — macOS, Windows, Linux
4. [Your first ten minutes](#your-first-ten-minutes)
5. [Connect Thoth to your own LLM](#connect-thoth-to-your-own-llm)
6. [Add your statements, letters and papers](#add-your-statements-letters-and-papers)
7. [Strengthen discovery with API keys](#strengthen-discovery-with-api-keys) · [Find funding from your school (.edu)](#find-funding-from-your-school-edu)
8. [Run it for a whole lab (shared server)](#run-it-for-a-whole-lab-shared-server)
9. [Settings, data, backups and updates](#settings-data-backups-and-updates)
10. [Command reference](#command-reference) · [Troubleshooting](#troubleshooting)
11. [How matching works](#how-matching-works)
12. [Privacy and security](#privacy-and-security) · [Project layout](#project-layout) · [Contributing](#contributing) · [Roadmap](#roadmap) · [License](#license)

---

## What FundIQ does

Funding discovery is a tax on researchers: dozens of portals, unclear eligibility, requirements hidden in PDFs. FundIQ turns it into a loop:

| Step | What happens |
|---|---|
| **1 · Describe** | Build a **lab profile** (mission, research areas, methods, preferred funders, award size) and a **profile for each researcher** (career stage, field, citizenship, GPA, experience, the application materials you already have). **Upload** personal statements, essays, CVs and recommendation letters, or **link your preprints and journal articles**. They count toward your checklist and sharpen your fit score. |
| **2 · Discover** | One click pulls **live federal grants** (Grants.gov), merges a **curated catalog** of 33 long-running fellowships and scholarships, and — with a school email — finds **your own school's** funding pages. Add anything else by link, paste, CSV or JSON. |
| **3 · Decide** | Every opportunity gets a **fit score**, a **readiness %**, and a plain verdict: ✅ apply · 👍 worth preparing · 🎯 long shot · ⛔ likely ineligible. Open the card to see **what you're missing** (GPA, essay, letters, papers, registrations…) and how to close each gap. |
| **4 · Prepare** | **📅 Prep plan** counts back from the deadline with realistic lead times, tells you whether the deadline is feasible, offers outlines for essays and plans, and exports to your calendar. |
| **5 · Track** | Save opportunities and move them through Saved → Preparing → Submitted → Awarded. |

Plus **Thoth**, an assistant that runs on **your own** LLM (Ollama, vLLM, LM Studio, your own agent) — or works in a built-in, no-LLM mode. **No account, no cloud, no database server.** One install, one SQLite file.

<p align="center">
  <img src="docs/assets/screenshot-prep-plan.jpg" alt="Prep plan with dated tasks, feasibility and calendar export" width="62%">
  &nbsp;
  <img src="docs/assets/screenshot-thoth-settings.jpg" alt="Settings: connect Thoth to your own LLM" width="30%">
</p>

---

## Quick start (pick one)

> **Tested mostly on macOS.** FundIQ is developed and run day-to-day on macOS (Apple silicon). Linux should work the same way, and CI runs the tests on Linux. The Windows launcher (`run.bat`) and the Docker setup are written but have had little real-world testing, so if something breaks there, please [open an issue](https://github.com/The-QAI-Lab/FundIQ-Open/issues) with your OS and `fundiq version`.

> **Requires Python 3.10 or newer.** Not sure? Run `python3 --version` (macOS/Linux) or `py --version` (Windows). Don't have it? See the [step-by-step guide](#run-it-locally-step-by-step).

### A · One-command launcher (easiest)

```bash
git clone https://github.com/The-QAI-Lab/FundIQ-Open.git
cd FundIQ-Open
./run.sh --demo          # macOS / Linux  →  opens http://127.0.0.1:8787
```

On **Windows**, double-click `run.bat` (or run `run.bat --demo` in a terminal).

The first run creates a private virtual environment (about a minute). `--demo` loads a fictional lab so you can explore immediately; remove it any time in **Settings → Demo data**.

### B · pip

```bash
git clone https://github.com/The-QAI-Lab/FundIQ-Open.git
cd FundIQ-Open
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install .
fundiq demo                # optional: fictional demo data
fundiq serve --open        # → http://127.0.0.1:8787
```

### C · Docker

```bash
git clone https://github.com/The-QAI-Lab/FundIQ-Open.git
cd FundIQ-Open
cp .env.example .env       # then set FUNDIQ_ACCESS_TOKEN=<a long random string> in .env
docker compose up -d       # → http://127.0.0.1:8787  (enter the token when asked)
```

---

## Run it locally, step by step

New to this? Follow your operating system. Everything stays on your computer.

<details>
<summary><b>macOS</b></summary>

1. **Install Python 3.10+** — download it from [python.org/downloads](https://www.python.org/downloads/) (or `brew install python`).
2. **Open Terminal** (⌘-Space → "Terminal").
3. **Get FundIQ**
   ```bash
   git clone https://github.com/The-QAI-Lab/FundIQ-Open.git
   cd FundIQ-Open
   ```
   No git? Use **Code → Download ZIP** on the GitHub page, unzip it, and `cd` into the folder.
4. **Start it**
   ```bash
   ./run.sh --demo
   ```
   If macOS says permission denied: `chmod +x run.sh`, then try again.
5. Your browser opens at **http://127.0.0.1:8787**. Press **Ctrl+C** in Terminal to stop.
</details>

<details>
<summary><b>Windows</b></summary>

1. **Install Python 3.10+** from [python.org/downloads](https://www.python.org/downloads/). On the first installer screen, tick **"Add python.exe to PATH"**.
2. **Get FundIQ** — `git clone https://github.com/The-QAI-Lab/FundIQ-Open.git`, or **Code → Download ZIP** on GitHub, then unzip.
3. **Start it** — open the `FundIQ-Open` folder and double-click **`run.bat`** (or in PowerShell: `.\run.bat --demo`).
4. Your browser opens at **http://127.0.0.1:8787**. Close the black window (or press **Ctrl+C**) to stop.

If Windows SmartScreen warns about `run.bat`, choose *More info → Run anyway*, or use option B (pip) above.
</details>

<details>
<summary><b>Linux</b></summary>

1. **Install Python 3.10+, venv support and git**
   - Debian / Ubuntu / Mint: `sudo apt install python3 python3-venv git`
   - Fedora / RHEL: `sudo dnf install python3 git`
   - Arch: `sudo pacman -S python git`
2. **Get it and start it**
   ```bash
   git clone https://github.com/The-QAI-Lab/FundIQ-Open.git
   cd FundIQ-Open
   ./run.sh --demo
   ```
3. Open **http://127.0.0.1:8787** if your browser doesn't open by itself (headless servers: just browse to it from another machine via an SSH tunnel, `ssh -L 8787:127.0.0.1:8787 user@server`).

**Keep it running in the background (systemd).** After one `./run.sh`, install the ready-made user service from [`deploy/fundiq.service`](./deploy/fundiq.service):

```bash
mkdir -p ~/.config/systemd/user && cp deploy/fundiq.service ~/.config/systemd/user/
# edit the two paths inside if you cloned somewhere other than ~/FundIQ-Open
systemctl --user daemon-reload && systemctl --user enable --now fundiq
```

It restarts on failure, logs to `journalctl --user -u fundiq -f`, and survives logout with `loginctl enable-linger "$USER"`. Prefer containers? Use the Docker option above.
</details>

**What you should see:** a page titled *Your funding matches* with three tabs — **Matches**, **Profiles**, **Settings** — and, if you used `--demo`, ranked demo opportunities.

Running on a server instead? See [Run it for a whole lab](#run-it-for-a-whole-lab-shared-server).

---

## Your first ten minutes

1. **Look around with demo data** (`./run.sh --demo`, or press *Or try it with demo data* on the empty screen). Switch **Matching for** between the lab and each demo researcher, open a card's **What you're missing**, and press **📅 Prep plan**.
2. **Remove the demo** — *Settings → Demo data → Remove*.
3. **Build your lab profile** — *Profiles → Lab profile*: name, mission, research areas, keywords, preferred funders, typical award size. Tick the **materials you already have** (budget, preliminary data, SAM.gov registration…).
4. **Add researchers** — *Profiles → + Add researcher*: career stage, field, citizenship, GPA, publications, experience, and the materials you have (CV, transcripts, statements…). Add a **school email** (`you@school.edu`) to unlock your school's own funding. Then press **📎 Documents** to [add your statements, letters and papers](#add-your-statements-letters-and-papers).
5. **Find funding** — *Matches → ↻ Find new funding*. FundIQ queries Grants.gov with your research terms, loads the catalog, and checks your school's site.
6. **Decide** — read the verdicts. Open **What you're missing** to see exactly what each opportunity still needs from you.
7. **Prepare** — press **📅 Prep plan** on the ones you'll pursue. Use **✓ I have this** as you finish items; checklists and verdicts update everywhere.
8. **Track** — press **★ Save**, then move the status as you go.

> **Tip:** specific profiles give better matches. "Wearable sensors for sprint biomechanics" beats "engineering".

---

## Connect Thoth to your own LLM

Thoth works out of the box in a simple built-in mode. For tailored fit assessments, outlines and chat, connect **your own** model in **Settings → Thoth**. FundIQ ships no model and sends nothing to a cloud unless *you* point it there.

| You run… | Choose | Server address |
|---|---|---|
| [Ollama](https://ollama.com) | *Ollama* | `http://127.0.0.1:11434` (or `http://my-server:11434`) |
| vLLM, LM Studio, llama.cpp, TGI, LiteLLM | *OpenAI-compatible* | e.g. `http://127.0.0.1:1234/v1` |
| Your own agent | *Agent webhook* | e.g. `https://agents.lab.edu/thoth` |

Example with Ollama:

```bash
ollama pull llama3.2        # once
ollama serve                # leave it running
```

Then in FundIQ: *Provider* **Ollama** → *Model* `llama3.2` → **Save & test**. The webhook contract and troubleshooting: [docs/THOTH.md](./docs/THOTH.md).

---

## Add your statements, letters and papers

Press **📎 Documents** next to the lab or any researcher on the **Profiles** page.

| You can add | How | What it does |
|---|---|---|
| **Personal statement, essay, research statement, CV, writing sample, proposal draft** | Upload a PDF, DOCX, TXT or MD file (up to 10 MB) or paste the text | Counts as "you have it" in **What you're missing**, and its text adds evidence to your **fit score** |
| **Recommendation letters** | Upload or paste each one | Counted ("2 of 3 uploaded") but **never read** for matching: they're about you, and usually confidential |
| **Transcripts, test scores** | Upload | Counted for the checklist; the text isn't used for matching |
| **Preprints and journal articles** | Paste a link, then **Fetch details** (arXiv and DOI links only) or type the title and abstract | Counts toward *publications*, and the title and abstract feed your fit score |
| **Lab documents** | Budget, data management plan, preliminary data, letters of support, a lab preprint… | Fill the lab's checklist the same way |

Your match cards then say things like *"Your documents also point to: kinematics, wearable"*, and a requirement you have covered shows **From your uploaded documents**.

**Your files never leave your machine.** Text is extracted locally and stored in your own SQLite file (so your backups include them). FundIQ sends nothing anywhere, except one optional lookup to arXiv or Crossref for the link you type when you press **Fetch details**. Thoth never sees your documents unless you paste text into the chat yourself. Files are served back only as downloads, and uploads are limited to PDF, DOCX, TXT and MD.

---

## Strengthen discovery with API keys

Everything works without keys. Add them in **Settings → Data-source API keys** (or as environment variables) to improve results:

| Key | What it adds |
|---|---|
| `SIMPLER_GRANTS_API_KEY` | Simpler.Grants.gov search: award floors/ceilings, eligibility text, better ranking |
| `BRAVE_SEARCH_API_KEY` | `site:yourschool.edu` search results for school-funding discovery |
| Your own `MY_SOURCE_API_KEY` | Stored for connectors you add under `fundiq/sources/` |

Keys are stored owner-only in your local database and never shown again. Environment variables override saved ones.

---

## Find funding from your school (.edu)

Add a school email to a researcher or the lab profile. FundIQ uses **only the domain** (e.g. `school.edu`) to politely check your school's scholarship, fellowship and research-funding pages and shows what it finds first (🎓 **My school**). It re-checks weekly while FundIQ is running.

Some schools block automated access. If you see nothing, paste your school's funding page links into **Settings → School funding pages**, or add a Brave Search key. Details and limits: [docs/SOURCES.md](./docs/SOURCES.md).

---

## Run it for a whole lab (shared server)

By default FundIQ listens on `127.0.0.1` (your machine only). To share it with your lab:

```bash
export FUNDIQ_ACCESS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
fundiq serve --host 0.0.0.0 --port 8787
```

- FundIQ **refuses to start on a network address without an access token**. Users enter the token once in the browser.
- The token is a shared secret, not per-person logins. Put **TLS** in front (Caddy, nginx, Tailscale…) before exposing it beyond a trusted network.
- Docker (option C) gives a tidy, restartable setup. See [SECURITY.md](./SECURITY.md).

---

## Settings, data, backups and updates

| | |
|---|---|
| **Where is my data?** | One SQLite file: `~/.fundiq/fundiq.db` (macOS/Linux) or `C:\Users\<you>\.fundiq\fundiq.db` (Windows). Docker: the `fundiq-data` volume. |
| **Change the location** | `FUNDIQ_DATA_DIR=/path/to/folder` (or `FUNDIQ_DB=/path/file.db`). |
| **Back up** | Stop FundIQ and copy `fundiq.db`. It also holds your saved API keys, so keep the copy private. |
| **Reset everything** | Stop FundIQ and delete `fundiq.db`. |
| **Update** | `git pull`, delete the `.venv` folder, then `./run.sh` again (or `pip install .`). Your data is kept. |
| **Uninstall** | Delete the `FundIQ-Open` folder and `~/.fundiq`. |

Environment variables (all optional — see [`.env.example`](./.env.example)):

| Variable | Purpose |
|---|---|
| `FUNDIQ_DATA_DIR` · `FUNDIQ_DB` | Where the database lives |
| `FUNDIQ_ACCESS_TOKEN` | Required when listening beyond localhost |
| `SIMPLER_GRANTS_API_KEY` · `BRAVE_SEARCH_API_KEY` | Data-source keys |
| `THOTH_LLM_API_KEY` | Bearer token for your LLM server |
| `FUNDIQ_SCHEDULER=0` | Disable the weekly school refresh |
| `PORT` | Port used by `run.sh` (default 8787) |

---

## Command reference

| Command | What it does |
|---|---|
| `./run.sh [--demo]` · `run.bat` | Set up (first run) and start, opening your browser |
| `fundiq serve [--host H] [--port P] [--open]` | Start the web app |
| `fundiq demo [--remove]` | Load or remove fictional demo data (empty installs only) |
| `fundiq sync` | Refresh the opportunity library from the command line |
| `fundiq version` | Print the version |

Interactive API docs are at **http://127.0.0.1:8787/api/docs** while it runs; see also [docs/API.md](./docs/API.md).

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `FundIQ needs Python 3.10 or newer` | Install Python 3.10+ from [python.org](https://www.python.org/downloads/) and re-run. On Windows tick *Add to PATH*. |
| `./run.sh: Permission denied` | `chmod +x run.sh` |
| Port 8787 already in use | `PORT=9000 ./run.sh` or `fundiq serve --port 9000` |
| "Refusing to listen on a network interface without FUNDIQ_ACCESS_TOKEN" | Set a token (see [shared server](#run-it-for-a-whole-lab-shared-server)) or keep the default localhost address. |
| *Find new funding* returns few results | Add research areas and keywords to your profiles; consider a Simpler.Grants.gov key. |
| 🎓 **My school** is empty | The email must end in `.edu` / `.ac.xx`. Some schools block bots — paste your school's funding page links in *Settings → School funding pages*. |
| Thoth: "Could not reach your LLM" | The address must work from the machine running FundIQ. Test it with `curl <address>`; see [docs/THOTH.md](./docs/THOTH.md). |
| Cards say "No specific requirements found" | The listing text is thin; open the official page. A sync enriches many Grants.gov entries. |
| Old data looks stale | Press *↻ Find new funding*; expired opportunities are hidden automatically. |
| Something else | [Open an issue](https://github.com/The-QAI-Lab/FundIQ-Open/issues) with the output of `fundiq version` and your OS. |

---

## How matching works

Transparent and local — no hidden model. Every card shows:

- **Fit score (0–100)** — topic relevance (TF-IDF of your profile vs the listing) + eligibility (career stage, citizenship, institution) + preferences (funder, award size, actionable deadline).
- **Readiness %** — of the requirements FundIQ could identify, how many you already meet.
- **Verdict** — 70 % fit + 30 % readiness; hard eligibility failures override to *Likely ineligible*.
- **What you're missing** — ✓/✗/? per requirement, with a next step.

Heuristics can miss or misread things, so the checklist is a planning aid — **always confirm on the funder's page**. Details and limits: [docs/MATCHING.md](./docs/MATCHING.md) · data sources: [docs/SOURCES.md](./docs/SOURCES.md).

```mermaid
flowchart LR
  P["Lab + researcher profiles"] --> M["Matching + readiness<br/>(explainable, local)"]
  S1["Grants.gov / Simpler"] --> L[("Opportunity library<br/>SQLite")]
  S2["Bundled catalog"] --> L
  S3["Your school's .edu site"] --> L
  S4["Manual · CSV · JSON · paste"] --> L
  L --> M --> UI["Matches · Prep plan · Tracker"]
  R["NIH RePORTER"] -. insights .-> UI
  M -. optional .-> T["Thoth"] --> LLM["Your LLM / agent"]
```

---

## Privacy and security

- Everything lives in one local SQLite file, including any documents you upload. No telemetry, no accounts, no hidden network calls.
- The only outbound traffic: searches to sources you sync (Grants.gov, NIH RePORTER, your school's site) and requests to the LLM **you** configure.
- Your school email is never sent anywhere — only its domain is used.
- Listens on localhost by default; network binding requires an access token.
- API keys are masked, owner-only on disk and never returned by the API (this is not encryption at rest — use disk encryption).
- Thoth is read-only and treats scraped text as untrusted data.

Report vulnerabilities privately — see [SECURITY.md](./SECURITY.md).

---

## Project layout

```
run.sh · run.bat    one-command launchers
fundiq/
  matching.py       explainable fit scoring
  readiness.py      requirement extraction, gaps, verdict
  prep.py           dated prep plan, outlines, .ics export
  thoth.py          assistant prompts and outlines
  llm.py            bring-your-own-LLM transport
  store.py          profiles, library, tracker, settings, key vault
  documents.py      uploads, local text extraction, preprint links
  demo.py           fictional demo data
  scheduler.py      weekly school refresh
  sources/          grants_gov · reporter · edu · catalog · sync   ← add connectors here
  app.py · cli.py   HTTP API and command line
  static/           the whole UI (HTML, CSS, vanilla JS — no build step)
tests/              matching, readiness, prep, sources, API, security
docs/               MATCHING · SOURCES · THOTH · API · LICENSE-FAQ
```

## Contributing

Welcome — especially **new source connectors**, catalog corrections and tests. Start with [CONTRIBUTING.md](./CONTRIBUTING.md):

```bash
pip install -e ".[dev]" && pytest -q && ruff check .
```

## Roadmap

- [ ] More connectors: NSF awards, CORDIS (EU), foundation RSS feeds
- [ ] Smarter school discovery (sitemaps, PDF scholarship lists)
- [ ] Optional local embeddings for semantic matching (still offline)
- [ ] Lab-wide shared mode with per-person logins
- [ ] Tailored essay feedback from Thoth

## License

FundIQ is released under **QAI-NC-26** (QAI Lab Non-Commercial, No-AI-Extraction License).

- ✅ Free for researchers, students, universities, non-profits and public labs — use, modify, share.
- 🚫 No selling, paid hosting/SaaS, bundling into paid products, or for-profit business use.
- 🚫 No training, tuning, distilling or cloning AI models with the source or outputs; no using AI to reverse-engineer or reimplement it.
- 📬 Need commercial rights? Open a *Commercial licensing* issue.

This is a **source-available** license, not an OSI "open source" license. Plain-English guide: [docs/LICENSE-FAQ.md](./docs/LICENSE-FAQ.md).

<div align="center"><sub>Powered by FundIQ · assistant Thoth · © 2026 QAI Lab</sub></div>
