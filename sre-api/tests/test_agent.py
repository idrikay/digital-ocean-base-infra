from types import SimpleNamespace as NS

import httpx
import respx

from app.routers import agent
from tests.conftest import AUTH


class FakeLLM:
    """Scripted stand-in for anthropic.AsyncAnthropic."""

    def __init__(self, responses):
        self._responses = iter(responses)
        self.calls = []
        self.messages = self

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return next(self._responses)


def _tool_use(name, inputs, id_="tool_1"):
    return NS(stop_reason="tool_use", content=[NS(type="tool_use", id=id_, name=name, input=inputs)])


def _final(text):
    return NS(stop_reason="end_turn", content=[NS(type="text", text=text)])


PAYLOAD = {
    "status": "firing",
    "commonLabels": {"alertname": "WebAppDown", "severity": "critical"},
    "commonAnnotations": {"summary": "probe failing"},
    "alerts": [{}],
}


@respx.mock
async def test_agent_calls_tool_then_returns_report():
    respx.get("http://sre-api.test/api/incidents/summary").mock(
        return_value=httpx.Response(200, json={"health": "critical"})
    )
    llm = FakeLLM([_tool_use("get_incident_summary", {}), _final("INCIDENT REPORT — WebAppDown")])

    report = await agent.run_agent(PAYLOAD, llm=llm)

    assert report == "INCIDENT REPORT — WebAppDown"
    # history: user prompt, assistant tool_use, user tool_result, assistant final
    tool_result = llm.calls[1]["messages"][2]["content"][0]
    assert tool_result["type"] == "tool_result"
    assert '"health": "critical"' in tool_result["content"]


async def test_agent_stops_after_max_iterations(monkeypatch):
    monkeypatch.setenv("AGENT_MAX_ITERATIONS", "2")
    agent.get_settings.cache_clear()

    async def fake_tool(name, inputs):
        return "{}"

    monkeypatch.setattr(agent, "execute_tool", fake_tool)
    llm = FakeLLM([_tool_use("get_active_alerts", {})] * 2)

    report = await agent.run_agent(PAYLOAD, llm=llm)

    assert "within 2 iterations" in report
    assert len(llm.calls) == 2


async def test_unknown_tool_returns_error_json():
    assert "Unknown tool" in await agent.execute_tool("rm_rf", {})


def test_format_telegram_escapes_and_truncates():
    assert agent.format_telegram("latency < 2s & rising") == "latency &lt; 2s &amp; rising"
    assert len(agent.format_telegram("x" * 10_000)) <= agent.TELEGRAM_MAX_CHARS


def test_save_report_sanitises_alert_name(settings_env):
    filename = agent.save_report("body", "Web App/Down")
    assert filename.endswith("_Web_App_Down.txt")
    assert (settings_env["reports"] / filename).read_text() == "body"


def test_webhook_ignores_resolved(client):
    assert (
        client.post("/api/agent/investigate", json={**PAYLOAD, "status": "resolved"}, headers=AUTH).json()["status"]
        == "ignored"
    )


def test_webhook_accepts_firing_and_schedules_investigation(client, monkeypatch):
    seen = []

    async def fake_investigate(payload):
        seen.append(payload["commonLabels"]["alertname"])

    monkeypatch.setattr(agent, "investigate_and_report", fake_investigate)
    resp = client.post("/api/agent/investigate", json=PAYLOAD, headers=AUTH)

    assert resp.json() == {"status": "accepted", "alerts": 1}
    assert seen == ["WebAppDown"]


def test_webhook_rejects_invalid_json(client):
    resp = client.post(
        "/api/agent/investigate",
        content=b"not json",
        headers={"content-type": "application/json", **AUTH},
    )
    assert resp.status_code == 400


def test_webhook_requires_bearer_token(client):
    assert client.post("/api/agent/investigate", json=PAYLOAD).status_code == 401
    wrong = {"Authorization": "Bearer nope"}
    assert client.post("/api/agent/investigate", json=PAYLOAD, headers=wrong).status_code == 401


def test_webhook_fails_closed_without_configured_token(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_TOKEN", "")
    agent.get_settings.cache_clear()
    assert client.post("/api/agent/investigate", json=PAYLOAD, headers=AUTH).status_code == 503
