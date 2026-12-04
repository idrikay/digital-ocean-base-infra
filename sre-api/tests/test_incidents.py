from types import SimpleNamespace as NS

from app.routers.incidents import analyse_deployments, analyse_pods, health_score


def _pod(name, phase="Running", restarts=0, last_reason=None):
    last_state = NS(terminated=NS(reason=last_reason)) if last_reason else NS(terminated=None)
    return NS(
        metadata=NS(name=name, namespace="apps"),
        status=NS(phase=phase, container_statuses=[NS(name="app", restart_count=restarts, last_state=last_state)]),
    )


def test_analyse_pods_flags_failures_ooms_and_restarts():
    result = analyse_pods(
        [
            _pod("ok"),
            _pod("failed", phase="Failed"),
            _pod("oom", restarts=2, last_reason="OOMKilled"),
            _pod("flappy", restarts=7),
        ]
    )
    assert [p["name"] for p in result["failing"]] == ["failed"]
    assert [p["pod"] for p in result["oom_killed"]] == ["oom"]
    assert [p["pod"] for p in result["high_restarts"]] == ["flappy"]


def test_analyse_deployments_detects_degraded():
    deps = [
        NS(metadata=NS(name="good", namespace="apps"), spec=NS(replicas=2), status=NS(ready_replicas=2)),
        NS(metadata=NS(name="bad", namespace="apps"), spec=NS(replicas=2), status=NS(ready_replicas=None)),
    ]
    assert [d["name"] for d in analyse_deployments(deps)["degraded"]] == ["bad"]


def test_health_score_levels():
    empty_pods = {"failing": [], "oom_killed": [], "high_restarts": []}
    empty_deps = {"degraded": []}
    assert health_score(empty_pods, empty_deps, {}) == "healthy"
    assert health_score(empty_pods, empty_deps, {"warning": 2}) == "degraded"
    assert health_score(empty_pods, empty_deps, {"critical": 2}) == "critical"
