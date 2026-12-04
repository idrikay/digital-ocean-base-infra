#!/usr/bin/env bash
# Installs a single-node Vault (dev-grade: file storage, no TLS, 1 unseal key)
# plus the External Secrets Operator, and wires them together with Vault's
# Kubernetes auth method. Unseal key + root token are written to vault-keys.json
# in the current directory (gitignored) — move them somewhere safe.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODULE_DIR="$(dirname "$SCRIPT_DIR")"
KEYS_FILE="${VAULT_KEYS_FILE:-vault-keys.json}"

vault_exec() { kubectl exec -n vault vault-0 -- "$@"; }

echo "=== Installing Vault ==="
helm repo add hashicorp https://helm.releases.hashicorp.com >/dev/null
helm repo update >/dev/null
helm upgrade --install vault hashicorp/vault \
  --namespace vault --create-namespace \
  -f "$MODULE_DIR/helm/vault-values.yaml"

echo "=== Waiting for Vault pod to start ==="
kubectl wait --for=jsonpath='{.status.phase}'=Running pod/vault-0 -n vault --timeout=300s

if vault_exec vault status -format=json | jq -e '.initialized' >/dev/null; then
  echo "Vault already initialised — skipping init (unseal manually if needed)."
else
  echo "=== Initialising Vault ==="
  vault_exec vault operator init -key-shares=1 -key-threshold=1 -format=json > "$KEYS_FILE"
  chmod 600 "$KEYS_FILE"
  vault_exec vault operator unseal "$(jq -r '.unseal_keys_b64[0]' "$KEYS_FILE")" >/dev/null
fi

ROOT_TOKEN="$(jq -r '.root_token' "$KEYS_FILE")"
vault_cmd() { kubectl exec -n vault vault-0 -- env VAULT_TOKEN="$ROOT_TOKEN" "$@"; }

echo "=== Configuring KV engine, policy and Kubernetes auth ==="
vault_cmd vault secrets enable -path=secret kv-v2 2>/dev/null || echo "kv-v2 already enabled"

vault_cmd sh -c 'vault policy write external-secrets-policy - <<POLICY
path "secret/data/*" {
  capabilities = ["read", "list"]
}
POLICY'

vault_cmd vault auth enable kubernetes 2>/dev/null || echo "kubernetes auth already enabled"
vault_cmd vault write auth/kubernetes/config kubernetes_host="https://kubernetes.default.svc:443"
vault_cmd vault write auth/kubernetes/role/external-secrets \
  bound_service_account_names=external-secrets \
  bound_service_account_namespaces=external-secrets-system \
  policies=external-secrets-policy \
  ttl=24h

echo "=== Installing External Secrets Operator ==="
helm repo add external-secrets https://charts.external-secrets.io >/dev/null
helm repo update >/dev/null
helm upgrade --install external-secrets external-secrets/external-secrets \
  --namespace external-secrets-system --create-namespace \
  -f "$MODULE_DIR/helm/external-secrets-values.yaml" \
  --wait

kubectl apply -f "$MODULE_DIR/manifests/cluster-secret-store.yaml"

echo
echo "=== Done ==="
echo "Unseal key and root token saved to $KEYS_FILE (chmod 600, gitignored)."
echo "Store them in a password manager and delete the file."
