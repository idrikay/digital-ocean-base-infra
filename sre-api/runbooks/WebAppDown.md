---
id: webapp-down
title: WebApp is down
severity: critical
alerts:
  - WebAppDown
keywords:
  - down
  - probe_success
  - unreachable
  - site down
  - blackbox
  - http 0
  - connection refused
  - timeout
  - ingress
  - crashloopbackoff
  - nginx
---

# Runbook: WebAppDown

**Severity:** Critical  
**Alert:** `probe_success{job="webapp"} == 0` for 10 minutes  
**Meaning:** The blackbox exporter cannot reach https://app.example.com

---

## 1. Verify the alert is real

```bash
curl -o /dev/null -s -w "%{http_code} %{time_total}s\n" https://app.example.com

kubectl run curl-test --image=curlimages/curl --rm -it --restart=Never -- \
  curl -o /dev/null -s -w "%{http_code}" https://app.example.com
```

If curl returns 200 from outside but the alert is still firing, the issue is with the blackbox exporter itself — see Step 5.

---

## 2. Check pod health

```bash
kubectl get pods -n <your-app-namespace>
kubectl describe pod -n <your-app-namespace> -l app=<your-app-label>
```

Look for: `CrashLoopBackOff`, `OOMKilled`, `Pending`, `Error`

---

## 3. Check recent deployments

```bash
kubectl rollout history deployment/<your-deployment> -n <your-app-namespace>
```

If a deployment happened in the last 30 minutes, roll it back:

```bash
kubectl rollout undo deployment/<your-deployment> -n <your-app-namespace>
kubectl rollout status deployment/<your-deployment> -n <your-app-namespace>
```

---

## 4. Check ingress and nginx

```bash
kubectl get ingress -n <your-app-namespace>
kubectl get pods -n ingress-nginx
kubectl logs -n ingress-nginx -l app.kubernetes.io/name=ingress-nginx --tail=50
```

---

## 5. Check the blackbox exporter itself

```bash
kubectl get pods -n monitoring -l app=prometheus-blackbox-exporter
kubectl port-forward svc/prometheus-blackbox-exporter 9115:9115 -n monitoring
curl "http://localhost:9115/probe?target=https://app.example.com&module=http_2xx_3xx"
```

Look for `probe_success 0` and `probe_http_status_code` to identify the failure reason.

---

## 6. Check DigitalOcean status

If everything looks healthy in the cluster, check https://status.digitalocean.com for regional outages.

---

## Resolution

```promql
probe_success{job="webapp"}
```

Document the incident in `/reports/` with timeline and root cause.