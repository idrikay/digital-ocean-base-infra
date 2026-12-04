import httpx
import respx


@respx.mock
def test_cpu_builds_namespaced_query(client):
    route = respx.get("http://vm.test/api/v1/query").mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "result": [
                        {"metric": {"pod": "a", "namespace": "apps"}, "value": [0, "0.10"]},
                        {"metric": {"pod": "b", "namespace": "apps"}, "value": [0, "0.50"]},
                    ]
                },
            },
        )
    )

    body = client.get("/api/metrics/cpu", params={"namespace": "apps"}).json()

    assert 'namespace="apps"' in route.calls.last.request.url.params["query"]
    assert [p["pod"] for p in body["cpu"]] == ["b", "a"]  # sorted by usage


def test_namespace_injection_is_rejected(client):
    resp = client.get("/api/metrics/memory", params={"namespace": 'apps"} or vector(1) #'})
    assert resp.status_code == 422


@respx.mock
def test_victoriametrics_down_returns_502(client):
    respx.get("http://vm.test/api/v1/query").mock(side_effect=httpx.ConnectError("boom"))
    assert client.get("/api/metrics/availability").status_code == 502


@respx.mock
def test_alert_summary_counts_by_severity(client):
    respx.get("http://am.test/api/v2/alerts").mock(
        return_value=httpx.Response(
            200,
            json=[
                {"labels": {"alertname": "A", "severity": "critical"}, "annotations": {}},
                {"labels": {"alertname": "B", "severity": "warning"}, "annotations": {}},
                {"labels": {"alertname": "C", "severity": "warning"}, "annotations": {}},
            ],
        )
    )
    assert client.get("/api/alerts/summary").json() == {
        "total": 3,
        "by_severity": {"critical": 1, "warning": 2},
    }
