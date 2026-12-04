#!/usr/bin/env bash
set -e

NAMESPACE="${1:-monitoring}"

echo "Removing all dashboard ConfigMaps from namespace ${NAMESPACE}"

kubectl delete configmaps -n "${NAMESPACE}" -l grafana_dashboard=1

echo "✓ Dashboards removed"