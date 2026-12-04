from fastapi import APIRouter

from app.clients import fetch_active_alerts

router = APIRouter()


def simplify_alert(a: dict) -> dict:
    labels, annotations = a.get("labels", {}), a.get("annotations", {})
    return {
        "name": labels.get("alertname", "unknown"),
        "severity": labels.get("severity", "unknown"),
        "namespace": labels.get("namespace", "unknown"),
        "summary": annotations.get("summary", ""),
        "description": annotations.get("description", ""),
        "starts_at": a.get("startsAt"),
        "state": a.get("status", {}).get("state"),
    }


def count_by_severity(alerts: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for a in alerts:
        counts[a["severity"]] = counts.get(a["severity"], 0) + 1
    return counts


@router.get("/active")
async def active_alerts():
    """Currently firing alerts, critical first."""
    alerts = [simplify_alert(a) for a in await fetch_active_alerts()]
    alerts.sort(key=lambda x: (x["severity"] != "critical", x["starts_at"] or ""))
    return {"alerts": alerts, "total": len(alerts)}


@router.get("/summary")
async def alert_summary():
    """Count of active alerts grouped by severity."""
    counts = count_by_severity([simplify_alert(a) for a in await fetch_active_alerts()])
    return {"total": sum(counts.values()), "by_severity": counts}
