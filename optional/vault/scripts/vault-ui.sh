#!/usr/bin/env bash
# Port-forwards the Vault UI to http://localhost:8200.
# Log in with the root token from vault-keys.json (or a scoped token).
set -euo pipefail
echo "Vault UI: http://localhost:8200"
kubectl port-forward -n vault svc/vault 8200:8200
