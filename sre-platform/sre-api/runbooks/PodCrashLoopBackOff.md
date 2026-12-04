---
id: pod-crashloopbackoff
title: Pod in CrashLoopBackOff
severity: high
alerts: []
keywords:
  - crashloopbackoff
  - crash loop
  - crash
  - restarting
  - backoff
  - container crashed
  - exit code
  - pod restarting
  - failed to start
---

# Runbook: Pod CrashLoopBackOff

**Summary:** A pod is repeatedly crashing and restarting. Kubernetes backs off the restart interval exponentially.

---

## 1. Identify the pod

```bash
kubectl get pods -A | grep CrashLoop
kubectl describe pod <pod-name> -n <namespace>
```

Note the exit code — it often reveals the cause:
- `Exit Code 1` — application error
- `Exit Code 137` — OOMKilled (signal 9)
- `Exit Code 139` — segfault
- `Exit Code 143` — graceful termination timeout (signal 15)

---

## 2. Check logs

```bash
# Current logs
kubectl logs <pod-name> -n <namespace>

# Previous container logs (before last crash)
kubectl logs <pod-name> -n <namespace> --previous
```

---

## 3. Check events

```bash
kubectl get events -n <namespace> --sort-by='.lastTimestamp' | tail -20
```

---

## 4. Check resource limits

```bash
kubectl top pod <pod-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace> | grep -A10 Limits
```

---

## 5. Common causes and fixes

**Missing environment variable or secret:**
```bash
kubectl exec -it <pod-name> -n <namespace> -- env | grep <VAR_NAME>
kubectl get secret <secret-name> -n <namespace>
```

**Config file not found:**
```bash
kubectl exec -it <pod-name> -n <namespace> -- ls /etc/config/
```

**Database connection failing:**
Check if dependent services are running and reachable from the pod.

---

## 6. Temporary fix — buy time

```bash
# Scale down to stop the crash loop
kubectl scale deployment <deployment-name> -n <namespace> --replicas=0

# Fix the issue, then scale back up
kubectl scale deployment <deployment-name> -n <namespace> --replicas=1
```