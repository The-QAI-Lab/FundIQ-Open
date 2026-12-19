# Changelog

## 0.6.0 — Documents & links
- New **📎 Documents** on the lab and every researcher: upload PDF/DOCX/TXT/MD or paste personal statements, essays, research statements, CVs, writing samples, transcripts and recommendation letters; add links to preprints and journal articles (arXiv / DOI "Fetch details")
- Documents count in "what you're missing" (letters are counted, e.g. "2 of 3 uploaded"), links count as publications, and statement/CV/publication text is blended into the fit score at a low weight; reasons show "Your documents also point to…"
- Recommendation-letter text is never read for matching; lab-level matching uses members' publications only
- Everything is stored locally; PDF text via `pypdf` (new dependency). Demo data includes sample documents
- 12 new tests

## 0.5.5
- Mobile: fixed the header overflowing on phones (the page was 554 px wide on every phone, cutting off the Thoth button). Phone layout now stacks the logo and buttons over full-width tabs; the profile dropdown shrinks to fit; dialogs, the Thoth drawer and toasts fit small screens. Verified at 320, 375, 390, 430 and 768 px on every page

## 0.5.4
- Fix: the Settings page could load blank (and other pages error) when several requests arrived at once; the database now uses one connection per thread (regression test added)
- Fix: "Who funds this?" showed `[object HTMLDivElement]` instead of example projects, and dropped the median-award line

## 0.5.3
- Linux: friendlier error when `python3-venv` is missing, a ready-made systemd user service (`deploy/fundiq.service`), distro-specific install steps, and a CI job that smoke-tests `run.sh` on Ubuntu
- README: "star this repo" note

## 0.5.2
- README: states that FundIQ has mainly been run on macOS; Windows and Docker paths are lightly tested

## 0.5.1
- Light/dark mode switch in the header (☀️/🌙). Follows your system by default; your choice is remembered on this device

## 0.5.0 — Ready to share
- Demo mode (`fundiq demo`, `./run.sh --demo`, one-click on the empty screen) with fictional data; removable in Settings
- One-command launchers `run.sh` / `run.bat`; `fundiq serve --open`
- README rewritten: per-OS local setup, first-ten-minutes tour, Thoth/LLM, keys, shared-server, data & backups, troubleshooting; screenshots

## 0.4.0 — Prep plan
- Dated prep plan per opportunity, scheduled backwards from the deadline with lead times and feasibility flags
- Thoth outlines for statements, research plans, budgets, DMPs and recommender requests (templates offline; tailored with your LLM)
- "I have this" updates your profile; `.ics` calendar export

## 0.3.0 — Should I apply?
- Verdict (apply / promising / long shot / low / ineligible) and readiness % on every match
- "What you're missing" checklist with next steps; requirement extraction + curated requirements for flagship programs
- Profile fields: GPA, publications, experience, materials you already have (researcher and lab)
- Thoth assessments now prioritise closing gaps

## 0.2.0 — Schools and NIH insight
- NIH RePORTER connector: "Who funds this?" institutes, mechanisms and award sizes
- Grants.gov detail enrichment (synopsis, eligibility, award sizes) — no key needed
- School (.edu / .ac.xx) funding discovery from a profile email domain; school-only visibility and ranking boost
- Settings: school funding page URLs, Brave Search key
- Weekly background refresh of each profile's school funding pages (toggle in Settings, `FUNDIQ_SCHEDULER=0` to disable)

## 0.1.0 — Initial public edition
- Lab and researcher profiles
- Explainable matching for grants, fellowships and scholarships
- Grants.gov (keyless) and Simpler.Grants.gov (API key) connectors; 33-entry curated catalog; CSV/JSON/paste import
- Thoth assistant with bring-your-own LLM (Ollama, OpenAI-compatible, agent webhook)
- API-key vault, tracker, access-token gate, QAI-NC-26 license
