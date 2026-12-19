# How matching works

FundIQ's matcher is deliberately **transparent and local**. There is no hidden model; every score comes with the reasons behind it.

## Score (0–100)

| Component | Weight | What it measures |
|---|---|---|
| **Topical relevance** | up to 60 | TF-IDF cosine similarity between your profile text and the opportunity text. Rare shared terms count more (IDF is computed over your own library). Titles and field tags are up-weighted over boilerplate. |
| **Eligibility fit** | up to 25 | Career stage, citizenship, institution flags, optional self-identified background, kind of award. Clear mismatches *subtract* and raise a caution. |
| **Preferences** | up to 15 | Preferred funders, award size inside your typical range, and an "actionable window" bonus for deadlines within 120 days. |

Expired opportunities are removed. Scores are clamped to 0–100.

## Should I apply? Fit, readiness and the verdict

Every card shows two numbers and a verdict.

| | Meaning |
|---|---|
| **Fit** (the ring) | Topic + eligibility match, 0–100, as above. |
| **Readiness** | Of the requirements FundIQ could identify, the share you already meet. |
| **Verdict** | ✅ Strong match — apply · 👍 Promising — worth preparing · 🎯 Long shot · Low fit · ⛔ Likely ineligible |

Verdict = 70 % fit + 30 % readiness. Hard eligibility failures (career stage, citizenship, a stated GPA floor) override everything with **Likely ineligible**. If a listing states no requirements, FundIQ only says "apply" at very high fit, and tells you to check the official page. When a deadline is under 3 weeks away and two or more items are missing, it says so.

### "What you're missing"

Open any card's checklist to see each requirement as ✓ met, ✗ missing or ? unknown, with a concrete next step (e.g. "Ask recommenders early (4–6 weeks)"). Requirements come from curated entries in the catalog (e.g. GRFP, Fulbright, Goldwater) or are extracted from the listing text: minimum GPA, essays/personal statements, research plans, recommendation letters (and how many), transcripts, CV, test scores, publications, work/research experience, leadership, community service, financial need — and, for labs, SAM.gov/UEI registration, preliminary data, budget, data-management plan, IRB, letters of support, institutional sign-off and cost share.

Whether you meet them comes from your profile: GPA, publications, years of experience, experience tags and the **materials you already have**. Fill those in under **Profiles** (researcher or lab) and the checklist updates. Extraction is heuristic and can miss or misread items — the checklist is a planning aid, not the funder's rules.

## Whose profile?

- **Whole lab** — lab mission, areas, keywords and methods, plus the interests of every researcher (grants are the natural fit; fellowships and scholarships are flagged as "funds individuals").
- **One researcher** — their interests, field and bio, with career stage and citizenship checked against each program's rules.

## Reading a card

`✓` lines are *reasons* (shared terms, eligibility satisfied, preferred funder). `!` lines are *cautions* (stage or citizenship mismatch, missing profile info). Cautions are not verdicts — **always confirm on the official page**; catalog entries are flagged `verify details at source`.

## Limits (honest)

- Grants.gov's keyless search returns titles, numbers and dates but little prose, so relevance leans on titles. A free Simpler.Grants.gov key adds summaries and award sizes and noticeably improves ranking.
- Eligibility inference from free text is heuristic. Structured fields (career stage, citizenship) are only as good as the source data.
- Scores rank, they don't predict your chance of winning.

## Extending

Scoring lives in `fundiq/matching.py` (`match_lab`, `match_researcher`) and is covered by `tests/test_matching.py`. Add a connector by returning `Opportunity` objects from a function in `fundiq/sources/` and calling it from `sources/sync.py`.
