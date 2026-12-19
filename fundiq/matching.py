"""Transparent, explainable matching. No black box: every score ships with reasons and cautions.

Score (0-100) = topical relevance (TF-IDF cosine, 60) + eligibility fit (25) + preferences (15),
minus penalties for likely-ineligible programs. Optional Thoth (LLM) commentary is layered on top
and never changes the numeric score.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from .schemas import LabProfile, Opportunity, ResearcherProfile
from .sources.edu import school_domain

_STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "its", "of", "on", "or", "that", "the", "this", "to", "was", "were", "will", "with", "their", "our", "we", "you", "your", "they", "them", "these", "those", "who", "which", "into", "than", "then", "also", "can", "may", "must", "should", "any", "all", "such", "more", "most", "other", "new", "use", "used", "using", "based", "program", "programs", "award", "awards", "applicants", "applicant", "funding", "support", "research", "eligible", "eligibility", "application", "applications", "proposal", "proposals", "open", "provide", "provides"}
_TOKEN = re.compile(r"[a-z][a-z0-9\-\+]{1,}")


def tokenize(text: str) -> list[str]:
    toks = [t.strip("-") for t in _TOKEN.findall((text or "").lower())]
    out = []
    for t in toks:
        if t in _STOP or len(t) < 3:
            continue
        # light stemming
        for suf in ("ing", "ies", "es", "s", "ed"):
            if t.endswith(suf) and len(t) - len(suf) >= 4:
                t = t[: -len(suf)] + ("y" if suf == "ies" else "")
                break
        out.append(t)
    return out


def _tf(tokens: list[str]) -> Counter:
    return Counter(tokens)


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


class Corpus:
    """IDF statistics over the opportunity library, so rare shared terms count more."""

    def __init__(self, docs: list[list[str]]):
        n = max(len(docs), 1)
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.n = n
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1.0 for t, c in df.items()}

    def vec(self, tokens: list[str]) -> dict[str, float]:
        tf = _tf(tokens)
        return {t: (1 + math.log(c)) * self.idf.get(t, math.log(1 + self.n) + 1.0) for t, c in tf.items()}


def opportunity_text(o: Opportunity) -> str:
    # title and fields are repeated so they weigh more than boilerplate prose
    return " ".join([o.title] * 3 + [" ".join(o.fields)] * 3 + [o.summary, o.description[:4000], o.eligibility[:1500], o.funder])


def lab_text(lab: LabProfile, members: list[ResearcherProfile]) -> str:
    parts = [lab.mission] + lab.research_areas * 3 + lab.keywords * 2 + lab.methods
    for m in members:
        parts += m.research_interests + m.keywords + [m.field_of_study]
    return " ".join(parts)


DOC_WEIGHT = 0.4  # uploaded documents add evidence, but your stated interests still lead
# Everyday words that appear in nearly every essay: they still count toward the score, but are never shown as "reasons".
_FILLER = {"phd", "apply", "appli", "research", "student", "work", "project", "program", "build", "help", "want", "become", "lab",
           "field", "real", "world", "goal", "year", "continu", "doctor", "doctoral", "graduat", "undergradu", "scholar",
           "fellowship", "support", "opportun", "experi", "skill", "mentor", "small", "make", "feedback", "outsid"}


def _norm_len(v: dict[str, float]) -> float:
    return math.sqrt(sum(x * x for x in v.values())) or 1.0


def _blend(pvec: dict[str, float], dvec: dict[str, float]) -> tuple[dict[str, float], list[str]]:
    """Add document terms to a profile vector at a fixed share of its length. Returns (vector, terms only the docs brought)."""
    if not dvec:
        return pvec, []
    scale = DOC_WEIGHT * _norm_len(pvec) / _norm_len(dvec)
    out = dict(pvec)
    for t, w in dvec.items():
        out[t] = out.get(t, 0.0) + w * scale
    return out, [t for t in dvec if t not in pvec and t not in _FILLER and len(t) > 3]


def researcher_text(r: ResearcherProfile) -> str:
    return " ".join(
        [r.bio, r.field_of_study, r.field_of_study, r.degree_goal] + r.research_interests * 3 + r.keywords * 2
    )


def researcher_doc_text(r: ResearcherProfile) -> str:
    return (r.doc_text + " " + r.pub_text).strip()


def lab_doc_text(lab: LabProfile, members: list[ResearcherProfile]) -> str:
    # members' publications describe the lab's work; their personal statements and CVs stay out of lab-level matching
    return (lab.doc_text + " " + " ".join(m.pub_text for m in members)).strip()


@dataclass
class Match:
    opportunity: Opportunity
    score: float
    reasons: list[str] = field(default_factory=list)
    cautions: list[str] = field(default_factory=list)
    days_left: int | None = None


def _days_left(deadline: str | None, today: date) -> int | None:
    if not deadline:
        return None
    try:
        return (date.fromisoformat(deadline[:10]) - today).days
    except ValueError:
        return None


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _overlap_terms(pvec: dict[str, float], ovec: dict[str, float], k: int = 5) -> list[str]:
    shared = [(t, pvec[t] * ovec[t]) for t in pvec if t in ovec]
    shared.sort(key=lambda x: -x[1])
    return [t for t, _ in shared[:k]]


def match_researcher(
    r: ResearcherProfile, opps: list[Opportunity], corpus: Corpus, lab: LabProfile | None = None, today: date | None = None
) -> list[Match]:
    today = today or date.today()
    pvec = corpus.vec(tokenize(researcher_text(r)))
    doc_terms: set[str] = set()
    dtext = researcher_doc_text(r)
    if dtext:
        pvec, brought = _blend(pvec, corpus.vec(tokenize(dtext)))
        doc_terms = set(brought)
    my_school = school_domain(r.email)
    out: list[Match] = []
    for o in opps:
        if o.school_domain and o.school_domain != my_school:
            continue  # another school's internal funding is not for you
        dl = _days_left(o.deadline, today)
        if dl is not None and dl < 0:
            continue
        ovec = corpus.vec(tokenize(opportunity_text(o)))
        sim = _cosine(pvec, ovec)
        m = Match(o, 0.0, days_left=dl)
        topical = min(sim / 0.25, 1.0) * 60  # 0.25 cosine ~ strong topical overlap
        terms = _overlap_terms(pvec, ovec)
        if terms and topical > 6:
            m.reasons.append("Topic overlap: " + ", ".join(terms))
            from_docs = [t for t in terms if t in doc_terms]
            if from_docs:
                m.reasons.append("Your documents also point to: " + ", ".join(from_docs[:3]))

        elig = 15.0  # neutral until evidence either way
        if o.career_stages and "any" not in o.career_stages:
            if r.career_stage in o.career_stages:
                elig += 7
                m.reasons.append(f"Open to {r.career_stage.replace('_', ' ')} researchers")
            else:
                elig -= 15
                m.cautions.append("Career stage may not qualify: wants " + ", ".join(s.replace("_", " ") for s in o.career_stages))
        if o.citizenship:
            mine = {c.lower() for c in r.citizenship}
            if mine & {c.lower() for c in o.citizenship}:
                elig += 3
                m.reasons.append("Citizenship requirement appears satisfied")
            elif mine:
                elig -= 12
                m.cautions.append("Citizenship requirement: " + ", ".join(o.citizenship))
            else:
                m.cautions.append("Requires citizenship: " + ", ".join(o.citizenship) + " (add yours to your profile)")
        if o.kind == "scholarship" and r.career_stage not in ("undergraduate", "masters", "phd"):
            elig -= 6
        if r.self_identified and o.eligibility:
            et = _norm(o.eligibility + " " + o.description[:1500])
            hit = [s for s in r.self_identified if _norm(s) and _norm(s) in et]
            if hit:
                elig += 5
                m.reasons.append("Mentions your background: " + ", ".join(hit))

        pref = 0.0
        if o.school_domain:
            pref += 15
            m.reasons.append(f"Offered by your school ({o.school_domain})")
        if lab and o.funder and any(_norm(f) and _norm(f) in _norm(o.funder) for f in lab.preferred_funders):
            pref += 8
            m.reasons.append("Preferred funder")
        if dl is not None and 0 <= dl <= 120:
            pref += 7  # actionable window
        elif dl is None:
            pref += 3
        m.score = round(max(0.0, min(100.0, topical + max(elig, 0) + pref)), 1)
        out.append(m)
    out.sort(key=lambda x: -x.score)
    return out


def match_lab(
    lab: LabProfile, members: list[ResearcherProfile], opps: list[Opportunity], corpus: Corpus, today: date | None = None
) -> list[Match]:
    today = today or date.today()
    pvec = corpus.vec(tokenize(lab_text(lab, members)))
    doc_terms: set[str] = set()
    dtext = lab_doc_text(lab, members)
    if dtext:
        pvec, brought = _blend(pvec, corpus.vec(tokenize(dtext)))
        doc_terms = set(brought)
    domains = {d for d in [school_domain(lab.contact_email), *(school_domain(m.email) for m in members)] if d}
    out: list[Match] = []
    for o in opps:
        if o.school_domain and o.school_domain not in domains:
            continue
        dl = _days_left(o.deadline, today)
        if dl is not None and dl < 0:
            continue
        ovec = corpus.vec(tokenize(opportunity_text(o)))
        sim = _cosine(pvec, ovec)
        m = Match(o, 0.0, days_left=dl)
        topical = min(sim / 0.25, 1.0) * 60
        terms = _overlap_terms(pvec, ovec)
        if terms and topical > 6:
            m.reasons.append("Topic overlap: " + ", ".join(terms))
            from_docs = [t for t in terms if t in doc_terms]
            if from_docs:
                m.reasons.append("Your documents also point to: " + ", ".join(from_docs[:3]))
        elig = 15.0
        flags = {_norm(f) for f in lab.eligibility_flags}
        text = _norm(o.eligibility + " " + o.description[:2000])
        hit = [f for f in lab.eligibility_flags if _norm(f) and _norm(f) in text]
        if hit:
            elig += 6
            m.reasons.append("Targets institutions like yours: " + ", ".join(hit))
        if o.citizenship and lab.country and lab.country.lower() not in {c.lower() for c in o.citizenship} and o.kind != "grant":
            elig -= 4
        if o.country_scope and lab.country and lab.country.upper() not in {c.upper() for c in o.country_scope}:
            elig -= 12
            m.cautions.append("Country scope: " + ", ".join(o.country_scope))
        if o.kind in ("fellowship", "scholarship"):
            elig -= 3  # these fund individuals; the lab view surfaces them for its members
            m.cautions.append("Funds individuals — see matches for each researcher")
        if flags and "501c3" in flags and "for profit" in text:
            elig -= 5
        pref = 0.0
        if o.school_domain:
            pref += 15
            m.reasons.append(f"Offered by your institution ({o.school_domain})")
        if o.funder and any(_norm(f) and _norm(f) in _norm(o.funder) for f in lab.preferred_funders):
            pref += 8
            m.reasons.append("Preferred funder")
        if o.amount_max and lab.max_amount and o.amount_max >= (lab.min_amount or 0) and o.amount_min is not None and o.amount_min <= lab.max_amount:
            pref += 4
            m.reasons.append("Award size fits your range")
        elif o.amount_max and lab.min_amount and o.amount_max < lab.min_amount:
            m.cautions.append("Award ceiling below your minimum")
        if dl is not None and 0 <= dl <= 120:
            pref += 3
        m.score = round(max(0.0, min(100.0, topical + max(elig, 0) + pref)), 1)
        out.append(m)
    out.sort(key=lambda x: -x.score)
    return out
