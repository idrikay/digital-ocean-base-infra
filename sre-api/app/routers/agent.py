"""LLM incident-investigation agent.

Alertmanager POSTs to /api/agent/investigate. The handler returns immediately
and a background task runs a tool-calling loop with Claude: the model calls
read-only SRE API endpoints, then writes an incident report. The report is
saved to disk, sent to Telegram, annotated in Grafana, and turned into a
blameless postmortem.
"""

import html
import json
import logging
import os
from datetime import UTC, datetime

import anthropic
import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from app.auth import auth_header, require_webhook_token
from app.config import get_settings

router = APIRouter()
log = logging.getLogger(__name__)

TELEGRAM_MAX_CHARS = 4000  # Telegram hard limit is 4096

SYSTEM_PROMPT = """You are an SRE incident investigation agent.
You investigate Kubernetes cluster issues by calling the available tools.
Always start with get_incident_summary to get a full picture, then drill down
into specific areas based on what you find. Use at most 4 tool calls, then
produce a concise incident report in exactly this format:

INCIDENT REPORT — <alert name>
Severity: <severity>
Time: <timestamp, UTC>

SUMMARY
A 2-3 sentence description of what is happening.

FINDINGS
- Bullet points of specific issues found

HEALTH
Overall cluster health status.

LIKELY CAUSE
Your hypothesis about the root cause.

RECOMMENDED ACTIONS
1. Numbered list of actions to take

Keep the report under 400 words. Be specific with pod names, namespaces, and numbers."""

# ---------------------------------------------------------------------------
# Tools exposed to the model — each maps to a read-only SRE API endpoint
# ---------------------------------------------------------------------------
TOOLS = [
    {
        "name": "get_incident_summary",
        "description": "Full snapshot of cluster health: pod status, OOMKills, degraded deployments, "
        "top resource consumers, active alerts, and availability.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_pod_restarts",
        "description": "Pods with high restart counts and OOMKills in a specific namespace.",
        "input_schema": {
            "type": "object",
            "properties": {
                "namespace": {"type": "string", "description": "Kubernetes namespace to check"},
                "min_restarts": {"type": "integer", "description": "Minimum restart count", "default": 1},
            },
            "required": ["namespace"],
        },
    },
    {
        "name": "get_active_alerts",
        "description": "Currently firing alerts from Alertmanager.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_metrics",
        "description": "CPU or memory usage for pods in a specific namespace.",
        "input_schema": {
            "type": "object",
            "properties": {
                "namespace": {"type": "string", "description": "Kubernetes namespace to check"},
                "metric": {"type": "string", "enum": ["cpu", "memory"], "description": "Which metric to fetch"},
            },
            "required": ["namespace", "metric"],
        },
    },
]


def _tool_request(name: str, inputs: dict) -> tuple[str, dict]:
    """Map a tool call to (path, query params) on the SRE API."""
    if name == "get_incident_summary":
        return "/api/incidents/summary", {}
    if name == "get_pod_restarts":
        return "/api/pods/restarts", {
            "namespace": inputs["namespace"],
            "min_restarts": inputs.get("min_restarts", 1),
        }
    if name == "get_active_alerts":
        return "/api/alerts/active", {}
    if name == "get_metrics":
        return f"/api/metrics/{inputs['metric']}", {"namespace": inputs["namespace"]}
    raise ValueError(f"Unknown tool: {name}")


async def execute_tool(name: str, inputs: dict) -> str:
    """Run a tool call. Errors are returned to the model as JSON, not raised."""
    try:
        path, params = _tool_request(name, inputs)
        async with httpx.AsyncClient(base_url=get_settings().sre_api_base, timeout=15) as client:
            resp = await client.get(path, params=params)
            resp.raise_for_status()
            return json.dumps(resp.json(), indent=2)
    except (ValueError, KeyError, httpx.HTTPError) as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------
async def run_agent(alert_payload: dict, llm: anthropic.AsyncAnthropic | None = None) -> str:
    """Run the tool-calling loop until the model produces a final report."""
    settings = get_settings()
    llm = llm or anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    labels = alert_payload.get("commonLabels", {})
    alert_name = labels.get("alertname", "Unknown")
    severity = labels.get("severity", "unknown")
    summary = alert_payload.get("commonAnnotations", {}).get("summary", "No summary provided")
    now = datetime.now(UTC).isoformat(timespec="seconds")

    messages: list[dict] = [
        {
            "role": "user",
            "content": f"Alert received at {now}: {alert_name} (severity: {severity})\n"
            f"Summary: {summary}\n\nPlease investigate and produce an incident report.",
        }
    ]

    for _ in range(settings.agent_max_iterations):
        response = await llm.messages.create(
            model=settings.anthropic_model,
            max_tokens=1500,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            text = "".join(b.text for b in response.content if b.type == "text").strip()
            return text or "Agent returned an empty report."

        tool_results = [
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": await execute_tool(block.name, block.input),
            }
            for block in response.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": tool_results})

    return f"Agent did not produce a report within {settings.agent_max_iterations} iterations."


# ---------------------------------------------------------------------------
# Side effects: persist, notify, annotate
# ---------------------------------------------------------------------------
def save_report(report: str, alert_name: str) -> str:
    reports_dir = get_settings().reports_dir
    os.makedirs(reports_dir, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in alert_name)
    filename = f"{timestamp}_{safe_name}.txt"
    with open(os.path.join(reports_dir, filename), "w") as f:
        f.write(report)
    return filename


def format_telegram(text: str) -> str:
    """Escape for Telegram's HTML parse mode and stay under the size limit."""
    escaped = html.escape(text)
    if len(escaped) > TELEGRAM_MAX_CHARS:
        escaped = escaped[: TELEGRAM_MAX_CHARS - 20] + "\n…(truncated)"
    return escaped


async def send_telegram(message_html: str) -> None:
    settings = get_settings()
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            url,
            json={
                "chat_id": settings.telegram_chat_id,
                "text": message_html,
                "parse_mode": "HTML",
            },
        )
        if resp.is_error:
            log.warning("Telegram send failed: %s %s", resp.status_code, resp.text[:200])


async def post_grafana_annotation(alert_name: str) -> None:
    settings = get_settings()
    if not settings.grafana_api_key:
        return
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            f"{settings.grafana_url}/api/annotations",
            headers={"Authorization": f"Bearer {settings.grafana_api_key}"},
            json={
                "text": f"Incident: {alert_name} — investigated by SRE agent",
                "tags": ["incident", "sre-agent", alert_name],
                "time": int(datetime.now(UTC).timestamp() * 1000),
            },
        )


async def investigate_and_report(alert_payload: dict) -> None:
    alert_name = alert_payload.get("commonLabels", {}).get("alertname", "Unknown")
    try:
        report = await run_agent(alert_payload)
        filename = save_report(report, alert_name)
        await send_telegram(format_telegram(report))
        await post_grafana_annotation(alert_name)

        async with httpx.AsyncClient(base_url=get_settings().sre_api_base, timeout=90) as client:
            await client.post(
                "/api/postmortems/generate",
                params={"report_filename": filename},
                headers=auth_header(),
            )
    except Exception as e:  # background task: report the failure instead of dying silently
        log.exception("Investigation failed for %s", alert_name)
        await send_telegram(
            f"⚠️ SRE agent failed to investigate <b>{html.escape(alert_name)}</b>: {html.escape(str(e))}"
        )


# ---------------------------------------------------------------------------
# POST /api/agent/investigate — Alertmanager webhook receiver
# ---------------------------------------------------------------------------
@router.post("/investigate", dependencies=[Depends(require_webhook_token)])
async def investigate(request: Request, background_tasks: BackgroundTasks):
    """Accept an Alertmanager webhook, return 200 immediately, investigate in the background."""
    try:
        payload = await request.json()
    except ValueError as e:
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from e

    if payload.get("status") != "firing":
        return {"status": "ignored", "reason": "not firing"}

    background_tasks.add_task(investigate_and_report, payload)
    return {"status": "accepted", "alerts": len(payload.get("alerts", []))}
