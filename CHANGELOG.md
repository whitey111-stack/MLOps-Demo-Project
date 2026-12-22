# Changelog

All notable changes to this project are documented in this file.

## [1.0.0] - 2026-12-22

### Added
- Apache-2.0 `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, and GitHub issue/PR templates.
- GitHub Actions CI workflow (`.github/workflows/ci.yml`) running ESLint, Vitest, Vite production build, `helm lint --strict`, `helm template`, YAML validation, and ShellCheck.
- Complete Helm chart templates under `deployments/helm/ai-models/templates/` (Deployment, Service, Route, ServiceAccount, NetworkPolicy, HPA, ServiceMonitor, and `NOTES.txt`).
- OpenShift RBAC (`deployments/openshift/rbac/`), storage PVCs (`deployments/openshift/storage/`), and NetworkPolicies (`deployments/openshift/network-policies/`).
- Prometheus `ServiceMonitor` and recording rules in `monitoring/prometheus/model-metrics.yaml`.
- Live Prometheus HTTP API v1 telemetry client (`src/lib/prometheus.js`) with sample fallback mode, model filtering/inspection, and Vitest test suite.

### Fixed
- OpenShift `restricted-v2` SCC compatibility in LLaMA and Stable Diffusion manifests (removed hardcoded UID/GID, dropped all Linux capabilities, removed runtime `pip install` and `/root` mount).
- Unprivileged `Dockerfile` and `nginx.conf` (port `8080`, `nginxinc/nginx-unprivileged`, `wget` health check, committed lockfile).
- Interactive tab switching and ARIA roles in `src/components/ui/tabs.jsx`.
- Removed unused scaffold boilerplate, anonymous chart metadata, and ShellCheck issues in `scripts/deploy-model.sh`.
