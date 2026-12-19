"""Readiness: "what am I missing to be a perfect match?"

Two numbers answer "should I apply?":
  * Fit        — how well your profile matches the opportunity's topic and eligibility (matching.py).
  * Readiness  — of the requirements we could identify, how many you already meet.
Requirements come from the opportunity's explicit `requirements` (curated entries) or are extracted from its text
(GPA minimums, essays, letters, publications, experience, registrations…). Extraction is heuristic: treat it as a
checklist to verify on the official page, never as a guarantee.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .schemas import LabProfile, Opportunity, ResearcherProfile

LAB_KEYS = {"sam_registration", "preliminary_data", "budget", "letters_of_support", "data_management_plan",
            "irb_approval", "institutional_signoff", "cost_share", "publications"}

# key -> (label, advice when missing, regex over opportunity text)
SPEC: dict[str, tuple[str, str, str]] = {
    "personal_statement": ("Personal statement / essay", "Draft a 1–2 page statement: motivation, impact, fit. Ask Thoth to outline it.",
                           r"personal statement|statement of purpose|\bessays?\b|personal essay|background statement"),
    "research_statement": ("Research plan / statement", "Write a concise research plan: question, approach, timeline, outcomes.",
                           r"research (?:plan|statement|proposal)|statement of research|project description|project narrative"),
    "recommendation_letters": ("Recommendation letters", "Ask recommenders early (4–6 weeks) and share your CV and the program page.",
                               r"recommendation|reference letters?|letters? of (?:reference|recommendation)|references?\b"),
    "transcripts": ("Transcripts", "Request official/unofficial transcripts from your registrar.", r"transcripts?"),
    "cv": ("CV / résumé", "Prepare a 1–2 page CV tailored to this program.", r"\bcv\b|curriculum vitae|r[ée]sum[ée]"),
    "test_scores": ("Test scores (GRE/TOEFL/IELTS…)", "Check score requirements and register early.", r"\bgre\b|toefl|ielts|test scores?"),
    "writing_sample": ("Writing sample", "Choose a polished 5–10 page sample related to the topic.", r"writing sample"),
    "portfolio": ("Portfolio", "Assemble 3–5 strongest pieces with short context notes.", r"portfolio"),
    "proposal_draft": ("Proposal / project plan", "Outline aims, methods, timeline and outcomes before you start writing.",
                       r"\bproposal\b|project plan"),
    "publications": ("Publications / track record", "List papers, preprints, posters or talks; a short preprint can help.",
                     r"publications?|peer[- ]reviewed|track record|manuscripts?"),
    "work_experience": ("Work / professional experience", "Add relevant jobs, internships or projects; quantify results.",
                        r"(?:work|professional|relevant) experience|years of experience|internship"),
    "research_experience": ("Research experience", "Join a lab, project or REU; even one semester counts.", r"research experience|prior research"),
    "leadership": ("Leadership", "Document roles you led (clubs, teams, projects) and the outcome.", r"leadership|leader\b"),
    "community_service": ("Community service", "Log volunteer work with dates, hours and impact.", r"community service|volunteer|service to"),
    "financial_need": ("Demonstrated financial need", "Complete the FAFSA/financial documents if required.", r"financial need|need-based"),
    # lab side
    "sam_registration": ("SAM.gov / UEI registration", "Register your institution at SAM.gov (takes weeks) — start now.", r"sam\.gov|\buei\b|system for award management|grants\.gov regist"),
    "preliminary_data": ("Preliminary data", "Collect a pilot result or feasibility figure to include.", r"preliminary (?:data|results)|pilot (?:data|study)|feasibility"),
    "budget": ("Budget & justification", "Draft a line-item budget with your sponsored-programs office.", r"\bbudget\b|cost proposal"),
    "letters_of_support": ("Letters of support / collaborators", "Request letters from partners or collaborators.", r"letters? of (?:support|commitment)|collaborat"),
    "data_management_plan": ("Data management plan", "Write a 1-page plan: data types, storage, sharing, retention.", r"data management plan|data sharing plan"),
    "irb_approval": ("IRB / ethics approval", "Start IRB submission; approval can take weeks.", r"\birb\b|human subjects|ethics (?:approval|review)"),
    "institutional_signoff": ("Institutional sign-off", "Route through your sponsored-programs office early.", r"institutional (?:approval|endorsement)|authorized organization|sponsored programs|nomination"),
    "cost_share": ("Cost share / matching funds", "Identify matching funds or in-kind contributions.", r"cost[- ]shar|matching (?:funds|contribution)"),
}
_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "1": 1, "2": 2, "3": 3, "4": 4}
_GPA = re.compile(r"(?:minimum|min\.?|at least)?\s*(?:cumulative\s+)?gpa(?:\s+of|\s+at least|\s+of at least|\s*[:≥>=]+)?\s*(\d(?:\.\d{1,2}))|(\d\.\d{1,2})\s+(?:minimum\s+)?(?:cumulative\s+)?gpa", re.IGNORECASE)


@dataclass
class Req:
    key: str
    label: str
    status: str  # met | missing | unknown
    detail: str = ""
    advice: str = ""
    blocking: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def extract(o: Opportunity) -> list[dict]:
    """[{key, value?}] — explicit if curated, else pulled from the text."""
    if o.requirements:
        return [dict(r) for r in o.requirements]
    text = f"{o.title} {o.summary} {o.description} {o.eligibility}".lower()
    found: list[dict] = []
    for key, (_, _, rx) in SPEC.items():
        if re.search(rx, text):
            item: dict = {"key": key}
            if key == "recommendation_letters":
                m = re.search(r"(one|two|three|four|[1-4])\s+(?:\w+\s+){0,2}(?:letters?|recommendations?|references?)", text)
                if m:
                    item["value"] = _NUM[m.group(1)]
            if key == "work_experience":
                m = re.search(r"(\d+)\+?\s+years?", text)
                if m:
                    item["value"] = float(m.group(1))
            found.append(item)
    g = _GPA.search(text)
    if g:
        found.append({"key": "gpa", "value": float(g.group(1) or g.group(2))})
    return found


def _eval_researcher(item: dict, r: ResearcherProfile) -> Req | None:
    k = item["key"]
    if k in LAB_KEYS - {"publications"}:
        return None
    mats, exp = set(r.materials_ready), set(r.experience)
    docs = r.doc_counts
    pubs = max(r.publications, docs.get("publication", 0))
    if k == "gpa":
        need = float(item["value"])
        if r.gpa is None:
            return Req(k, f"GPA ≥ {need}", "unknown", "Not in your profile", "Add your GPA to your profile.", True)
        ok = r.gpa >= need
        return Req(k, f"GPA ≥ {need}", "met" if ok else "missing", f"Yours: {r.gpa}", "" if ok else
                   "Below the stated minimum — confirm whether it's strict; consider programs without a floor.", True)
    label, advice, _ = SPEC[k]
    if k == "recommendation_letters":
        need = int(item.get("value") or 1)
        have_n = docs.get(k, 0)
        ticked = k in mats
        if ticked or have_n >= need:
            detail = f"{have_n} uploaded" if have_n and not ticked else (f"{need} required" if item.get("value") else "")
            return Req(k, label, "met", detail)
        detail = f"{have_n} of {need} uploaded" if have_n else (f"{need} required" if item.get("value") else "")
        return Req(k, label, "missing", detail, advice)
    if k in ("personal_statement", "research_statement", "transcripts", "cv", "test_scores",
             "writing_sample", "portfolio", "proposal_draft"):
        from_docs = docs.get(k, 0) > 0
        have = k in mats or from_docs
        detail = "From your uploaded documents" if from_docs and k not in mats else (f"{item['value']} required" if item.get("value") else "")
        return Req(k, label, "met" if have else "missing", detail, "" if have else advice)
    if k == "publications":
        need = int(item.get("value") or 1)
        have = pubs >= need
        return Req(k, label, "met" if have else "missing", f"You have {pubs}", "" if have else advice)
    if k == "work_experience":
        need = float(item.get("value") or 1)
        have = r.years_experience >= need or "work_experience" in exp or "internship" in exp
        return Req(k, label, "met" if have else "missing", f"≥ {need:g} yr" if item.get("value") else "", "" if have else advice)
    if k == "research_experience":
        have = "research_experience" in exp or pubs > 0
        return Req(k, label, "met" if have else "missing", "", "" if have else advice)
    if k in ("leadership", "community_service"):
        have = k in exp
        return Req(k, label, "met" if have else "missing", "", "" if have else advice)
    if k == "financial_need":
        have = any("financial need" in s.lower() for s in r.self_identified)
        return Req(k, label, "met" if have else "unknown", "", "" if have else "Add 'financial need' to Background if it applies.")
    return None


def _eval_lab(item: dict, lab: LabProfile) -> Req | None:
    k = item["key"]
    if k not in LAB_KEYS:
        return None
    label, advice, _ = SPEC[k]
    if k == "publications":
        n = max(lab.publications, lab.doc_counts.get("publication", 0))
        have = n > 0
        return Req(k, label, "met" if have else "missing", f"Lab has {n}", "" if have else advice)
    from_docs = lab.doc_counts.get(k, 0) > 0
    have = k in set(lab.materials_ready) or from_docs
    return Req(k, label, "met" if have else "missing", "", "" if have else advice)


def _eligibility_reqs_researcher(o: Opportunity, r: ResearcherProfile) -> list[Req]:
    out = []
    if o.career_stages and "any" not in o.career_stages:
        ok = r.career_stage in o.career_stages
        out.append(Req("career_stage", "Career stage: " + ", ".join(s.replace("_", " ") for s in o.career_stages),
                       "met" if ok else "missing", f"You: {r.career_stage.replace('_', ' ')}", "" if ok else
                       "Not open to your current stage — look for the equivalent program for your stage.", True))
    if o.citizenship:
        mine = {c.lower() for c in r.citizenship}
        if not mine:
            out.append(Req("citizenship", "Citizenship: " + ", ".join(o.citizenship), "unknown", "Not in your profile",
                           "Add your citizenship to your profile.", True))
        else:
            ok = bool(mine & {c.lower() for c in o.citizenship})
            out.append(Req("citizenship", "Citizenship: " + ", ".join(o.citizenship), "met" if ok else "missing",
                           "You: " + ", ".join(r.citizenship), "" if ok else "Citizenship requirement not met.", True))
    return out


def analyze(opp: Opportunity, profile: ResearcherProfile | LabProfile, fit: float, days_left: int | None = None) -> dict:
    is_lab = isinstance(profile, LabProfile)
    reqs: list[Req] = [] if is_lab else _eligibility_reqs_researcher(opp, profile)  # type: ignore[arg-type]
    seen = {r.key for r in reqs}
    for item in extract(opp):
        r = _eval_lab(item, profile) if is_lab else _eval_researcher(item, profile)  # type: ignore[arg-type]
        if r and r.key not in seen:
            seen.add(r.key)
            reqs.append(r)
    known = [r for r in reqs if r.status != "unknown"]
    met = sum(r.status == "met" for r in reqs)
    readiness = round(100 * met / len(reqs)) if reqs else None
    blockers = [r for r in reqs if r.blocking and r.status == "missing"]
    missing = [r for r in reqs if r.status in ("missing", "unknown") and not r.blocking]
    combined = fit if readiness is None else 0.7 * fit + 0.3 * readiness
    if blockers:
        verdict, label = "ineligible", "Likely ineligible: " + blockers[0].label
    elif combined >= 62 and (readiness is not None or fit >= 70):  # unknown requirements: need very high fit to say 'apply'
        verdict, label = "apply", "Strong match — apply"
    elif combined >= 45:
        verdict, label = "consider", "Promising — worth preparing"
    elif combined >= 30:
        verdict, label = "long_shot", "Long shot"
    else:
        verdict, label = "low", "Low fit"
    note = ""
    if verdict != "ineligible" and days_left is not None and days_left < 21 and len(missing) >= 2:
        note = f"Only {days_left} days left and {len(missing)} items to prepare — decide soon."
    if not reqs:
        note = note or "No specific requirements found in the listing — check the official page."
    order = {"missing": 0, "unknown": 1}
    return {"verdict": verdict, "verdict_label": label, "readiness": readiness, "note": note,
            "requirements": [r.to_dict() for r in sorted(reqs, key=lambda x: (x.status == "met", order.get(x.status, 2)))],
            "known_requirements": len(known)}
