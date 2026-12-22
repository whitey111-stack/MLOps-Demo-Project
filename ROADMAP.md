# Roadmap

This roadmap tracks planned open-source milestones for **OpenShift MLOps Kit** and its standalone `restricted-v2` SCC verification tooling.

## v1.1 (Current)

- Standalone `scripts/verify-restricted-v2.py` CLI verifier for raw YAML manifests and piped `helm template` streams (text and JSON output) with unit/regression test coverage.
- Complete Helm chart coverage including optional telemetry dashboard Deployment, Service, and edge-TLS OpenShift Route.
- Automated tagged Helm chart packaging (`helm package` + `SHA256SUMS.txt`) and Dependabot security updates.

## v1.2 (Next)

- **Expanded `restricted-v2` Verifier Rules & Packaging**: Package `verify-restricted-v2` as an installable Python CLI / pre-commit hook supporting PodSecurity Admission (`restricted`) parity checks, writable `emptyDir` cache mount validation (for read-only root filesystems), and SARIF output for GitHub Code Scanning.
- **OpenShift AI / KServe ServingRuntime Profiles**: Add optional `ServingRuntime` and `InferenceService` templates alongside raw Deployments for teams running Red Hat OpenShift AI (RHOAI) or upstream KServe.
- **KEDA GPU & Queue-Depth Autoscaling**: Complement CPU/memory HPA templates with Prometheus/DCGM-driven `ScaledObject` manifests for vLLM request queue length and KV-cache saturation.
- **Prometheus Range-Query Telemetry**: Upgrade `src/lib/prometheus.js` to fetch live `/api/v1/query_range` time-series data for latency, throughput, and GPU memory charts instead of instant scalar snapshots alone.

## v2.0 (Planned)

- **Multi-Node Tensor-Parallel Inference Templates**: Add LeaderWorkerSet / Ray-based multi-GPU templates validated under OpenShift `restricted-v2` constraints for 70B+ open-weights models.
- **OCI Helm Chart & Container Publishing**: Automated multi-arch container image builds and signed OCI Helm chart releases published to `ghcr.io` with provenance attestations.
- **Pluggable Policy Packs**: Support custom SCC policy profiles (e.g., `restricted-v2`, `nonroot-v2`, and air-gapped registry digest enforcement) in the verifier CLI.
