---
id: pod-stuck-terminating
title: Pod stuck in Terminating state
severity: medium
alerts: []
keywords:
  - terminating
  - finalizer
  - stuck
  - drain
  - kubectl drain
  - unresponsive
  - deletion
  - undeletable
  - custom finalizer
  - controller crashed
  - pod not deleting
---

# Runbook: Pod stuck in Terminating state

**Summary:** A pod with a custom finalizer never completed termination, blocking kubectl drain or namespace deletion.

---

## 1. Identify stuck pods

```bash
kubectl get pods --all-namespaces | grep Terminating
kubectl get pods --all-namespaces -o wide | grep Terminating
```

---

## 2. Check for finalizers

```bash
kubectl describe pod <pod-name> -n <namespace> | grep Finalizers
```

If finalizers are present, the pod is waiting for a controller to remove them.

---

## 3. Check if the controller is running

```bash
# Find which controller manages the finalizer
kubectl get pods -A | grep <controller-name>
kubectl logs <controller-pod> -n <namespace> --tail=50
```

If the controller has crashed, that's the root cause.

---

## 4. Fix — force remove finalizers

```bash
kubectl patch pod <pod-name> -n <namespace> \
  -p '{"metadata":{"finalizers":[]}}' --type=merge
```

The pod will be deleted immediately after finalizers are cleared.

---

## 5. If the namespace itself is stuck terminating

```bash
kubectl get namespace <namespace> -o json | \
  jq '.spec.finalizers = []' | \
  kubectl replace --raw "/api/v1/namespaces/<namespace>/finalize" -f -
```

---

## Lessons Learned

- Finalizers should have timeout or fail-safe logic
- Avoid finalizers unless absolutely necessary
- Add monitoring for pods stuck in Terminating > 10 minutes
- Implement retry/timeout logic in finalizer controllers