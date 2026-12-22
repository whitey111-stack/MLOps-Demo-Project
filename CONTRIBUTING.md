# Contributing to OpenShift MLOps Kit

Thank you for your interest in contributing. Issues, documentation fixes, Helm template improvements, and dashboard enhancements are all welcome.

## Development Workflow

1. Fork the repository and create a branch from `main`:
   ```bash
   git checkout -b fix/short-description
   ```
2. Install dependencies and run local checks before pushing:
   ```bash
   npm ci
   npm run lint
   npm test
   npm run build
   ```
3. If you edit Helm charts or Kubernetes/OpenShift manifests, verify locally when tools are available:
   ```bash
   helm lint deployments/helm/ai-models --strict
   helm template ai-models deployments/helm/ai-models > /dev/null
   shellcheck scripts/deploy-model.sh
   ```
4. Open a pull request describing the problem solved, how it was tested, and any breaking configuration changes.

## Guidelines

- Keep OpenShift manifests compatible with the `restricted-v2` Security Context Constraint (non-root, no hardcoded UID/GID, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
- Avoid committing secrets, cluster tokens, or `.tfvars` files containing environment credentials.
- Write or update unit tests in `src/**/*.test.js(x)` when changing dashboard logic or Prometheus query parsing.

## License

By contributing, you agree that your contributions will be licensed under the Apache License 2.0 (`LICENSE`).
