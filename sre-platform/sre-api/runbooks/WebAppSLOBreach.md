---
id: webapp-slo-breach
title: SLO error budget breach or burn rate alert
severity: warning
alerts:
  - WebAppSLOBreach
  - WebAppFastBurn
  - WebAppSlowBurn
keywords:
  - slo
  - slo breach
  - error budget
  - burn rate
  - availability
  - fast burn
  - slow burn
  - probe_success
  - 99%
  - budget exhausted
---

# Runbook: WebAppSLOBreach / FastBurn / SlowBurn

**Severity:** Warning (SLOBreach, SlowBurn) / Critical (FastBurn)

---

## 1. Check current error budget

```promql
((job:probe_success:rate30d{job="webapp"} - 0.99) / 0.01) * 100

(1 - job:probe_success:rate1h{job="webapp"}) / (1 - 0.99)
```

---

## 2. Find when failures started

```promql
probe_success{job="webapp"}
```

Check Grafana → Probe Success Over Time and zoom into the failure window.

---

## 3. Correlate with deployments

```bash
kubectl rollout history deployment/<your-deployment> -n <your-app-namespace>
kubectl rollout undo deployment/<your-deployment> -n <your-app-namespace>
```

---

## 4. Assess impact

| Burn Rate | Meaning | Action |
|-----------|---------|--------|
| > 14.4x | Budget gone in < 2h | Page on-call, immediate fix |
| > 6x | Budget gone in < 5 days | Fix within hours |
| > 1x | Burning faster than allowed | Investigate today |
| < 1x | On track | Monitor |

---

## 5. Decide: fix or freeze

If the burn rate is high and no immediate fix is available, freeze deployments until availability recovers.

---

## Resolution

```promql
(1 - avg_over_time(probe_success{job="webapp"}[1h])) / (1 - 0.99)
```

Value should be below 1.0.