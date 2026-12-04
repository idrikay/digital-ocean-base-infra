---
id: pod-oomkilled
title: Pod killed due to out of memory (OOMKilled)
severity: high
alerts: []
keywords:
  - oomkilled
  - oom
  - out of memory
  - memory limit
  - memory exceeded
  - killed
  - restart
  - crashloop
  - memory pressure
  - container killed
---

# Runbook: Pod OOMKilled

**Summary:** A container was killed by the kernel because it exceeded its memory limit.

---

## 1. Identify OOMKilled pods

```bash
kubectl get pods -A | grep -v Running
kubectl describe pod <pod-name> -n <namespace> | grep -A5 "Last State"
```

Look for `Reason: OOMKilled`.

---

## 2. Check current memory usage

```bash
kubectl top pods -n <namespace>
kubectl top nodes
```

---

## 3. Check memory limits

```bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.containers[*].resources}'
```

---

## 4. Check recent memory trend in Grafana

```promql
container_memory_working_set_bytes{pod="<pod-name>"}
```

If memory was growing steadily → likely a memory leak.  
If memory spiked suddenly → likely a traffic burst or large job.

---

## 5. Immediate fix — increase memory limit

```bash
kubectl set resources deployment/<deployment-name> \
  -n <namespace> \
  --limits=memory=512Mi \
  --requests=memory=256Mi
```

Or edit the deployment directly:

```bash
kubectl edit deployment <deployment-name> -n <namespace>
```

---

## 6. Long-term fix

- Profile the application for memory leaks
- Add memory usage alerts before the limit is hit (e.g. alert at 80% of limit)
- Consider horizontal scaling instead of vertical scaling