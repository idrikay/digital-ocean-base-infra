#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="${1:-monitoring}"
DASHBOARD_DIR="${2:-dashboards}"

echo "Deploying Grafana dashboards from ${DASHBOARD_DIR} to namespace ${NAMESPACE}"

if [ ! -d "${DASHBOARD_DIR}" ]; then
  echo "Dashboard directory ${DASHBOARD_DIR} not found, skipping..."
  exit 0
fi

# Check jq is available
if ! command -v jq &>/dev/null; then
  echo "Error: jq is required but not installed" >&2
  exit 1
fi

for file in "${DASHBOARD_DIR}"/*.json; do
  [ -f "$file" ] || continue

  name=$(basename "$file" .json | tr '_' '-')
  configmap_name="dashboard-${name}"

  echo "Processing: ${configmap_name}"

  if ! jq empty "$file" 2>/dev/null; then
    echo "✗ Invalid JSON in ${file}, skipping..."
    continue
  fi

  kubectl create configmap "${configmap_name}" \
    --from-file="${name}.json=${file}" \
    --namespace="${NAMESPACE}" \
    --dry-run=client -o yaml \
  | kubectl annotate --local -f - \
    meta.helm.sh/release-name=monitoring \
    meta.helm.sh/release-namespace=monitoring \
    -o yaml --dry-run=client \
  | kubectl label --local -f - \
    grafana_dashboard=1 \
    -o yaml --dry-run=client \
  | kubectl apply -f -

  echo "✓ Deployed: ${configmap_name}"
done

echo "✓ All dashboards deployed"
# || true prevents grep exit code 1 from failing the script when no dashboards exist yet
kubectl get configmaps -n "${NAMESPACE}" -l grafana_dashboard=1 --no-headers | grep "^dashboard-" || true