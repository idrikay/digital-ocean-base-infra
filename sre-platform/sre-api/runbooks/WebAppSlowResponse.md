---
id: webapp-slow-response
title: Slow response time or latency SLO breach
severity: warning
alerts:
  - WebAppSlowResponse
  - WebAppLatencySLOBreach
keywords:
  - slow
  - latency
  - response time
  - timeout
  - high latency
  - probe_duration
  - ttfb
  - dns slow
  - tls slow
  - cpu pressure
  - memory pressure
  - noisy neighbour
  - nginx latency
---

# Runbook: WebAppSlowResponse / LatencySLOBreach

**Severity:** Warning

---

## 1. Confirm the slowness

```bash
curl -o /dev/null -s -w "DNS: %{time_namelookup}s | Connect: %{time_connect}s | TLS: %{time_appconnect}s | TTFB: %{time_starttransfer}s | Total: %{time_total}s\n" \
  https://app.example.com
```

---

## 2. Check pod resource usage

```bash
kubectl top pods -n <your-app-namespace>
kubectl top nodes
```

---

## 3. Check nginx ingress latency

```promql
histogram_quantile(0.95,
  sum(rate(nginx_ingress_controller_request_duration_seconds_bucket{ingress="<your-ingress>"}[5m]))
  by (le)
)
```

---

## 4. Check for noisy neighbours

```bash
kubectl top pods -A --sort-by=cpu | head -20
kubectl top pods -A --sort-by=memory | head -20
```

If a pod is consuming excessive resources on the same node:

```bash
kubectl cordon <node>
kubectl drain <node> --ignore-daemonsets
```

---

## 5. Check DigitalOcean network latency

https://status.digitalocean.com

---

## Resolution

```promql
job:probe_duration_under2s:rate1h{job="webapp"} * 100
```

Should be above 95%.