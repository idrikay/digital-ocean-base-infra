"""Thin clients for VictoriaMetrics, Alertmanager and the Kubernetes API."""

import re
from functools import lru_cache

import httpx
from fastapi import HTTPException
from kubernetes import client, config

from app.config import get_settings

# RFC 1123 label — the only shape a Kubernetes namespace can have. Validating
# against it prevents PromQL injection through the `namespace` parameter.
_NAMESPACE_RE = re.compile(r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$")


def validate_namespace(namespace: str | None) -> str | None:
    if namespace is None:
        return None
    if not _NAMESPACE_RE.match(namespace):
        raise HTTPException(status_code=422, detail=f"Invalid namespace: {namespace!r}")
    return namespace


# ---------------------------------------------------------------------------
# VictoriaMetrics (Prometheus-compatible query API)
# ---------------------------------------------------------------------------
async def query_vm(promql: str) -> list:
    """Run an instant PromQL query and return the result vector."""
    url = f"{get_settings().victoria_metrics_url}/api/v1/query"
    async with httpx.AsyncClient(timeout=10) as c:
        try:
            resp = await c.get(url, params={"query": promql})
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"VictoriaMetrics query failed: {e}") from e
    data = resp.json()
    if data.get("status") != "success":
        raise HTTPException(status_code=502, detail=f"VictoriaMetrics error: {data}")
    return data["data"]["result"]


# ---------------------------------------------------------------------------
# Alertmanager
# ---------------------------------------------------------------------------
async def fetch_active_alerts() -> list:
    """Currently firing, non-silenced alerts from the Alertmanager v2 API."""
    url = f"{get_settings().alertmanager_url}/api/v2/alerts"
    async with httpx.AsyncClient(timeout=10) as c:
        try:
            resp = await c.get(url, params={"active": "true", "silenced": "false"})
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"Cannot reach Alertmanager: {e}") from e
    return resp.json()


# ---------------------------------------------------------------------------
# Kubernetes — in-cluster config, falling back to ~/.kube/config for local dev
# ---------------------------------------------------------------------------
@lru_cache
def _load_kube_config() -> None:
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()


def core_v1() -> client.CoreV1Api:
    _load_kube_config()
    return client.CoreV1Api()


def apps_v1() -> client.AppsV1Api:
    _load_kube_config()
    return client.AppsV1Api()
