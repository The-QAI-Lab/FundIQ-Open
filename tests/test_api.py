import httpx
from fastapi.testclient import TestClient

from fundiq import store
from fundiq.app import app
from fundiq.schemas import LLMSettings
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
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    me = pathlib.Path(__file__).resolve()
    for f in root.rglob("*"):
        if f.is_file() and f != me and f.suffix in {".py", ".js", ".html", ".md", ".json", ".yml", ".toml", ".css", ".txt", ".svg"} \
                and not any(p in f.parts for p in (".git", "fundiq.egg-info", ".pytest_cache", ".venv")):
            assert "athena" not in f.read_text(encoding="utf-8", errors="ignore").lower(), f
