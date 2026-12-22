# Changelog

All notable changes to this project are documented in this file.

## [1.1.0] - 2026-12-22

### Added
- Standalone OpenShift `restricted-v2` SCC compliance verifier CLI (`scripts/verify-restricted-v2.py`) supporting file/directory scans, piped `helm template` stdin streams, and JSON/text CI output.
- Unit and regression test suite (`tests/test_verify_restricted_v2.py`) integrated into GitHub Actions CI.
- Helm chart templates for the unprivileged telemetry dashboard (`dashboard-deployment.yaml`, `dashboard-service.yaml`, `dashboard-route.yaml`) with edge-TLS Route support.
- `ARCHITECTURE.md`, `ROADMAP.md`, `NOTICE`, `.github/dependabot.yml`, `.github/ISSUE_TEMPLATE/config.yml`, manual GitHub Pages workflow (`.github/workflows/pages.yml`), and tagged Helm chart release workflow (`.github/workflows/release.yml`).
- Configurable `VITE_BASE_PATH` in `vite.config.js` for subpath static deployments.

### Fixed
- Replaced `LICENSE` with canonical SPDX Apache-2.0 text so GitHub and automated tooling reliably detect `Apache-2.0`.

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
