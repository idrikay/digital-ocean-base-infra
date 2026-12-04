from app.routers.runbooks import parse_frontmatter

RUNBOOK = """---
id: webapp-down
title: WebApp is down
severity: critical
alerts:
  - WebAppDown
keywords:
  - probe failed
  - 502
---
# Runbook body
"""


def test_parse_frontmatter():
    meta, body = parse_frontmatter(RUNBOOK)
    assert meta["id"] == "webapp-down"
    assert meta["alerts"] == ["WebAppDown"]
    assert meta["keywords"] == ["probe failed", "502"]
    assert body == "# Runbook body"


def test_parse_frontmatter_without_header():
    meta, body = parse_frontmatter("# just markdown")
    assert meta == {}
    assert body == "# just markdown"


def test_match_ranks_alert_name_highest(client, settings_env):
    (settings_env["runbooks"] / "WebAppDown.md").write_text(RUNBOOK)
    (settings_env["runbooks"] / "Other.md").write_text(
        RUNBOOK.replace("webapp-down", "other").replace("WebAppDown", "SomethingElse")
    )

    body = client.post("/api/runbooks/match", params={"text": "WebAppDown fired: probe failed"}).json()

    assert body["total_matches"] == 2
    assert body["matches"][0]["id"] == "webapp-down"
    assert body["matches"][0]["score"] > body["matches"][1]["score"]


def test_list_and_get_runbook(client, settings_env):
    (settings_env["runbooks"] / "WebAppDown.md").write_text(RUNBOOK)
    assert client.get("/api/runbooks/").json()["total"] == 1
    assert client.get("/api/runbooks/WebAppDown.md").json()["title"] == "WebApp is down"
    assert client.get("/api/runbooks/missing.md").status_code == 404
