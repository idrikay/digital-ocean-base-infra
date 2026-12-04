---
id: pvc-pending
title: PersistentVolumeClaim stuck in Pending state
severity: medium
alerts: []
keywords:
  - pvc
  - persistentvolumeclaim
  - persistent volume
  - pending
  - volume
  - storage
  - storageclass
  - bound
  - provisioner
  - do-block-storage
  - volume not bound
  - storage class not found
---

# Runbook: PVC stuck in Pending

**Summary:** A PersistentVolumeClaim has not been bound to a volume, blocking pod scheduling.

---

## 1. Identify pending PVCs

```bash
kubectl get pvc -A | grep Pending
kubectl describe pvc <pvc-name> -n <namespace>
```

Look at `Events` for the failure reason.

---

## 2. Check StorageClass exists

```bash
kubectl get storageclass
```

For DOKS, you should see `do-block-storage`. If your PVC requests a different class, it won't provision.

---

## 3. Check provisioner logs

```bash
kubectl get pods -n kube-system | grep csi
kubectl logs -n kube-system <csi-provisioner-pod> --tail=50
```

---

## 4. Common causes

**Wrong StorageClass name:**
```bash
kubectl edit pvc <pvc-name> -n <namespace>
# Change storageClassName to: do-block-storage
```

**DigitalOcean volume quota reached:**
Check your DO account volume quota at https://cloud.digitalocean.com/account/limits

**AccessMode mismatch:**
DOKS block storage only supports `ReadWriteOnce`. If your PVC requests `ReadWriteMany`, it will never bind.

---

## 5. Fix AccessMode

```bash
kubectl patch pvc <pvc-name> -n <namespace> \
  -p '{"spec":{"accessModes":["ReadWriteOnce"]}}'
```

---

## Resolution

```bash
kubectl get pvc -A
```

All PVCs should show `Bound`.