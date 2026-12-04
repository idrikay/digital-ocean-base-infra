from tests.conftest import AUTH


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_list_reports_newest_first(client, settings_env):
    for name in ("20260101_000000_Older.txt", "20260102_000000_Newer_Alert.txt"):
        (settings_env["reports"] / name).write_text("report")

    body = client.get("/api/reports/").json()

    assert body["total"] == 2
    assert body["reports"][0]["filename"] == "20260102_000000_Newer_Alert.txt"
    assert body["reports"][0]["alert_name"] == "Newer Alert"
    assert body["reports"][0]["timestamp"] == "2026-01-02T00:00:00Z"


def test_latest_report(client, settings_env):
    (settings_env["reports"] / "20260102_000000_X.txt").write_text("latest content")
    assert client.get("/api/reports/latest/report").json()["content"] == "latest content"


def test_report_rejects_path_traversal(client):
    assert client.get("/api/reports/..secret").status_code == 400
    assert client.get("/api/reports/%2E%2E%2Fetc%2Fpasswd").status_code in (400, 404)


def test_postmortem_generate_rejects_path_traversal(client):
    resp = client.post("/api/postmortems/generate", params={"report_filename": "../../etc/passwd"}, headers=AUTH)
    assert resp.status_code == 400


def test_postmortem_generate_missing_report(client):
    resp = client.post(
        "/api/postmortems/generate", params={"report_filename": "20260101_000000_Nope.txt"}, headers=AUTH
    )
    assert resp.status_code == 404


def test_postmortem_generate_requires_token(client):
    resp = client.post("/api/postmortems/generate", params={"report_filename": "x.txt"})
    assert resp.status_code == 401
