# Roadmap

This roadmap tracks planned open-source milestones for **OpenShift MLOps Kit** and **`openshift-scc-lint`**.

## v1.2 (Current)

- Installable Python package (`openshift-scc-lint`), reusable GitHub Action (`action.yml`), and `pre-commit` hook (`.pre-commit-hooks.yaml`).
- SARIF 2.1.0 output for GitHub Code Scanning, rule catalog (`SCC001`–`SCC011`), and `restricted-v2-strict` policy profile.
- OpenSSF Scorecard supply-chain workflow and automated release artifacts (Helm chart `.tgz` + Python `.whl`/`.tar.gz` + `SHA256SUMS.txt`).

## v1.3 (Next)

- **PyPI, GitHub Marketplace & Artifact Hub Distribution**: Publish `openshift-scc-lint` directly to PyPI with Trusted Publishing (OIDC), list the GitHub Action on GitHub Marketplace, and publish the `ai-models` Helm chart as an OCI registry artifact for Artifact Hub indexing.
- **PodSecurity Admission & Read-Only RootFS Checks**: Add Kubernetes PodSecurity Standards (`restricted`) parity rules and `readOnlyRootFilesystem: true` + `emptyDir` Hugging Face/vLLM cache-mount verification.
- **OpenShift AI / KServe ServingRuntime Profiles**: Add optional `ServingRuntime` and `InferenceService` templates alongside raw Deployments for Red Hat OpenShift AI (RHOAI) and upstream KServe.
- **KEDA GPU & Queue-Depth Autoscaling**: Complement CPU/memory HPA templates with Prometheus/DCGM-driven `ScaledObject` manifests for vLLM request queue length and KV-cache saturation.
- **Prometheus Range-Query Telemetry**: Upgrade `src/lib/prometheus.js` to fetch live `/api/v1/query_range` time-series data for latency, throughput, and GPU memory charts.

## v2.0 (Planned)

- **Multi-Node Tensor-Parallel Inference Templates**: LeaderWorkerSet / Ray-based multi-GPU templates validated under OpenShift `restricted-v2` constraints for 70B+ open-weights models.
- **Pluggable Policy Packs**: Support custom SCC policy profiles (`restricted-v2`, `nonroot-v2`, and air-gapped image-digest enforcement) and Helm plugin packaging (`helm scc-lint`).
