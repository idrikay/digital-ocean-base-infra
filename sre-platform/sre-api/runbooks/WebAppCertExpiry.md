---
id: webapp-cert-expiry
title: SSL certificate expiring soon
severity: warning
alerts:
  - WebAppCertExpiringSoon
  - WebAppCertCritical
keywords:
  - ssl
  - certificate
  - cert
  - expiry
  - expiring
  - tls
  - cert-manager
  - letsencrypt
  - acme
  - renewal
  - x509
---

# Runbook: WebAppCertExpiringSoon / CertCritical

**Severity:** Warning (14 days) / Critical (3 days)

---

## 1. Check current cert expiry

```bash
echo | openssl s_client -connect app.example.com:443 2>/dev/null | \
  openssl x509 -noout -dates
```

---

## 2. Check cert-manager certificate status

```bash
kubectl get certificate -A
kubectl describe certificate <cert-name> -n <namespace>
```

---

## 3. Check cert-manager is running

```bash
kubectl get pods -n cert-manager
kubectl logs -n cert-manager -l app=cert-manager --tail=50
```

---

## 4. Force certificate renewal

```bash
kubectl delete secret <tls-secret-name> -n <namespace>

kubectl annotate certificate <cert-name> -n <namespace> \
  cert-manager.io/issue-temporary-certificate="true" --overwrite
```

---

## 5. Emergency — manual cert renewal

```bash
certbot certonly --standalone -d app.example.com

kubectl create secret tls <tls-secret-name> \
  --cert=/etc/letsencrypt/live/app.example.com/fullchain.pem \
  --key=/etc/letsencrypt/live/app.example.com/privkey.pem \
  -n <namespace>
```

---

## Resolution

```bash
kubectl get certificate -A
echo | openssl s_client -connect app.example.com:443 2>/dev/null | \
  openssl x509 -noout -dates
```