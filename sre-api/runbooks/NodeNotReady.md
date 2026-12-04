---
id: node-not-ready
title: Kubernetes node not ready
severity: critical
alerts: []
keywords:
  - node not ready
  - node unreachable
  - notready
  - node pressure
  - disk pressure
  - memory pressure
  - pid pressure
  - kubelet
  - node down
  - node failed
  - eviction
---

# Runbook: Node Not Ready

**Summary:** A Kubernetes node has entered NotReady state, meaning pods on it may be unreachable or evicted.

---

## 1. Identify the node

```bash
kubectl get nodes
kubectl describe node <node-name>
```

Look at `Conditions` section for `DiskPressure`, `MemoryPressure`, `PIDPressure`, `Ready`.

---

## 2. Check kubelet status

```bash
# SSH to the node (if accessible)
systemctl status kubelet
journalctl -u kubelet --tail=50
```

---

## 3. Check node resource usage

```bash
kubectl top node <node-name>
```

---

## 4. Check which pods are affected

```bash
kubectl get pods -A --field-selector=spec.nodeName=<node-name>
```

---

## 5. Cordon and drain if node needs maintenance

```bash
# Prevent new pods from scheduling
kubectl cordon <node-name>

# Evict existing pods
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data
```

---

## 6. Force delete stuck pods if drain hangs

```bash
kubectl delete pod <pod-name> -n <namespace> --grace-period=0 --force
```

---

## 7. DigitalOcean — recycle the node

If the node is unrecoverable, recycle it via the DOKS node pool in the DigitalOcean console or via doctl:

```bash
doctl kubernetes cluster node-pool list <cluster-id>
doctl kubernetes cluster node delete <cluster-id> <node-id>
```

DOKS will automatically provision a replacement node.

---

## Resolution

```bash
kubectl get nodes
```

All nodes should show `Ready`.