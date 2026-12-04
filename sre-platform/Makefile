.DEFAULT_GOAL := help
SRE_API := sre-api

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ── SRE API ──────────────────────────────────────────────
.PHONY: install
install: ## Install SRE API dev dependencies
	pip install -r $(SRE_API)/requirements-dev.txt

.PHONY: test
test: ## Run SRE API tests
	cd $(SRE_API) && pytest -q

.PHONY: lint
lint: ## Lint Python, Terraform, shell scripts and Prometheus rules
	cd $(SRE_API) && ruff check . && ruff format --check .
	terraform -chdir=terraform fmt -check -recursive
	shellcheck scripts/*.sh optional/vault/scripts/*.sh
	promtool check rules helm/monitoring/rules/prometheus-rules.yaml

.PHONY: run
run: ## Run the SRE API locally (needs port-forwards, see README)
	cd $(SRE_API) && set -a && . ./.env && set +a && uvicorn app.main:app --reload --port 8000

# ── Kubernetes ───────────────────────────────────────────
.PHONY: render
render: ## Render all Helm charts and kustomizations into ./rendered
	mkdir -p rendered
	helm template infrastructure helm/infrastructure --set certManager.email=dev@example.com > rendered/infrastructure.yaml
	helm template webapp helm/webapp --namespace apps > rendered/webapp.yaml
	kubectl kustomize helm/monitoring > rendered/monitoring.yaml
	kubectl kustomize helm/monitoring/exporters/kube-state-metrics > rendered/kube-state-metrics.yaml
	kubectl kustomize $(SRE_API) > rendered/sre-api.yaml

.PHONY: validate
validate: render ## Validate rendered manifests against Kubernetes schemas
	kubeconform -strict -summary -ignore-missing-schemas rendered/*.yaml

# ── Port-forwards ────────────────────────────────────────
.PHONY: pf-grafana pf-sre-api pf-vm pf-am
pf-grafana: ## Grafana on http://localhost:3000
	kubectl -n monitoring port-forward svc/monitoring-grafana 3000:8080
pf-sre-api: ## SRE API on http://localhost:8000/docs
	kubectl -n sre-tools port-forward svc/sre-api 8000:8000
pf-vm: ## VictoriaMetrics on http://localhost:8428
	kubectl -n monitoring port-forward svc/victoria-metrics 8428:8428
pf-am: ## Alertmanager on http://localhost:9093
	kubectl -n monitoring port-forward svc/alertmanager 9093:9093
