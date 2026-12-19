from datetime import date

from fundiq.matching import Corpus, match_lab, match_researcher, opportunity_text, tokenize
from fundiq.schemas import LabProfile, Opportunity, ResearcherProfile

TODAY = date(2026, 1, 1)


def corpus(opps):
    return Corpus([tokenize(opportunity_text(o)) for o in opps])


QUANTUM = Opportunity(id=1, kind="grant", title="Quantum sensing research", funder="NSF", summary="Quantum sensors and metrology", fields=["quantum", "sensing"], deadline="2026-03-01")
BIO = Opportunity(id=2, kind="grant", title="Marine biology survey", funder="NOAA", summary="Coral reef ecology", fields=["marine biology"], deadline="2026-03-01")
EXPIRED = Opportunity(id=3, kind="grant", title="Quantum sensing old call", fields=["quantum"], deadline="2025-01-01")
GRFP = Opportunity(id=4, kind="fellowship", title="Graduate research fellowship", fields=["quantum", "physics"], career_stages=["masters", "phd"], citizenship=["US"])
FACULTY = Opportunity(id=5, kind="fellowship", title="Early faculty fellowship quantum", fields=["quantum"], career_stages=["early_faculty"])


def test_topic_ranks_relevant_first_and_drops_expired():
    lab = LabProfile(name="Q", research_areas=["quantum sensing"], keywords=["metrology"])
    opps = [BIO, QUANTUM, EXPIRED]
    ms = match_lab(lab, [], opps, corpus(opps), today=TODAY)
    assert [m.opportunity.id for m in ms] == [1, 2]
    assert ms[0].score > ms[1].score + 20
    assert any("Topic overlap" in r for r in ms[0].reasons)


def test_career_stage_and_citizenship_gate_fellowships():
    opps = [GRFP, FACULTY]
    c = corpus(opps)
    phd_us = ResearcherProfile(name="A", career_stage="phd", citizenship=["US"], research_interests=["quantum physics"])
    ms = {m.opportunity.id: m for m in match_researcher(phd_us, opps, c, today=TODAY)}
    assert ms[4].score > ms[5].score
    assert any("Career stage" in x for x in ms[5].cautions)
    foreign = ResearcherProfile(name="B", career_stage="phd", citizenship=["FR"], research_interests=["quantum physics"])
    ms2 = {m.opportunity.id: m for m in match_researcher(foreign, opps, c, today=TODAY)}
    assert ms2[4].score < ms[4].score
    assert any("Citizenship" in x for x in ms2[4].cautions)


def test_scores_bounded_and_explained():
    r = ResearcherProfile(name="C", research_interests=["quantum"])
    for m in match_researcher(r, [QUANTUM, GRFP], corpus([QUANTUM, GRFP]), today=TODAY):
        assert 0 <= m.score <= 100


def test_preferred_funder_boost():
    lab = LabProfile(research_areas=["quantum"], preferred_funders=["NSF"])
    ms = match_lab(lab, [], [QUANTUM], corpus([QUANTUM]), today=TODAY)
    assert "Preferred funder" in ms[0].reasons
