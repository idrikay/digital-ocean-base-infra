from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException

from app.clients import apps_v1, core_v1, validate_namespace

router = APIRouter()

# Handlers are plain `def`: FastAPI runs them in a worker thread, so the
# blocking Kubernetes client never stalls the event loop.


@router.get("/status")
def pod_status(namespace: str = "default"):
    """All pods in a namespace with their phase and conditions."""
    try:
        pods = core_v1().list_namespaced_pod(namespace=validate_namespace(namespace))
    except ApiException as e:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {e.reason}") from e

    result = [
        {
            "name": pod.metadata.name,
            "namespace": pod.metadata.namespace,
            "phase": pod.status.phase,
            "conditions": [{"type": c.type, "status": c.status} for c in (pod.status.conditions or [])],
            "node": pod.spec.node_name,
        }
        for pod in pods.items
    ]
    return {"pods": result, "total": len(result)}


@router.get("/restarts")
def pod_restarts(namespace: str = "default", min_restarts: int = 1):
    """Containers with restart count >= min_restarts, flagging OOMKills."""
    try:
        pods = core_v1().list_namespaced_pod(namespace=validate_namespace(namespace))
    except ApiException as e:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {e.reason}") from e

    result = []
    for pod in pods.items:
        for cs in pod.status.container_statuses or []:
            if cs.restart_count < min_restarts:
                continue
            terminated = cs.last_state.terminated if cs.last_state else None
            last_reason = terminated.reason if terminated else None
            result.append(
                {
                    "pod": pod.metadata.name,
                    "namespace": pod.metadata.namespace,
                    "container": cs.name,
                    "restarts": cs.restart_count,
                    "oom_killed": last_reason == "OOMKilled",
                    "last_reason": last_reason,
                }
            )
    result.sort(key=lambda x: x["restarts"], reverse=True)
    return {"containers": result, "total": len(result)}


@router.get("/deployments")
def deployments(namespace: str = "default"):
    """Deployments with replica counts and rollout conditions."""
    try:
        deps = apps_v1().list_namespaced_deployment(namespace=validate_namespace(namespace))
    except ApiException as e:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {e.reason}") from e

    result = []
    for d in deps.items:
        conditions = {c.type: c.status for c in (d.status.conditions or [])}
        containers = d.spec.template.spec.containers
        result.append(
            {
                "name": d.metadata.name,
                "namespace": d.metadata.namespace,
                "desired": d.spec.replicas,
                "ready": d.status.ready_replicas or 0,
                "available": d.status.available_replicas or 0,
                "unavailable": d.status.unavailable_replicas or 0,
                "available_condition": conditions.get("Available"),
                "progressing_condition": conditions.get("Progressing"),
                "image": containers[0].image if containers else None,
            }
        )
    return {"deployments": result, "total": len(result)}
