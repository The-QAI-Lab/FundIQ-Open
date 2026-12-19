import pytest


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("FUNDIQ_DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("FUNDIQ_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("SIMPLER_GRANTS_API_KEY", raising=False)
    yield
