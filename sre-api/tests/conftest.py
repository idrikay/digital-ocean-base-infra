import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture(autouse=True)
def settings_env(tmp_path, monkeypatch):
    """Point every directory at a temp folder and use fake service URLs."""
    reports = tmp_path / "reports"
    runbooks = tmp_path / "runbooks"
    reports.mkdir()
    runbooks.mkdir()
    monkeypatch.setenv("REPORTS_DIR", str(reports))
    monkeypatch.setenv("POSTMORTEMS_DIR", str(reports / "postmortems"))
    monkeypatch.setenv("RUNBOOKS_DIR", str(runbooks))
    monkeypatch.setenv("VICTORIA_METRICS_URL", "http://vm.test")
    monkeypatch.setenv("ALERTMANAGER_URL", "http://am.test")
    monkeypatch.setenv("SRE_API_BASE", "http://sre-api.test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("GRAFANA_API_KEY", "")
    monkeypatch.setenv("WEBHOOK_TOKEN", "test-token")
    get_settings.cache_clear()
    yield {"reports": reports, "runbooks": runbooks}
    get_settings.cache_clear()


AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def client():
    return TestClient(app)
