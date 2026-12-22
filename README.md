# OpenShift MLOps Kit

[![CI](https://github.com/whitey111-stack/MLOps-Demo-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/whitey111-stack/MLOps-Demo-Project/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/whitey111-stack/MLOps-Demo-Project)](https://github.com/whitey111-stack/MLOps-Demo-Project/releases)

An open-source deployment kit and **`restricted-v2` SCC compliance verifier** for self-hosting open-weights LLMs (vLLM / LLaMA) and diffusion models (Stable Diffusion XL) on OpenShift 4.x and Kubernetes GPU clusters.

Most open-source inference charts assume root container privileges or hardcoded UIDs/GIDs that get rejected on OpenShift 4.x clusters enforcing the default `restricted-v2` Security Context Constraint. This repository provides `restricted-v2`-compatible Helm charts and raw OpenShift manifests, a standalone Python verifier CLI for auditing manifests in CI, Terraform/Ansible GPU worker automation, Prometheus/Grafana observability configs, and a React telemetry dashboard connected to Prometheus HTTP API v1.

## Architecture Overview

```mermaid
flowchart LR
    Client["Client / Operator"] --> Route["OpenShift Routes (Edge TLS)"]
    Route --> LLM["vLLM / LLaMA (GPU, non-root :8080)"]
    Route --> UI["Telemetry Dashboard (nginx-unprivileged :8080)"]
    SD["Stable Diffusion XL (GPU, non-root :8080)"] --> PVC["Model & Cache PVCs"]
    LLM --> PVC
    LLM --> Prom["Prometheus + ServiceMonitor + DCGM"]
    SD --> Prom
    Prom --> Grafana["Grafana Dashboard"]
    UI -->|"PromQL /api/v1/query & /alerts"| Prom
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for security invariants and [ROADMAP.md](ROADMAP.md) for upcoming milestones.

## What's Inside

```text
├── .github/workflows/                 # CI (lint, tests, Helm, SCC verifier), Pages, and chart release workflows
├── scripts/
│   ├── verify-restricted-v2.py        # Standalone OpenShift restricted-v2 SCC manifest verifier CLI
│   └── deploy-model.sh                # OpenShift Helm rollout & prerequisite checker
├── tests/
│   └── test_verify_restricted_v2.py   # Unit & regression tests for the SCC verifier
├── deployments/
│   ├── helm/ai-models/                # Helm v2 chart (vLLM, SDXL, Dashboard, Route, HPA, NetworkPolicy, ServiceMonitor)
│   └── openshift/                     # Raw OpenShift restricted-v2 manifests, RBAC, PVCs, NetworkPolicies
├── infrastructure/
│   ├── terraform/gpu-cluster/         # AWS EKS GPU node group + VPC + EFS storage module
│   └── ansible/gpu-setup.yml          # GPU worker node provisioning (NVIDIA drivers, containerd, DCGM Exporter)
├── monitoring/
│   ├── prometheus/                    # ServiceMonitor, recording rules, and alert rules
│   └── grafana/dashboards/            # AI model inference Grafana dashboard JSON
├── docs/DEPLOYMENT_GUIDE.md           # Step-by-step cluster deployment documentation
└── src/                               # React + Vite + Tailwind + Recharts telemetry dashboard
```

## Key Features

- **Standalone `restricted-v2` SCC Verifier CLI (`scripts/verify-restricted-v2.py`)**: Audit raw YAML directories or piped `helm template` streams for non-root enforcement, omitted UID/GID ranges, `seccompProfile: RuntimeDefault`, `capabilities.drop: [ALL]`, `allowPrivilegeEscalation: false`, unprivileged ports, and disallowed `hostPath`/host namespace flags (supports `--format text` and `--format json`).
- **Complete OpenShift-Ready Helm Chart (`deployments/helm/ai-models`)**: Configurable deployments for vLLM/LLaMA, Stable Diffusion XL, and the telemetry dashboard, plus Services, edge-TLS Routes, HPA, NetworkPolicies, and Prometheus `ServiceMonitor` — verified with `helm lint --strict` and `verify-restricted-v2.py` in CI.
- **Prometheus-Backed Telemetry UI**: Connects to a live Prometheus server via `VITE_PROMETHEUS_URL` or the in-app endpoint bar (`/api/v1/query` & `/api/v1/alerts`) and falls back cleanly to sample telemetry when running locally without a cluster.
- **Unprivileged Container Build**: Multi-stage `Dockerfile` using `node:20-alpine` and `nginxinc/nginx-unprivileged:1.27-alpine` listening on port `8080` with a `/health` endpoint.

## Quick Start

### 1. Verify Manifests Against OpenShift `restricted-v2` SCC

```bash
# Audit raw OpenShift manifests
python3 scripts/verify-restricted-v2.py deployments/openshift

# Pipe rendered Helm chart output directly into the verifier
helm template ai-models deployments/helm/ai-models | python3 scripts/verify-restricted-v2.py -

# Emit machine-readable JSON for CI gates
python3 scripts/verify-restricted-v2.py --format json deployments/openshift
```

### 2. Run the Dashboard Locally

```bash
git clone https://github.com/whitey111-stack/MLOps-Demo-Project.git
cd MLOps-Demo-Project

npm ci
cp .env.example .env
npm run dev
```

Set `VITE_PROMETHEUS_URL` in `.env` (or enter it in the dashboard header) to query a live Prometheus instance. Leave it empty to inspect the dashboard in sample telemetry mode.

### 3. Run All Local Checks (Frontend + SCC Verifier)

```bash
npm run lint
npm test
npm run build
python3 -m unittest discover -s tests -v
```

### 4. Build & Run the Unprivileged Container

```bash
docker build -t openshift-mlops-dashboard .
docker run -p 8080:8080 openshift-mlops-dashboard
```

### 5. Validate and Deploy the Helm Chart

```bash
# Lint, render, and verify SCC compliance
helm lint deployments/helm/ai-models --strict
helm template ai-models deployments/helm/ai-models | python3 scripts/verify-restricted-v2.py -

# Deploy to an OpenShift namespace
oc new-project ai-models
oc apply -f deployments/openshift/rbac/ -n ai-models
oc apply -f deployments/openshift/storage/ -n ai-models
helm upgrade --install ai-models deployments/helm/ai-models -n ai-models
```

Or use the deployment script for dry-run and staged rollouts:

```bash
chmod +x scripts/deploy-model.sh
./scripts/deploy-model.sh -m llama-7b -e staging --dry-run
```

See [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) for full Terraform, Ansible, and monitoring instructions.

## Contributing

Contributions, bug reports, SCC rule additions, and manifest improvements are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before opening a pull request.

## Security

To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

Licensed under the [Apache License 2.0](LICENSE) — see [NOTICE](NOTICE) for attribution details.
