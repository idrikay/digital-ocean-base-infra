---
id: ingress-not-working
title: Ingress not routing traffic correctly
severity: high
alerts: []
keywords:
  - ingress
  - 404
  - 502
  - 503
  - bad gateway
  - nginx ingress
  - ingress controller
  - routing
  - backend
  - upstream
  - service unreachable
  - ingress not working
  - no address
---

# Runbook: Ingress not working

**Summary:** Traffic is not being routed correctly through the nginx ingress controller.

---

## 1. Check ingress resource

```bash
kubectl get ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
```

Check `Address` is populated. If empty, the ingress controller hasn't picked it up.

---

## 2. Check nginx ingress controller

```bash
kubectl get pods -n ingress-nginx
kubectl logs -n ingress-nginx -l app.kubernetes.io/name=ingress-nginx --tail=100
```

---

## 3. Check the backend service and pods

```bash
kubectl get svc -n <namespace>
kubectl get endpoints <service-name> -n <namespace>
```

If endpoints are empty, no pods are matching the service selector.

---

## 4. Check pod selector matches service

```bash
kubectl get pods -n <namespace> --show-labels
kubectl describe svc <service-name> -n <namespace> | grep Selector
```

---

## 5. Test directly bypassing ingress

```bash
kubectl port-forward svc/<service-name> 8080:<service-port> -n <namespace>
curl http://localhost:8080
```

If this works, the problem is in the ingress config, not the app.

---

## 6. Common nginx ingress issues

**Wrong ingressClassName:**
```yaml
spec:
  ingressClassName: nginx  # must match your controller
```

**Backend port mismatch:**
```yaml
backend:
  service:
    port:
      number: 80  # must match the Service port, not containerPort
```

**TLS secret missing:**
```bash
kubectl get secret <tls-secret-name> -n <namespace>
```

---

## Resolution

```bash
curl -o /dev/null -s -w "%{http_code}\n" https://<your-domain>
```

Should return 200.