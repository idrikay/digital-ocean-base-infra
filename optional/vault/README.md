# Optional: Vault + External Secrets Operator

An alternative to the default secret flow. By default, CI creates Kubernetes
Secrets straight from GitHub Actions secrets (`kubectl create secret … --dry-run | kubectl apply`).
This module instead keeps secrets in **HashiCorp Vault** and syncs them into the cluster with
the **External Secrets Operator (ESO)**. Credentials then never pass through CI.

```
Vault (KV v2: secret/monitoring/grafana)
   ▲  Kubernetes auth (role: external-secrets)
   │
ESO ── ClusterSecretStore "vault-backend"
   │
   ▼
ExternalSecret ──► Secret monitoring/grafana-credentials ──► Grafana admin login
```

## Usage

```bash
./scripts/setup-vault.sh                                # Vault + ESO + auth wiring
GRAFANA_ADMIN_PASSWORD='…' ./scripts/add-secrets.sh     # write the secret to Vault
kubectl apply -f manifests/grafana-external-secret.yaml # sync it into the cluster
```

Then remove the **Create Grafana secret** step from `.github/workflows/deploy.yml`. ESO
owns `grafana-credentials` (`creationPolicy: Owner`) and would fight the CI-created copy.

## Scope and limitations

This is a **single-node, dev-grade** Vault. Before using it in production:

| Here | Production |
|------|------------|
| `tls_disable = 1` | TLS on the listener (cert-manager issued) |
| File storage, 1 replica | Integrated Raft storage, 3 replicas (HA) |
| 1 unseal key share | 5 shares / threshold 3, or cloud KMS auto-unseal |
| Root token used for setup | Root token revoked after bootstrap; scoped admin policies |
