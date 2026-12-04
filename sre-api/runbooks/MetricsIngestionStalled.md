---
id: metrics-ingestion-stalled
title: Metrics ingestion stalled
severity: critical
alerts:
  - MetricsIngestionStalled
  - Watchdog
keywords:
  - no data
  - remote_write
  - prometheus down
  - victoriametrics
  - ingestion
  - heartbeat
  - dead man's switch
---

# Runbook: MetricsIngestionStalled

**Severity:** Critical  
**Alert:** `absent_over_time(up[10m])`: VictoriaMetrics has received no samples for 10 minutes  
**Meaning:** Dashboards and SLO alerts are blind. Every other alert is unreliable until this is fixed.

> If the **external heartbeat monitor** paged instead (the Watchdog pings stopped), the problem is
> further downstream: vmalert, VictoriaMetrics or Alertmanager. Go straight to Step 3.

---

## 1. Is Prometheus running?

```bash
kubectl -n monitoring get pods -l app=prometheus-server
kubectl -n monitoring logs deploy/prometheus-server --tail=100
```

`CrashLoopBackOff` with `OOMKilled` → raise the memory limit in `workloads/prometheus-workload.yaml`.
A config error in the logs → check the last change to `config/prometheus.yml` and run
`promtool check config` on it.

## 2. Is remote_write failing?

```bash
kubectl -n monitoring port-forward deploy/prometheus-server 9090:9090
# In the UI or via the API:
#   rate(prometheus_remote_storage_samples_failed_total[5m])
#   prometheus_remote_storage_highest_timestamp_in_seconds - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Failed samples or growing lag → VictoriaMetrics is unreachable or rejecting writes. Continue to Step 3.

## 3. Is VictoriaMetrics healthy?

```bash
kubectl -n monitoring get pods -l app=victoria-metrics
kubectl -n monitoring logs deploy/victoria-metrics --tail=100
kubectl -n monitoring get pvc
```

A full disk shows up as write errors in the logs: expand the PVC or lower `-retentionPeriod`.

## 4. Are vmalert and Alertmanager up?

```bash
kubectl -n monitoring get pods -l 'app in (vmalert,alertmanager)'
kubectl -n monitoring logs deploy/vmalert --tail=50
kubectl -n monitoring logs deploy/alertmanager --tail=50
```

Alertmanager failing to load its config usually means a missing key in the `alertmanager-secrets`
Secret (`telegram-bot-token`, `webhook-token`, `heartbeat-url`).

## 5. Verify recovery

The alert resolves once `up` samples reach VictoriaMetrics again. The heartbeat monitor should show
pings resuming within a couple of minutes.
