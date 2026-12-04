#!/usr/bin/env bash
# Stores the Grafana admin credentials in Vault, where the ExternalSecret in
# manifests/grafana-external-secret.yaml picks them up.
#   GRAFANA_ADMIN_PASSWORD='...' ./add-secrets.sh
set -euo pipefail

KEYS_FILE="${VAULT_KEYS_FILE:-vault-keys.json}"
: "${GRAFANA_ADMIN_PASSWORD:?Set GRAFANA_ADMIN_PASSWORD}"
ROOT_TOKEN="$(jq -r '.root_token' "$KEYS_FILE")"

kubectl exec -n vault vault-0 -- env VAULT_TOKEN="$ROOT_TOKEN" \
  vault kv put secret/monitoring/grafana \
  admin-user="${GRAFANA_ADMIN_USER:-admin}" \
  admin-password="$GRAFANA_ADMIN_PASSWORD"

echo "Grafana credentials stored at secret/monitoring/grafana"
