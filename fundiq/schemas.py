"""Data models shared by the API, the matcher and the importers."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Kind = Literal["grant", "fellowship", "scholarship", "prize", "other"]
CareerStage = Literal["undergraduate", "masters", "phd", "postdoc", "early_faculty", "faculty", "staff", "any"]
TrackStatus = Literal["saved", "preparing", "submitted", "awarded", "declined", "passed"]

CAREER_STAGES = ["undergraduate", "masters", "phd", "postdoc", "early_faculty", "faculty", "staff"]


class LabProfile(BaseModel):
    name: str = ""
    institution: str = ""
    org_type: str = "university"  # university | nonprofit | company | government | independent
    country: str = "US"
    state: str = ""
    contact_email: str = Field("", description="Optional lab/PI email; its .edu domain is used to find institutional funding.")
    mission: str = Field("", description="Free-text description of what the lab does.")
    research_areas: list[str] = []
    keywords: list[str] = []
    methods: list[str] = []
    preferred_funders: list[str] = []
    min_amount: float | None = None
    max_amount: float | None = None
    publications: int = Field(0, description="Lab publications you can cite as track record")
    materials_ready: list[str] = Field(
        [], description="sam_registration, preliminary_data, budget, letters_of_support, data_management_plan, "
                        "irb_approval, institutional_signoff, cost_share")
    eligibility_flags: list[str] = Field(
        [], description="e.g. R1, HBCU, MSI, EPSCoR, 501c3, small-business, rural"
    )
    # Filled from uploaded documents when a profile is loaded. Never stored in the profile and never returned by the API.
    doc_text: str = Field("", exclude=True)
    doc_counts: dict[str, int] = Field(default_factory=dict, exclude=True)


class ResearcherProfile(BaseModel):
    id: int | None = None
    name: str = ""
    career_stage: CareerStage = "phd"
    field_of_study: str = ""
    degree_goal: str = ""
    institution: str = ""
    country: str = "US"
    citizenship: list[str] = Field([], description="ISO-ish codes or names, e.g. US")
    research_interests: list[str] = []
    keywords: list[str] = []
    bio: str = ""
    self_identified: list[str] = Field(
        [], description="Optional. e.g. first-generation, veteran, women-in-STEM. Used only to surface programs you may qualify for."
    )
    gpa: float | None = None
    publications: int = Field(0, description="Peer-reviewed papers / preprints you could list")
    years_experience: float = Field(0, description="Years of relevant work or research experience")
    experience: list[str] = Field(
        [], description="research_experience, work_experience, leadership, community_service, teaching, internship")
    materials_ready: list[str] = Field(
        [], description="Application materials you already have: cv, personal_statement, research_statement, "
                        "recommendation_letters, transcripts, writing_sample, portfolio, proposal_draft, test_scores")
    email: str = Field("", description="Optional. Only the domain (e.g. unc.edu) is ever used, to find your school's own funding.")
    # Filled from uploaded documents when a profile is loaded. Never stored in the profile and never returned by the API.
    doc_text: str = Field("", exclude=True)
    pub_text: str = Field("", exclude=True)
    doc_counts: dict[str, int] = Field(default_factory=dict, exclude=True)


class Opportunity(BaseModel):
    id: int | None = None
    uid: str = ""
    kind: Kind = "grant"
    title: str
    funder: str = ""
    summary: str = ""
    description: str = ""
    eligibility: str = ""
    fields: list[str] = []
    career_stages: list[CareerStage] = []
    citizenship: list[str] = []
    country_scope: list[str] = []
    amount_min: float | None = None
    amount_max: float | None = None
    currency: str = "USD"
    deadline: str | None = None  # ISO date
    deadline_note: str = ""
    url: str = ""
    source: str = "manual"
    verify: bool = False
    requirements: list[dict] = Field([], description="Explicit requirements: [{key, label, value?}] — overrides text extraction")
    school_domain: str = ""  # set for opportunities found on a school's own .edu site


class TrackUpdate(BaseModel):
    status: TrackStatus = "saved"
    note: str = ""


class LLMSettings(BaseModel):
    provider: Literal["none", "ollama", "openai_compatible", "agent_webhook"] = "none"
    base_url: str = "http://127.0.0.1:11434"
    model: str = "llama3.2"
    api_key: str = ""
    timeout_s: float = 120.0


class ApiKeyIn(BaseModel):
    name: str
    value: str


class ChatIn(BaseModel):
    message: str
    profile: str = "lab"  # "lab" | "r:<id>"
    opportunity_id: int | None = None


class DocTextIn(BaseModel):
    owner: str
    kind: str
    title: str = ""
    text: str


class DocLinkIn(BaseModel):
    owner: str
    kind: str = "preprint"
    url: str
    title: str = ""
    abstract: str = ""
    authors: str = ""
    year: str = ""
    venue: str = ""


class LookupIn(BaseModel):
    url: str
