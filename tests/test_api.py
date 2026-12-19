import httpx
from fastapi.testclient import TestClient

from fundiq import store
from fundiq.app import app
from fundiq.schemas import LLMSettings, Opportunity
from fundiq.sources import catalog, grants_gov

client = TestClient(app)


def test_end_to_end_profile_match_track():
    client.put("/api/lab", json={"name": "QAI Lab", "research_areas": ["sports biomechanics", "quantum sensing"], "preferred_funders": ["NSF"]})
    r = client.post("/api/researchers", json={"name": "Ada", "career_stage": "phd", "citizenship": ["US"], "research_interests": ["quantum sensing", "physics"]})
    rid = r.json()["id"]
    for o in catalog.load():
        store.upsert_opportunity(o)
    ms = client.get(f"/api/matches?profile=r:{rid}&kind=fellowship").json()
    assert ms and all(m["kind"] == "fellowship" for m in ms)
    assert ms[0]["score"] >= ms[-1]["score"]
    oid = ms[0]["id"]
    assert client.put(f"/api/tracker/{oid}", json={"status": "preparing"}).status_code == 200
    assert client.get("/api/tracker").json()[0]["track"]["status"] == "preparing"
    ex = client.get(f"/api/thoth/explain/{oid}?profile=r:{rid}").json()
    assert ex["mode"] == "heuristic" and "scored" in ex["text"]


def test_catalog_is_valid_and_flagged_for_verification():
    items = catalog.load()
    assert len(items) >= 30
    assert all(o.verify and o.url.startswith("http") and o.deadline is None for o in items)
    assert {"grant", "fellowship", "scholarship"} <= {o.kind for o in items}


def test_api_keys_are_masked_and_validated():
    assert client.put("/api/settings/keys", json={"name": "bad name", "value": "x"}).status_code == 422
    client.put("/api/settings/keys", json={"name": "my_service_key", "value": "supersecretvalue1234"})
    keys = {k["name"]: k for k in client.get("/api/settings/keys").json()}
    k = keys["MY_SERVICE_KEY"]
    assert k["set"] and "supersecret" not in str(k) and k["preview"].endswith("1234")
    assert store.get_api_key("MY_SERVICE_KEY") == "supersecretvalue1234"


def test_llm_settings_never_return_secret_and_blank_keeps_it():
    client.put("/api/settings/llm", json={"provider": "ollama", "base_url": "http://x:1", "model": "m", "api_key": "tok"})
    got = client.get("/api/settings/llm").json()
    assert got["api_key"] == "" and got["api_key_set"] is True
    client.put("/api/settings/llm", json={"provider": "ollama", "base_url": "http://x:2", "model": "m", "api_key": ""})
    assert store.get_llm().api_key == "tok"


def test_thoth_llm_paths_with_mock_server(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={"choices": [{"message": {"content": "Looks like a strong fit."}}]})

    real = httpx.Client
    monkeypatch.setattr("fundiq.llm.httpx.Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    store.set_llm(LLMSettings(provider="openai_compatible", base_url="http://gpu:8000/v1", model="m", api_key="secret"))
    out = client.post("/api/thoth/chat", json={"message": "hi"}).json()
    assert out["text"] == "Looks like a strong fit."
    assert seen["url"] == "http://gpu:8000/v1/chat/completions" and seen["auth"] == "Bearer secret"


def test_chat_without_llm_is_a_clear_error():
    r = client.post("/api/thoth/chat", json={"message": "hi"})
    assert r.status_code == 502 and "Settings" in r.json()["detail"]


def test_access_token_gate(monkeypatch):
    monkeypatch.setenv("FUNDIQ_ACCESS_TOKEN", "t0k")
    assert client.get("/api/lab").status_code == 401
    assert client.get("/api/lab", headers={"X-FundIQ-Token": "t0k"}).status_code == 200
    assert client.get("/api/health").status_code == 200


def test_grants_gov_parsers():
    o = grants_gov.parse_legacy({"id": "1", "number": "N-1", "title": "T", "agency": "NSF", "closeDate": "04/06/2027", "cfdaList": ["47.084"]})
    assert o.deadline == "2027-04-06" and o.url.endswith("/1") and o.funder == "NSF"
    s = grants_gov.parse_simpler({"opportunity_id": "9", "opportunity_title": "X", "agency_name": "DOE", "summary": {"award_floor": 1000, "award_ceiling": "5000", "close_date": "2027-01-02"}})
    assert (s.amount_min, s.amount_max, s.deadline) == (1000.0, 5000.0, "2027-01-02")


def test_import_csv_and_json():
    r = client.post("/api/opportunities/import", content="title,funder,kind,fields\nFoo grant,ACME,grant,robotics;vision\n")
    assert r.json() == {"imported": 1, "skipped": 0}
    assert client.get("/api/opportunities?q=foo").json()[0]["fields"] == ["robotics", "vision"]


def test_security_headers_and_ui():
    r = client.get("/")
    assert r.status_code == 200 and "noai" in r.headers["x-robots-tag"]
    assert "GPTBot" in client.get("/robots.txt").text


def test_no_athena_branding_in_public_edition():
    import os
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    me = pathlib.Path(__file__).resolve()
    skip = {".git", "fundiq.egg-info", ".pytest_cache", ".venv", ".ruff_cache", "__pycache__"}
    exts = {".py", ".js", ".html", ".md", ".json", ".yml", ".toml", ".css", ".txt", ".svg"}
    for d, dirs, files in os.walk(root, onerror=lambda e: None):
        dirs[:] = [x for x in dirs if x not in skip]
        for n in files:
            f = pathlib.Path(d) / n
            if f != me and f.suffix in exts:
                assert "athena" not in f.read_text(encoding="utf-8", errors="ignore").lower(), f


# ---- school (.edu), RePORTER, Grants.gov enrichment ------------------------

SCHOLARSHIP_HTML = """<html><head><title>Undergraduate Research Scholarships | Example University</title>
<meta name="description" content="Scholarships for undergraduate researchers."></head><body><h1>Undergraduate Research Scholarships</h1>
<p>Example University offers scholarships to support undergraduate research projects across all disciplines. Students must be enrolled
full-time and in good standing. Applicants must be undergraduate students with a faculty mentor. The application deadline is March 15, 2099.
Awards fund summer stipends, supplies and travel to conferences for accepted students who complete a short proposal.</p>
<a href="/scholarships/travel-awards">Travel award scholarships</a><a href="https://evil.com/scholarship">External scholarship</a></body></html>"""


def _edu_client(hits):
    def handler(req: httpx.Request) -> httpx.Response:
        hits.append(str(req.url))
        if req.url.host not in ("www.example.edu", "example.edu"):
            return httpx.Response(200, text="<html>external</html>", headers={"content-type": "text/html"})
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        if req.url.path in ("/scholarships", "/scholarships/travel-awards"):
            return httpx.Response(200, text=SCHOLARSHIP_HTML, headers={"content-type": "text/html"})
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


def test_school_domain_parsing():
    from fundiq.sources.edu import school_domain
    assert school_domain("ada@cs.unc.edu") == "unc.edu"
    assert school_domain("x@student.ox.ac.uk") == "ox.ac.uk"
    assert school_domain("me@gmail.com") == "" and school_domain("nonsense") == ""


def test_edu_discovery_stays_on_domain_and_extracts():
    from fundiq.sources import edu
    hits: list[str] = []
    opps, _ = edu.discover("grad@example.edu", client=_edu_client(hits), check_dns=False, delay=0)
    assert opps and all(o.school_domain == "example.edu" and o.verify for o in opps)
    o = next(x for x in opps if x.url.endswith("/scholarships"))
    assert o.kind == "scholarship" and o.deadline == "2099-03-15" and "undergraduate" in o.career_stages
    assert "enrolled" in o.eligibility
    assert not any("evil.com" in h for h in hits)


def test_edu_refuses_private_hosts_and_non_academic():
    from fundiq.sources import edu
    assert edu.discover("me@gmail.com", check_dns=False)[1].get("error")
    assert not edu._is_public_host("localhost")


def test_student_with_edu_email_sees_school_funding_first():
    from fundiq.sources import edu
    client2 = TestClient(app)
    rid = client2.post("/api/researchers", json={"name": "S", "career_stage": "undergraduate", "email": "s@example.edu", "research_interests": ["robotics"]}).json()["id"]
    other = client2.post("/api/researchers", json={"name": "T", "career_stage": "undergraduate", "email": "t@elsewhere.edu", "research_interests": ["robotics"]}).json()["id"]
    opps, _ = edu.discover("example.edu", client=_edu_client([]), check_dns=False, delay=0)
    for o in opps:
        store.upsert_opportunity(o)
    mine = client2.get(f"/api/matches?profile=r:{rid}&kind=school").json()
    assert mine and all(m["school_domain"] == "example.edu" for m in mine)
    assert any("Offered by your school" in r for r in mine[0]["reasons"])
    assert client2.get(f"/api/matches?profile=r:{other}&kind=school").json() == []
    assert client2.get(f"/api/matches?profile=r:{other}").json() == [] or all(not m["school_domain"] for m in client2.get(f"/api/matches?profile=r:{other}").json())


def test_reporter_summary():
    from fundiq.sources import reporter
    s = reporter.summarize([
        {"project_title": "A", "project_num": "1R01", "activity_code": "R01", "award_amount": 100, "fiscal_year": 2025, "agency_ic_admin": {"abbreviation": "NIBIB", "name": "Imaging"}, "organization": {"org_name": "U"}},
        {"project_title": "B", "project_num": "2R21", "activity_code": "R21", "award_amount": 300, "fiscal_year": 2025, "agency_ic_admin": {"abbreviation": "NIBIB", "name": "Imaging"}, "organization": {"org_name": "V"}}])
    assert s["institutes"][0]["abbr"] == "NIBIB" and s["institutes"][0]["projects"] == 2 and s["median_award"] == 300
    assert s["examples"][0]["url"].startswith("https://reporter.nih.gov/")


def test_grants_gov_enrich():
    def handler(req):
        return httpx.Response(200, json={"data": {"synopsis": {"synopsisDesc": "<p>Quantum <b>sensing</b> awards.</p>", "applicantEligibilityDesc": "Universities", "awardCeiling": "500000", "awardFloor": "none"}}})
    o = grants_gov.parse_legacy({"id": "42", "title": "T", "agency": "NSF", "cfdaList": ["1"]})
    o = grants_gov.enrich(o, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert o.description == "Quantum sensing awards." and o.amount_max == 500000.0 and o.amount_min is None and o.eligibility == "Universities"


def test_noise_pages_are_not_opportunities():
    from fundiq.sources.edu import page_to_opportunity
    body = "<html><title>Tuition Calculator</title><h1>Tuition Calculator</h1><p>" + "scholarship grant funding " * 60 + "</p></html>"
    assert page_to_opportunity("https://x.edu/tuition/calc", body, "x.edu") is None
    news = "<html><title>Big scholarship news</title><h1>Big scholarship news</h1><p>" + "scholarship award " * 60 + "</p></html>"
    assert page_to_opportunity("https://today.x.edu/all-stories/scholarship-news", news, "x.edu") is None


def test_school_urls_setting_validates():
    r = client.put("/api/settings/school-urls", json=["https://a.edu/scholarships", "javascript:alert(1)", "https://a.edu/scholarships"])
    assert r.json() == ["https://a.edu/scholarships"]


def test_weekly_school_refresh_runs_only_when_due(monkeypatch):
    from datetime import datetime, timedelta, timezone

    from fundiq import scheduler
    from fundiq.sources import sync as sync_mod
    client.post("/api/researchers", json={"name": "S", "email": "s@example.edu"})
    calls = []
    monkeypatch.setattr(sync_mod, "sync_school", lambda d, **kw: calls.append(d) or {"domain": d, "found": 0})
    now = datetime(2030, 1, 8, tzinfo=timezone.utc)
    assert len(scheduler.run_due(now)) == 1            # never refreshed -> due
    assert scheduler.run_due(now + timedelta(days=6)) == []  # 6 days later -> not due
    assert len(scheduler.run_due(now + timedelta(days=7))) == 1  # a week later -> due again
    assert calls == ["example.edu", "example.edu"]
    store.set_setting("school_refresh", "off")
    assert scheduler.enabled() is False
    r = client.put("/api/settings/school-refresh", json={"enabled": True}).json()
    assert r["enabled"] is True and "example.edu" in r["schools"] and r["last"]["example.edu"]


def test_failed_refresh_is_recorded_and_not_retried_immediately(monkeypatch):
    from datetime import datetime, timezone

    from fundiq import scheduler
    from fundiq.sources import sync as sync_mod
    client.post("/api/researchers", json={"name": "S", "email": "s@example.edu"})

    def boom(d, **kw):
        raise RuntimeError("blocked")
    monkeypatch.setattr(sync_mod, "sync_school", boom)
    now = datetime(2030, 1, 8, tzinfo=timezone.utc)
    assert scheduler.run_due(now)[0]["error"] == "blocked"
    assert scheduler.run_due(now) == []


# ---- readiness / gap analysis ---------------------------------------------

def test_requirement_extraction_and_gaps_for_student():
    from fundiq.readiness import analyze, extract
    from fundiq.schemas import ResearcherProfile
    o = Opportunity(title="Research Scholarship", kind="scholarship", career_stages=["undergraduate"], citizenship=["US"],
                    description="Applicants need a minimum GPA of 3.5, a personal statement, two letters of recommendation, "
                                "an official transcript and at least one publication or research experience. Leadership is valued.")
    keys = {i["key"]: i for i in extract(o)}
    assert keys["gpa"]["value"] == 3.5 and keys["recommendation_letters"]["value"] == 2 and "transcripts" in keys and "personal_statement" in keys
    weak = ResearcherProfile(name="W", career_stage="undergraduate", citizenship=["US"], gpa=3.2, materials_ready=["transcripts"])
    a = analyze(o, weak, fit=80)
    assert a["verdict"] == "ineligible" and "GPA" in a["verdict_label"]          # strict GPA floor is blocking
    strong = ResearcherProfile(name="S", career_stage="undergraduate", citizenship=["US"], gpa=3.8, publications=1,
                               experience=["research_experience", "leadership"],
                               materials_ready=["transcripts", "personal_statement", "recommendation_letters"])
    b = analyze(o, strong, fit=80)
    assert b["verdict"] == "apply" and b["readiness"] == 100
    mid = ResearcherProfile(name="M", career_stage="undergraduate", citizenship=["US"], gpa=3.8)
    c = analyze(o, mid, fit=70)
    missing = [r["label"] for r in c["requirements"] if r["status"] == "missing"]
    assert "Personal statement / essay" in missing and c["readiness"] < 60 and c["requirements"][0]["status"] != "met"


def test_career_stage_mismatch_blocks_and_curated_requirements_win():
    from fundiq.readiness import analyze
    from fundiq.schemas import ResearcherProfile
    grfp = next(o for o in catalog.load() if "GRFP" in o.title)
    postdoc = ResearcherProfile(name="P", career_stage="postdoc", citizenship=["US"])
    assert analyze(grfp, postdoc, 60)["verdict"] == "ineligible"
    phd = ResearcherProfile(name="D", career_stage="phd", citizenship=["US"], materials_ready=["personal_statement"])
    a = analyze(grfp, phd, 60)
    labels = {r["key"]: r["status"] for r in a["requirements"]}
    assert labels["personal_statement"] == "met" and labels["recommendation_letters"] == "missing"


def test_lab_gaps_use_lab_materials_not_student_fields():
    from fundiq.readiness import analyze
    from fundiq.schemas import LabProfile
    o = Opportunity(title="Quantum Grant", description="Requires SAM.gov registration, a budget, a data management plan, and preliminary data. Applicants need a minimum GPA of 3.0.")
    a = analyze(o, LabProfile(name="L", materials_ready=["budget"]), 70)
    st = {r["key"]: r["status"] for r in a["requirements"]}
    assert st == {"sam_registration": "missing", "preliminary_data": "missing", "budget": "met", "data_management_plan": "missing"}
    assert "gpa" not in st


def test_matches_endpoint_includes_verdict_and_gaps():
    rid = client.post("/api/researchers", json={"name": "Ada", "career_stage": "phd", "citizenship": ["US"], "research_interests": ["physics"]}).json()["id"]
    for o in catalog.load():
        store.upsert_opportunity(o)
    ms = client.get(f"/api/matches?profile=r:{rid}&kind=fellowship").json()
    g = next(m for m in ms if "GRFP" in m["title"])
    assert g["verdict"] in {"apply", "consider", "long_shot", "low"} and g["readiness"] is not None
    assert any(r["status"] == "missing" and r["advice"] for r in g["requirements"])
    ex = client.get(f"/api/thoth/explain/{g['id']}?profile=r:{rid}").json()
    assert "To close:" in ex["text"]


# ---- prep plan --------------------------------------------------------------

def _grfp_with_profile():
    rid = client.post("/api/researchers", json={"name": "Ada", "career_stage": "phd", "citizenship": ["US"], "research_interests": ["physics"], "materials_ready": ["transcripts"]}).json()["id"]
    for o in catalog.load():
        store.upsert_opportunity(o)
    grfp = next(o for o in store.list_opportunities() if "GRFP" in o.title)
    return rid, grfp


def test_plan_counts_back_from_deadline_and_flags_late_items():
    from datetime import date

    from fundiq.prep import build_plan
    from fundiq.readiness import analyze
    from fundiq.schemas import ResearcherProfile
    o = Opportunity(title="X", deadline="2030-03-31", requirements=[{"key": "personal_statement"}, {"key": "recommendation_letters", "value": 3}, {"key": "research_experience"}])
    a = analyze(o, ResearcherProfile(name="A", career_stage="phd"), 60)
    far = build_plan(o, a, today=date(2030, 1, 1))
    t = {x["key"]: x for x in far["tasks"]}
    assert t["recommendation_letters"]["due_by"] == "2030-03-27" and t["recommendation_letters"]["start_by"] == "2030-02-27"
    assert t["recommendation_letters"]["status"] == "on_track" and far["tasks"][0]["key"] == "research_experience"  # earliest start (longest lead) first
    assert far["milestones"][-1]["due_by"] == "2030-03-31"
    near = build_plan(o, a, today=date(2030, 3, 20))
    st = {x["key"]: x["status"] for x in near["tasks"]}
    assert st["recommendation_letters"] == "not_feasible" and st["research_experience"] == "not_feasible"
    assert near["summary"]["not_feasible"] and "can't realistically" in near["summary"]["message"]


def test_plan_without_deadline_and_past_deadline():
    from datetime import date

    from fundiq.prep import build_plan
    o = Opportunity(title="Y", requirements=[{"key": "cv"}])
    a = {"requirements": [{"key": "cv", "label": "CV", "status": "missing", "advice": "x", "blocking": False}]}
    p = build_plan(o, a, today=date(2030, 1, 1))
    assert p["summary"]["deadline"] is None and p["tasks"][0]["status"] == "no_deadline" and "No fixed deadline" in p["summary"]["message"]
    o.deadline = "2029-01-01"
    assert "passed" in build_plan(o, a, today=date(2030, 1, 1))["summary"]["message"]


def test_prep_endpoints_done_outline_and_ics():
    rid, grfp = _grfp_with_profile()
    r = client.get(f"/api/prep/{grfp.id}?profile=r:{rid}").json()
    keys = {t["key"] for t in r["tasks"]}
    assert {"personal_statement", "research_statement", "recommendation_letters"} <= keys and "transcripts" not in keys
    assert client.post(f"/api/prep/{grfp.id}/done?profile=r:{rid}", json={"key": "personal_statement"}).json() == {"ok": True}
    assert "personal_statement" in client.get("/api/researchers").json()[0]["materials_ready"]
    assert "personal_statement" not in {t["key"] for t in client.get(f"/api/prep/{grfp.id}?profile=r:{rid}").json()["tasks"]}
    assert client.post(f"/api/prep/{grfp.id}/done?profile=r:{rid}", json={"key": "publications"}).status_code == 422
    out = client.post(f"/api/prep/{grfp.id}/outline?profile=r:{rid}", json={"key": "research_statement"}).json()
    assert out["mode"] == "template" and "Timeline" in out["text"]


def test_ics_export_is_valid_shape():
    rid, _ = _grfp_with_profile()
    o = Opportunity(title="Dated, Grant; test", deadline="2099-06-30", requirements=[{"key": "cv"}])
    oid, _ = store.upsert_opportunity(o)
    r = client.get(f"/api/prep/{oid}/calendar.ics?profile=r:{rid}")
    assert r.headers["content-type"].startswith("text/calendar")
    body = r.text
    assert body.startswith("BEGIN:VCALENDAR") and "DTSTART;VALUE=DATE:20990627" in body and "Dated\\, Grant\\; test" in body
    assert body.count("BEGIN:VEVENT") == body.count("END:VEVENT") >= 3


# ---- demo mode ---------------------------------------------------------------

def test_demo_loads_matches_and_removes_cleanly():
    assert client.post("/api/demo").json() == {"researchers": 3, "opportunities": 8}
    assert client.get("/api/demo").json() == {"active": True}
    rs = client.get("/api/researchers").json()
    ms = client.get(f"/api/matches?profile=r:{rs[1]['id']}").json()
    assert ms and all(m["title"].startswith("[Demo]") for m in ms) and any(m["verdict"] == "apply" or m["verdict"] == "consider" for m in ms)
    grad = next(m for m in ms if "Graduate Research Fellowship" in m["title"])
    assert grad["readiness"] is not None and any(r["status"] == "missing" for r in grad["requirements"])
    assert client.post("/api/demo").status_code == 200  # reload is idempotent
    assert client.delete("/api/demo").json()["removed"] == 11
    assert client.get("/api/researchers").json() == [] and client.get("/api/lab").json()["name"] == ""
    assert client.get("/api/opportunities").json() == []


def test_demo_refuses_to_overwrite_real_profile():
    client.put("/api/lab", json={"name": "My Real Lab", "research_areas": ["x"]})
    assert client.post("/api/demo").status_code == 409


def test_database_is_safe_under_concurrent_requests():
    """The Settings page fires several requests at once; a shared SQLite connection used to raise InterfaceError."""
    from concurrent.futures import ThreadPoolExecutor

    from fundiq import store

    def work(i: int) -> str:
        store.set_setting(f"k{i % 5}", str(i))
        return store.get_setting(f"k{i % 5}") or ""

    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(work, range(400)))
    assert len(results) == 400 and all(results)
