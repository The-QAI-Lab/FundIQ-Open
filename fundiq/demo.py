"""Demo data: a fictional lab, three researchers and a handful of opportunities, so you can explore FundIQ in 30 seconds.

Everything is clearly marked "[Demo]" and can be removed in one click (Settings → Demo data) or `fundiq demo --remove`.
No network calls are made and no real people, schools or funders are implied.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import db, documents, store
from .schemas import LabProfile, Opportunity, ResearcherProfile

DEMO_LAB = "Demo Lab — Movement Intelligence"


def _in(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _opps() -> list[Opportunity]:
    return [
        Opportunity(kind="grant", title="[Demo] Wearable Sensing for Human Performance", funder="Demo Science Agency",
                    summary="Supports research on wearable sensors, biomechanics and machine learning for human movement.",
                    description="Applicants need preliminary data, a budget, a data management plan and SAM.gov registration. "
                                "Collaboration with clinical or sports partners is encouraged; letters of support are required.",
                    fields=["wearable sensors", "biomechanics", "machine learning"], amount_min=150000, amount_max=500000,
                    deadline=_in(60), url="https://example.org/demo/wearables", source="demo"),
        Opportunity(kind="grant", title="[Demo] Quantum-Inspired Sensing Exploratory Awards", funder="Demo Science Agency",
                    summary="Short exploratory projects on quantum and quantum-inspired sensing.", fields=["quantum sensing", "physics"],
                    description="Applicants must submit a research plan and a budget. Preliminary data is not required.",
                    amount_max=100000, deadline=_in(21), url="https://example.org/demo/quantum", source="demo"),
        Opportunity(kind="fellowship", title="[Demo] Graduate Research Fellowship in Applied Machine Learning", funder="Demo Foundation",
                    summary="Three-year fellowship for PhD students applying machine learning to health and movement.",
                    description="Requires a research statement, a personal statement, three letters of recommendation and transcripts. "
                                "Minimum GPA of 3.3. Open to US citizens and permanent residents.",
                    fields=["machine learning", "health", "biomechanics"], career_stages=["phd"], citizenship=["US"],
                    deadline=_in(45), url="https://example.org/demo/ml-fellowship", source="demo"),
        Opportunity(kind="fellowship", title="[Demo] Postdoctoral Fellowship in Sports Science", funder="Demo Institute",
                    summary="Two-year postdoctoral fellowship in sports science and performance analytics.",
                    description="Requires a research statement, a CV, two recommendation letters and at least one publication.",
                    fields=["sports science", "performance", "analytics"], career_stages=["postdoc"], deadline=_in(75),
                    url="https://example.org/demo/postdoc", source="demo"),
        Opportunity(kind="scholarship", title="[Demo] Undergraduate Research Scholarship", funder="Demo Foundation",
                    summary="Stipend for undergraduates doing a research project with a faculty mentor.",
                    description="Applicants must be undergraduates with a minimum GPA of 3.0. Submit a personal statement, "
                                "one letter of recommendation, a transcript and a short research proposal.",
                    fields=["any field", "research"], career_stages=["undergraduate"], deadline=_in(30),
                    url="https://example.org/demo/ug-scholarship", source="demo"),
        Opportunity(kind="scholarship", title="[Demo] First-Generation STEM Scholarship", funder="Demo Foundation",
                    summary="Support for first-generation students in science, technology, engineering and mathematics.",
                    description="Open to first-generation undergraduate and master's students. Requires an essay, a transcript, "
                                "a résumé and evidence of community service. Financial need considered.",
                    fields=["STEM"], career_stages=["undergraduate", "masters"], deadline=_in(14),
                    url="https://example.org/demo/first-gen", source="demo"),
        Opportunity(kind="grant", title="[Demo] Early-Career Faculty Research Grant", funder="Demo Science Agency",
                    summary="Flagship award for early-career faculty in engineering and computing.",
                    description="Requires a project description, a budget, a data management plan and institutional sign-off.",
                    fields=["engineering", "computing", "machine learning"], career_stages=["early_faculty"], deadline=_in(120),
                    url="https://example.org/demo/early-career", source="demo"),
        Opportunity(kind="grant", title="[Demo] Community Health Sensing Pilot", funder="Demo Health Trust",
                    summary="Pilot grants for community-based health monitoring technologies.", fields=["public health", "sensors"],
                    description="Requires IRB approval, a budget and letters of support from community partners.",
                    amount_min=25000, amount_max=75000, deadline=_in(90), url="https://example.org/demo/community", source="demo"),
    ]


def _demo_documents(marcus: int) -> None:
    """A few fictional documents so the Documents & links feature has something to show. Removed with the demo."""
    o = f"r:{marcus}"
    documents.add_text(o, "personal_statement", "[Demo] Personal statement",
                       "[Demo — fictional] I became interested in human movement as a collegiate sprinter, where small changes in "
                       "technique decided races. In my PhD I build wearable inertial sensors and machine learning models that estimate "
                       "joint loading outside the lab, so athletes and patients can get feedback in the field. I want to make "
                       "biomechanics measurement affordable and accessible, and I mentor first-year students in signal processing.")
    for i, who in enumerate(("Prof. Alvarez", "Dr. Okafor"), 1):
        documents.add_text(o, "recommendation_letter", f"[Demo] Letter {i} — {who}",
                           f"[Demo — fictional] I am pleased to recommend Marcus for this fellowship. {who} has supervised his work "
                           "on wearable sensing and found him creative, rigorous and an excellent collaborator.")
    documents.add_link(o, "preprint", "https://example.org/demo/preprint-imu", "[Demo] Estimating joint loading from wearable IMUs",
                       abstract="We present a machine learning method that estimates knee joint loading in sprinting from "
                                "wearable inertial sensors, validated against force plates.", authors="Marcus, Alvarez", year="2026",
                       venue="Demo Preprint Server")
    documents.add_link("lab", "preprint", "https://example.org/demo/lab-preprint", "[Demo] Quantum-inspired sensing for human performance",
                       abstract="A perspective on quantum-inspired sensing for wearable biomechanics.", authors="Demo Lab", year="2026")


def load() -> dict:
    """Create the demo lab, researchers and opportunities. Safe to run twice."""
    remove()
    lab = LabProfile(
        name=DEMO_LAB, institution="Example University", org_type="university", country="US",
        mission="We study human movement using wearable sensors, biomechanics and machine learning, "
                "and explore quantum-inspired sensing for performance and health.",
        research_areas=["biomechanics", "wearable sensors", "machine learning", "quantum sensing"],
        keywords=["human performance", "movement analysis", "health monitoring"], methods=["signal processing", "deep learning"],
        preferred_funders=["Demo Science Agency"], min_amount=50000, max_amount=500000, publications=6,
        materials_ready=["budget", "preliminary_data"], eligibility_flags=["R1"])
    store.save_lab(lab)
    people = [
        ResearcherProfile(name="Priya (undergraduate)", career_stage="undergraduate", field_of_study="Computer Science",
                          country="US", citizenship=["US"], research_interests=["machine learning", "health"], gpa=3.6,
                          experience=["research_experience", "community_service"], materials_ready=["transcripts", "cv"],
                          self_identified=["first-generation"]),
        ResearcherProfile(name="Marcus (PhD)", career_stage="phd", field_of_study="Biomedical Engineering", country="US",
                          citizenship=["US"], research_interests=["biomechanics", "wearable sensors", "machine learning"], gpa=3.8,
                          publications=2, years_experience=2, experience=["research_experience", "teaching"],
                          materials_ready=["cv", "transcripts", "research_statement"]),
        ResearcherProfile(name="Dr. Lin (postdoc)", career_stage="postdoc", field_of_study="Sports Science", country="US",
                          citizenship=["CN"], research_interests=["performance analytics", "sports science"], publications=9,
                          years_experience=6, experience=["research_experience", "leadership"], materials_ready=["cv", "research_statement"]),
    ]
    ids = [store.save_researcher(p).id for p in people]
    _demo_documents(ids[1])
    opp_ids = [store.upsert_opportunity(o)[0] for o in _opps()]
    store.set_setting("demo", db.dumps({"researchers": ids, "opportunities": opp_ids}))
    return {"researchers": len(ids), "opportunities": len(opp_ids)}


def remove() -> dict:
    raw = store.get_setting("demo")
    if not raw:
        return {"removed": 0}
    d = db.loads(raw)
    for rid in d.get("researchers", []):
        store.delete_researcher(rid)
    for oid in d.get("opportunities", []):
        store.delete_opportunity(oid)
    if store.get_lab().name == DEMO_LAB:
        documents.delete_owner("lab")
        store.save_lab(LabProfile())
    store.del_setting("demo")
    return {"removed": len(d.get("researchers", [])) + len(d.get("opportunities", []))}


def active() -> bool:
    return bool(store.get_setting("demo"))
