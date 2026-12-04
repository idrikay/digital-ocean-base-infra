from fastapi import APIRouter

from app.clients import query_vm, validate_namespace

router = APIRouter()


def _ns_filter(namespace: str | None, label: str = "namespace") -> str:
    ns = validate_namespace(namespace)
    return f', {label}="{ns}"' if ns else ""


@router.get("/cpu")
async def cpu_usage(namespace: str | None = None):
    """CPU usage per pod, in cores (5m rate)."""
    query = (
        f'sum(rate(container_cpu_usage_seconds_total{{container!=""{_ns_filter(namespace)}}}[5m])) '
        "by (pod, namespace)"
    )
    pods = [
        {
            "pod": r["metric"].get("pod", "unknown"),
            "namespace": r["metric"].get("namespace", "unknown"),
            "cpu_cores": round(float(r["value"][1]), 4),
        }
        for r in await query_vm(query)
    ]
    pods.sort(key=lambda x: x["cpu_cores"], reverse=True)
    return {"cpu": pods}


@router.get("/memory")
async def memory_usage(namespace: str | None = None):
    """Working-set memory per pod, in MiB."""
    query = f'sum(container_memory_working_set_bytes{{container!=""{_ns_filter(namespace)}}}) ' "by (pod, namespace)"
    pods = [
        {
            "pod": r["metric"].get("pod", "unknown"),
            "namespace": r["metric"].get("namespace", "unknown"),
            "memory_mb": round(float(r["value"][1]) / 1024 / 1024, 2),
        }
        for r in await query_vm(query)
    ]
    pods.sort(key=lambda x: x["memory_mb"], reverse=True)
    return {"memory": pods}


@router.get("/availability")
async def availability():
    """24h blackbox probe success rate per monitored endpoint."""
    endpoints = [
        {
            "instance": r["metric"].get("instance", "unknown"),
            "job": r["metric"].get("job", "unknown"),
            "availability_pct": round(float(r["value"][1]), 2),
        }
        for r in await query_vm("avg_over_time(probe_success[24h]) * 100")
    ]
    endpoints.sort(key=lambda x: x["availability_pct"])
    return {"availability": endpoints}


@router.get("/errors")
async def error_rate(namespace: str | None = None):
    """HTTP 5xx rate from ingress-nginx, per ingress."""
    ns = _ns_filter(namespace, "exported_namespace")
    query = f'sum(rate(nginx_ingress_controller_requests{{status=~"5.."{ns}}}[5m])) by (ingress, exported_namespace)'
    services = [
        {
            "ingress": r["metric"].get("ingress", "unknown"),
            "namespace": r["metric"].get("exported_namespace", "unknown"),
            "errors_per_second": round(float(r["value"][1]), 4),
        }
        for r in await query_vm(query)
        if float(r["value"][1]) > 0
    ]
    services.sort(key=lambda x: x["errors_per_second"], reverse=True)
    return {"errors": services}
