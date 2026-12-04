from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from kubernetes.client.exceptions import ApiException

from app.clients import apps_v1, core_v1, fetch_active_alerts, query_vm
from app.routers.alerts import count_by_severity, simplify_alert

router = APIRouter()

RESTART_WARNING_THRESHOLD = 5


def _list_cluster_state() -> tuple[list, list]:
    pods = core_v1().list_pod_for_all_namespaces().items
    deployments = apps_v1().list_deployment_for_all_namespaces().items
    return pods, deployments


def analyse_pods(pods: list) -> dict:
    failing, oom_killed, high_restarts = [], [], []
    for pod in pods:
        phase = pod.status.phase or "Unknown"
        if phase in ("Failed", "Unknown"):
            failing.append({"name": pod.metadata.name, "namespace": pod.metadata.namespace, "phase": phase})

        for cs in pod.status.container_statuses or []:
            entry = {
                "pod": pod.metadata.name,
                "namespace": pod.metadata.namespace,
                "container": cs.name,
                "restarts": cs.restart_count,
            }
            terminated = cs.last_state.terminated if cs.last_state else None
            if terminated and terminated.reason == "OOMKilled":
                oom_killed.append(entry)
            if cs.restart_count >= RESTART_WARNING_THRESHOLD:
                high_restarts.append(entry)

    return {"total": len(pods), "failing": failing, "oom_killed": oom_killed, "high_restarts": high_restarts}


def analyse_deployments(deployments: list) -> dict:
    degraded = [
        {
            "name": d.metadata.name,
            "namespace": d.metadata.namespace,
            "desired": d.spec.replicas or 0,
            "ready": d.status.ready_replicas or 0,
        }
        for d in deployments
        if (d.status.ready_replicas or 0) < (d.spec.replicas or 0)
    ]
    return {"total": len(deployments), "degraded": degraded}


def health_score(pods: dict, deployments: dict, alert_counts: dict) -> str:
    """Simple weighted heuristic: healthy / degraded / critical."""
    issues = (
        len(pods["failing"]) * 3
        + len(pods["oom_killed"]) * 2
        + len(deployments["degraded"]) * 2
        + len(pods["high_restarts"])
        + alert_counts.get("critical", 0) * 3
        + alert_counts.get("warning", 0)
    )
    if issues == 0:
        return "healthy"
    return "degraded" if issues <= 3 else "critical"


@router.get("/summary")
async def incident_summary():
    """
    Single-call snapshot of cluster health: pods, OOMKills, deployment health,
    top resource consumers, availability and active alerts.
    """
    try:
        raw_pods, raw_deps = await run_in_threadpool(_list_cluster_state)
    except ApiException as e:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {e.reason}") from e

    pods = analyse_pods(raw_pods)
    deployments = analyse_deployments(raw_deps)

    top_cpu = [
        {
            "pod": r["metric"].get("pod", "unknown"),
            "namespace": r["metric"].get("namespace", "unknown"),
            "cpu_cores": round(float(r["value"][1]), 4),
        }
        for r in await query_vm(
            'topk(5, sum(rate(container_cpu_usage_seconds_total{container!=""}[5m])) by (pod, namespace))'
        )
    ]
    top_memory = [
        {
            "pod": r["metric"].get("pod", "unknown"),
            "namespace": r["metric"].get("namespace", "unknown"),
            "memory_mb": round(float(r["value"][1]) / 1024 / 1024, 2),
        }
        for r in await query_vm('topk(5, sum(container_memory_working_set_bytes{container!=""}) by (pod, namespace))')
    ]
    availability = [
        {
            "instance": r["metric"].get("instance", "unknown"),
            "availability_pct": round(float(r["value"][1]), 2),
        }
        for r in await query_vm("avg_over_time(probe_success[24h]) * 100")
    ]

    # Alertmanager being down should degrade the snapshot, not fail it.
    try:
        alerts = [simplify_alert(a) for a in await fetch_active_alerts()]
    except HTTPException:
        alerts = []
    alert_counts = count_by_severity(alerts)

    return {
        "health": health_score(pods, deployments, alert_counts),
        "alerts": {"total": len(alerts), "by_severity": alert_counts, "firing": alerts},
        "pods": pods,
        "deployments": deployments,
        "resources": {"top_cpu": top_cpu, "top_memory": top_memory},
        "availability": availability,
    }
