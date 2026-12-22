# OpenShift MLOps Kit & `openshift-scc-lint`

[![CI](https://github.com/whitey111-stack/MLOps-Demo-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/whitey111-stack/MLOps-Demo-Project/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/whitey111-stack/MLOps-Demo-Project/badge)](https://scorecard.dev/viewer/?uri=github.com/whitey111-stack/MLOps-Demo-Project)
[![Release](https://img.shields.io/github/v/release/whitey111-stack/MLOps-Demo-Project)](https://github.com/whitey111-stack/MLOps-Demo-Project/releases)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

An open-source **OpenShift 4.x `restricted-v2` SCC compliance linter** (usable as a GitHub Action, `pre-commit` hook, and installable Python CLI/library with SARIF 2.1.0 output) paired with a complete `restricted-v2`-compatible deployment kit for self-hosting open-weights LLMs (vLLM / LLaMA) and diffusion models (Stable Diffusion XL) on OpenShift and Kubernetes GPU clusters.

Most open-source inference charts assume root container privileges or hardcoded UIDs/GIDs that fail admission on OpenShift 4.x clusters enforcing `restricted-v2`. This repository provides reusable policy verification tooling alongside audited Helm charts, raw OpenShift manifests, Terraform/Ansible GPU worker automation, Prometheus/Grafana observability configs, and a React telemetry UI.

## Use `openshift-scc-lint` in Your Own Repository

### Option 1: Reusable GitHub Action (with GitHub Code Scanning SARIF)

```yaml
- name: Audit manifests for OpenShift restricted-v2 SCC
  uses: whitey111-stack/MLOps-Demo-Project@v1.2.0
  with:
    targets: deployments/openshift
    format: sarif
    output-file: scc-results.sarif

- name: Upload SARIF to GitHub Code Scanning
  if: always()
  uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: scc-results.sarif
```

### Option 2: `pre-commit` Hook

```yaml
repos:
  - repo: https://github.com/whitey111-stack/MLOps-Demo-Project
    rev: v1.2.0
    hooks:
      - id: openshift-scc-lint
```

### Option 3: Installable Python CLI & Library

```bash
pip install "git+https://github.com/whitey111-stack/MLOps-Demo-Project.git@v1.2.0"

# Audit raw manifests
openshift-scc-lint deployments/openshift

# Pipe rendered Helm output directly into the linter
helm template ai-models deployments/helm/ai-models | openshift-scc-lint -

# Strict profile + SARIF 2.1.0 export
openshift-scc-lint --profile restricted-v2-strict --format sarif --output scc.sarif deployments/openshift
```

```python
from openshift_scc_lint import check_yaml_stream, to_sarif

workloads, violations = check_yaml_stream(yaml_text, "deploy.yaml")
sarif_report = to_sarif(violations)
```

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
├── action.yml                         # Reusable GitHub Action for openshift-scc-lint
├── .pre-commit-hooks.yaml             # pre-commit hook definition
├── pyproject.toml                     # PEP 621 package metadata for openshift-scc-lint
├── openshift_scc_lint/                # Installable Python package (verifier engine, CLI, SARIF 2.1.0)
├── scripts/
│   ├── verify-restricted-v2.py        # Backward-compatible CLI wrapper
│   └── deploy-model.sh                # OpenShift Helm rollout & prerequisite checker
├── tests/
│   └── test_verify_restricted_v2.py   # Unit, SARIF, CLI & regression tests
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

## Rules Enforced by `openshift-scc-lint`

| Rule ID | Check | OpenShift `restricted-v2` Requirement |
| --- | --- | --- |
| `SCC001` | Host namespaces | Forbids `hostNetwork`, `hostPID`, and `hostIPC` |
| `SCC002` | `hostPath` volumes | Forbids `hostPath` mounts |
| `SCC003` | Dynamic UID/GID allocation | Forbids hardcoded `runAsUser`, `runAsGroup`, and `fsGroup` |
| `SCC004` | Privileged mode | Forbids `privileged: true` |
| `SCC005` | Non-root execution | Requires `runAsNonRoot: true` |
| `SCC006` | Privilege escalation | Requires `allowPrivilegeEscalation: false` |
| `SCC007` | Capability dropping | Requires `capabilities.drop: ["ALL"]` |
| `SCC008` | Added capabilities | Permits only `NET_BIND_SERVICE` |
| `SCC009` | Seccomp profile | Requires `RuntimeDefault` or `Localhost` |
| `SCC010` | Unprivileged ports | Requires `containerPort >= 1024` |
| `SCC011` | ServiceAccount token (`--profile restricted-v2-strict`) | Requires `automountServiceAccountToken: false` |

## Quick Start (Dashboard & Helm Chart)

### 1. Run the Dashboard Locally

```bash
git clone https://github.com/whitey111-stack/MLOps-Demo-Project.git
cd MLOps-Demo-Project

npm ci
cp .env.example .env
npm run dev
```

### 2. Run All Local Verification Checks

```bash
npm run lint
npm test
npm run build
python3 -m unittest discover -s tests -v
```

### 3. Validate and Deploy the Helm Chart

```bash
helm lint deployments/helm/ai-models --strict
helm template ai-models deployments/helm/ai-models | python3 -m openshift_scc_lint -

oc new-project ai-models
oc apply -f deployments/openshift/rbac/ -n ai-models
oc apply -f deployments/openshift/storage/ -n ai-models
helm upgrade --install ai-models deployments/helm/ai-models -n ai-models
```

See [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) for full Terraform, Ansible, and monitoring instructions.

## Contributing & Security

- Contributions, bug reports, SCC rule additions, and manifest improvements are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- To report a security vulnerability privately, see [SECURITY.md](SECURITY.md).

## License

Licensed under the [Apache License 2.0](LICENSE) — see [NOTICE](NOTICE) for attribution details.
