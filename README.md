# OpenShift MLOps Kit

[![CI](https://github.com/whitey111-stack/MLOps-Demo-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/whitey111-stack/MLOps-Demo-Project/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

An open-source reference starter kit for self-hosting open-weights LLMs (vLLM / LLaMA) and diffusion models (Stable Diffusion XL) on OpenShift 4.x and Kubernetes GPU clusters.

Most open-source inference examples assume root container privileges on plain Kubernetes. This repository bundles OpenShift `restricted-v2` SCC-compatible manifests, a complete Helm chart, Terraform/Ansible GPU node automation, Prometheus/Grafana observability configs, and a React telemetry dashboard that connects directly to Prometheus HTTP API v1 (with an automatic sample-data mode for local development).

## What's Inside

```text
├── .github/workflows/ci.yml           # CI: ESLint, Vitest, Vite build, Helm lint/template, YAML & ShellCheck
├── deployments/
│   ├── helm/ai-models/                # Complete Helm v2 chart (Deployment, Service, Route, HPA, NetworkPolicy, ServiceMonitor)
│   └── openshift/                     # Raw OpenShift restricted-v2 manifests, RBAC, PVCs, NetworkPolicies
├── infrastructure/
│   ├── terraform/gpu-cluster/         # AWS EKS GPU node group + VPC + EFS storage module
│   └── ansible/gpu-setup.yml          # GPU worker node provisioning (NVIDIA drivers, containerd, DCGM Exporter)
├── monitoring/
│   ├── prometheus/                    # ServiceMonitor, recording rules, and alert rules
│   └── grafana/dashboards/            # AI model inference Grafana dashboard JSON
├── scripts/deploy-model.sh            # OpenShift Helm rollout & prerequisite checker
├── docs/DEPLOYMENT_GUIDE.md           # Step-by-step cluster deployment documentation
└── src/                               # React + Vite + Tailwind + Recharts telemetry dashboard
```

## Key Features

- **OpenShift `restricted-v2` SCC Compatible**: Workloads omit hardcoded UIDs/GIDs, drop all Linux capabilities, disable privilege escalation, enforce `RuntimeDefault` seccomp profiles, and bind unprivileged port `8080`.
- **Complete Helm Chart (`deployments/helm/ai-models`)**: Configurable deployments, Services, TLS-terminated OpenShift Routes, HorizontalPodAutoscaler, NetworkPolicies, and Prometheus `ServiceMonitor`, validated with `helm lint --strict` in CI.
- **Prometheus-Backed Telemetry UI**: Connects to a live Prometheus server via `VITE_PROMETHEUS_URL` or the in-app endpoint bar (`/api/v1/query` & `/api/v1/alerts`) and falls back cleanly to sample telemetry when running locally without a cluster.
- **Unprivileged Container Build**: Multi-stage `Dockerfile` using `node:20-alpine` and `nginxinc/nginx-unprivileged:1.27-alpine` listening on port `8080` with `/health` check.

## Quick Start

### 1. Run the Dashboard Locally

```bash
git clone https://github.com/whitey111-stack/MLOps-Demo-Project.git
cd MLOps-Demo-Project

npm ci
cp .env.example .env
npm run dev
```

Set `VITE_PROMETHEUS_URL` in `.env` (or enter it in the dashboard header) to query a live Prometheus instance. Leave it empty to inspect the dashboard in sample telemetry mode.

### 2. Run Lint, Tests, and Build

```bash
npm run lint
npm test
npm run build
```

### 3. Build & Run the Unprivileged Container

```bash
docker build -t openshift-mlops-dashboard .
docker run -p 8080:8080 openshift-mlops-dashboard
```

### 4. Validate and Deploy the Helm Chart

```bash
# Lint and inspect rendered manifests
helm lint deployments/helm/ai-models --strict
helm template ai-models deployments/helm/ai-models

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

Contributions, bug reports, and manifest improvements are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before opening a pull request.

## Security

To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

Licensed under the [Apache License 2.0](LICENSE).
