# SRE Platform on DigitalOcean Kubernetes

An end-to-end reliability stack for a web application running on **DigitalOcean Kubernetes (DOKS)**:
infrastructure as code, GitOps-style CI/CD, a self-managed metrics pipeline, **SLO-based alerting with
multi-window burn rates**, runbooks, and an **LLM incident-investigation agent**. When an alert fires, the
agent investigates the cluster, writes an incident report and drafts a blameless postmortem.

This platform ran in production for a public website, since decommissioned. Domain names and
identifiers have been replaced with placeholders (`example.com`, `webapp`).

---

## Highlights

| Area | What's here |
|------|-------------|
| **Infrastructure as code** | Terraform for DOKS with remote state in DO Spaces, autoscaling node pool, pinned minor version with automatic patch upgrades |
| **CI/CD** | GitHub Actions: Terraform plan/apply → add-ons → app → monitoring, separate pipeline for the API (test → build → deploy by immutable SHA tag), PR checks for everything |
| **Observability** | Prometheus (scraping) → VictoriaMetrics (12-month storage) → Grafana, with Blackbox Exporter for synthetic probes and Trivy for image vulnerability scanning |
| **SLOs** | 99% availability and 95%-under-2s latency over 30 days, recording rules, multi-window burn-rate alerts (Google SRE Workbook), error-budget dashboard |
| **Incident response** | Alertmanager → Telegram + webhook → FastAPI service → Claude tool-calling agent → report, Grafana annotation and postmortem |
| **Security** | Pod Security Admission (`restricted` for app namespaces), default-deny NetworkPolicies, read-only RBAC, non-root containers with read-only root filesystems, bearer-authenticated webhooks, credentials mounted from Secrets (never in ConfigMaps), SHA-pinned Actions with Dependabot, optional Vault + External Secrets |

---

## Architecture

```mermaid
flowchart LR
    subgraph CI["GitHub Actions"]
        TF[Terraform] --> ADDONS[ingress-nginx<br/>cert-manager<br/>metrics-server]
        ADDONS --> APP[webapp chart]
        APP --> MON[monitoring stack]
        API_CI[test → build → push GHCR] --> API_DEPLOY[deploy SRE API]
    end

    subgraph DOKS["DigitalOcean Kubernetes"]
        subgraph monitoring
            BB[Blackbox Exporter] -->|probe| WEB
            PROM[Prometheus<br/>2h local TSDB] -->|remote_write| VM[(VictoriaMetrics<br/>12 months)]
            VMA[vmalert<br/>SLO rules] -->|query + write back| VM
            VMA -->|alerts| AM[Alertmanager]
            GRAF[Grafana] --> VM
        end
        subgraph apps
            WEB[webapp]
        end
        subgraph sre-tools
            SRE[SRE API<br/>FastAPI]
        end
        AM -->|webhook| SRE
        SRE -->|PromQL| VM
        SRE -->|read-only| K8S[(Kubernetes API)]
        SRE -->|annotations| GRAF
    end

    AM -->|notify| TG[Telegram]
    SRE -->|report| TG
    SRE <-->|tool calls| LLM[Claude API]
    TF -.->|state| SPACES[(DO Spaces)]
```

### Design decisions

- **Prometheus scrapes, VictoriaMetrics stores, vmalert evaluates.** Prometheus keeps only 2h locally and
  remote-writes everything to VictoriaMetrics. Rules run in **vmalert** against VictoriaMetrics, so the
  6h / 3d / 30d SLO windows are computed over real long-term data, not a 2h local window.
- **No Prometheus Operator.** Prometheus, Alertmanager, VictoriaMetrics, vmalert and kube-state-metrics are
  plain manifests managed with kustomize, which makes every config file easy to read and review.
  `kube-prometheus-stack` is used only for Grafana and node-exporter.
- **The agent has no framework.** The LLM agent is about 100 lines on the Anthropic SDK with a
  bounded tool-calling loop. Its tools are the API's own read-only endpoints, so the model can see the
  cluster but can't change anything.
- **Secrets are injected at deploy time.** Config files hold placeholders, CI fills them in its working
  copy, and nothing sensitive is committed. [Vault + External Secrets](optional/vault/) is available as
  a drop-in alternative.

---

## Repository layout

```
.
├── .github/workflows/
│   ├── ci.yml                  # PR checks: ruff, pytest, terraform validate, helm lint, kubeconform, promtool, shellcheck
│   ├── deploy.yml              # Terraform → add-ons → baseline → webapp → monitoring (+ safe destroy)
│   └── deploy-sre-api.yml      # test → build/push image → deploy by SHA tag
├── terraform/                  # DOKS cluster + Spaces remote state
├── helm/
│   ├── infrastructure/         # Namespaces, Let's Encrypt ClusterIssuer, NetworkPolicies
│   ├── webapp/                 # Generic hardened web app chart (ingress + TLS + PDB)
│   └── monitoring/
│       ├── values.yaml         # kube-prometheus-stack → Grafana + node-exporter only
│       ├── kustomization.yaml  # Standalone Prometheus, VictoriaMetrics, vmalert, Alertmanager
│       ├── config/             # prometheus.yml, alertmanager.yaml (placeholders)
│       ├── rules/              # SLO recording rules + alerting rules
│       ├── workloads/
│       ├── exporters/kube-state-metrics/
│       └── blackbox.yaml
├── dashboards/                 # Grafana dashboards (SLO, cluster, ingress, Trivy, …)
├── sre-api/                    # FastAPI service + LLM agent
│   ├── app/                    # routers/, config, clients
│   ├── tests/                  # pytest suite (no cluster or API key needed)
│   ├── runbooks/               # Markdown runbooks with YAML front matter
│   ├── k8s/                    # Deployment, RBAC, PVC, NetworkPolicy
│   └── kustomization.yaml
├── scripts/                    # Dashboard deploy/cleanup
├── optional/vault/             # Vault + External Secrets Operator module
└── Makefile                    # test, lint, render, validate, port-forwards
```

---

## SLOs and alerting

Source: [`helm/monitoring/rules/prometheus-rules.yaml`](helm/monitoring/rules/prometheus-rules.yaml), evaluated by vmalert.

| SLO | Target | SLI |
|-----|--------|-----|
| Availability | 99% over 30 days | Share of successful blackbox probes (1-minute interval) |
| Latency | 95% of probes under 2s over 30 days | `avg_over_time((probe_duration_seconds < bool 2)[30d:])` |

| Alert | Severity | Condition | Runbook |
|-------|----------|-----------|---------|
| `WebAppDown` | critical | `probe_success == 0` for 10m | [WebAppDown](sre-api/runbooks/WebAppDown.md) |
| `WebAppFastBurn` | critical | 1h **and** 6h burn rate > 14.4× | [WebAppSLOBreach](sre-api/runbooks/WebAppSLOBreach.md) |
| `WebAppSlowBurn` | warning | 6h **and** 3d burn rate > 6× | [WebAppSLOBreach](sre-api/runbooks/WebAppSLOBreach.md) |
| `WebAppSLOBreach` | warning | 1h availability < 99% for 5m | [WebAppSLOBreach](sre-api/runbooks/WebAppSLOBreach.md) |
| `WebAppSlowResponse` | warning | response > 3s for 15m | [WebAppSlowResponse](sre-api/runbooks/WebAppSlowResponse.md) |
| `WebAppLatencySLOBreach` | warning | < 95% of probes under 2s (1h) | [WebAppSlowResponse](sre-api/runbooks/WebAppSlowResponse.md) |
| `WebAppCertExpiringSoon` / `CertCritical` | warning / critical | TLS cert expires in < 14d / < 3d | [WebAppCertExpiry](sre-api/runbooks/WebAppCertExpiry.md) |

**Why multi-window burn rates?** A 14.4× burn would use up a 30-day budget in about 2 days. Requiring
both a long window (6h) and a short window (1h) to exceed the threshold means the alert fires fast on
real outages, resets quickly once they're fixed, and ignores brief blips.

Every alert carries a `runbook_url`, which is shown as a link in the Telegram notification.

**Who watches the watchers?** Two meta-alerts cover the monitoring pipeline itself:

- **`Watchdog`** always fires and is routed every minute to an external heartbeat monitor. If vmalert,
  VictoriaMetrics or Alertmanager fails, the pings stop and the *external* service pages. That still
  works when everything in the cluster is down.
- **`MetricsIngestionStalled`** fires when no samples reach VictoriaMetrics for 10 minutes, which
  catches a dead Prometheus or a broken `remote_write`. The Watchdog can't see this, because it keeps
  firing without new data. [Runbook](sre-api/runbooks/MetricsIngestionStalled.md)

---

## SRE API and incident agent

A FastAPI service in the `sre-tools` namespace (ClusterIP only, read-only RBAC). Interactive docs are at
`/docs` when port-forwarded.

```
1. Alertmanager fires   → POST /api/agent/investigate      (returns 200 immediately)
2. Background task      → Claude, with 4 read-only tools:
                           get_incident_summary · get_pod_restarts · get_active_alerts · get_metrics
3. Bounded loop         → ≤ 6 model turns, tool errors fed back to the model as data
4. Report               → saved to PVC · sent to Telegram · Grafana annotation
5. Postmortem           → blameless markdown (summary, timeline, root cause, action items)
```

| Endpoint | Purpose |
|----------|---------|
| `GET /api/incidents/summary` | One-call cluster health: failing pods, OOMKills, degraded deployments, top CPU/memory, availability, alerts, health score |
| `GET /api/pods/{status,restarts,deployments}` | Pod and deployment state per namespace |
| `GET /api/metrics/{cpu,memory,availability,errors}` | PromQL-backed resource, availability and ingress 5xx metrics |
| `GET /api/alerts/{active,summary}` | Alertmanager passthrough |
| `POST /api/agent/investigate` | Alertmanager webhook receiver |
| `GET /api/reports/…`, `GET/POST /api/postmortems/…` | Incident reports and postmortems |
| `GET /api/runbooks/`, `POST /api/runbooks/match` | Runbook library and keyword matching against incident text |

**Hardening:** the endpoints that trigger paid LLM calls (`/api/agent/investigate`,
`/api/postmortems/generate`) require a bearer token and fail closed if none is configured. Namespace
inputs are validated before they're used in PromQL (no injection), file endpoints reject path
traversal, and Telegram output is HTML-escaped. The async code uses
`AsyncAnthropic`, and the blocking Kubernetes client runs in a thread pool.

---

## Deploying

### 1. Prerequisites

- A DigitalOcean account, plus a **Spaces bucket** for Terraform state
- A domain whose DNS you can point at the ingress load balancer (`app.` and `grafana.` subdomains)
- Optional: a Telegram bot, an Anthropic API key, and a Grafana service-account token

### 2. Configure the GitHub repository

**Secrets** (Settings → Secrets and variables → Actions):

| Secret | Used by | Purpose |
|--------|---------|---------|
| `DO_TOKEN` | all deploys | DigitalOcean API token |
| `SPACES_ACCESS_KEY_ID` / `SPACES_SECRET_ACCESS_KEY` | Terraform | State backend credentials |
| `CERT_EMAIL` | deploy.yml | Let's Encrypt registration |
| `GRAFANA_ADMIN_PASSWORD` | deploy.yml | Grafana admin login |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | both | Alert and report delivery |
| `ALERTMANAGER_WEBHOOK_TOKEN` | both | Shared bearer token: Alertmanager → SRE API (`openssl rand -hex 32`) |
| `HEARTBEAT_URL` | deploy.yml | Dead man's switch ping URL (e.g. a healthchecks.io check, 1-minute period) |
| `ANTHROPIC_API_KEY` | deploy-sre-api.yml | Incident agent |
| `GRAFANA_API_KEY` | deploy-sre-api.yml | Grafana annotations |

**Variables:**

| Variable | Example | Purpose |
|----------|---------|---------|
| `TF_STATE_BUCKET` | `my-tf-state` | Spaces bucket for remote state |
| `BASE_DOMAIN` | `example.com` | Serves `app.<domain>` and `grafana.<domain>`, and sets the blackbox target |
| `CLUSTER_NAME` | `sre-platform` | Optional, defaults to `sre-platform` |

### 3. Ship it

Push to `main`, or run **Deploy platform** manually. Then point the DNS records at the ingress load
balancer IP (`kubectl -n ingress-nginx get svc ingress-nginx-controller`). The SRE API image is built by
its own workflow. Make the GHCR package public, or add an `imagePullSecret`.

**Teardown:** run **Deploy platform** with `destroy: true`. It removes Kubernetes-created load balancers
and volumes *before* `terraform destroy`, so nothing is left behind still billing.

### Running Terraform locally

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
export TF_VAR_do_token=… AWS_ACCESS_KEY_ID=… AWS_SECRET_ACCESS_KEY=…   # Spaces keys
terraform init -backend-config="bucket=<your-state-bucket>"
terraform plan
```

---

## Local development

```bash
make install            # dev dependencies
make test               # pytest: agent loop, webhook, PromQL validation, path traversal, runbook matching…
make lint               # ruff, terraform fmt, shellcheck, promtool
make validate           # render charts + kustomizations, validate with kubeconform

# Against a live cluster
make pf-vm & make pf-am &
cp sre-api/.env.example sre-api/.env    # fill in keys
make run                                # http://localhost:8000/docs
```

Trigger a manual investigation:

```bash
curl -X POST http://localhost:8000/api/agent/investigate \
  -H 'Content-Type: application/json' \
  -d '{"status":"firing","commonLabels":{"alertname":"ManualCheck","severity":"info"},
       "commonAnnotations":{"summary":"Manual cluster health check"},"alerts":[]}'
```

---

## Grafana dashboards

Shipped as ConfigMaps (`grafana_dashboard: "1"`) and loaded by the Grafana sidecar:
**WebApp SLO** (error budgets, burn, cert expiry, latency), Kubernetes cluster / containers / disks / HPA /
API server, ingress-nginx, Blackbox Exporter, Prometheus, Alertmanager, and Trivy vulnerabilities.

To add a dashboard, export its JSON into `dashboards/`. The deploy pipeline does the rest.

---

## Possible next steps

- Deliver everything through Argo CD or Flux instead of push-based `helm`/`kubectl` from CI
- Run Alertmanager and VictoriaMetrics with HA replicas, and back up VictoriaMetrics snapshots to Spaces
- Run `terraform plan` on pull requests and post the plan as a comment
- Give the agent more tools, such as recent Kubernetes events, pod logs and ingress error breakdowns
