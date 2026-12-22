# Architecture

This document outlines the technical design of **OpenShift MLOps Kit** and explains how each component satisfies OpenShift 4.x `restricted-v2` Security Context Constraint (SCC) policies.

## System Topology

```mermaid
flowchart LR
    User["Client / Operator"] --> RouteLLM["OpenShift Route (Edge TLS)"]
    User --> RouteUI["Dashboard Route (Edge TLS)"]

    subgraph OpenShift["OpenShift 4.x Namespace (restricted-v2 SCC)"]
        RouteLLM --> SvcLLM["Service :80 -> :8080"]
        SvcLLM --> VLLM["vLLM / LLaMA Pod (GPU, arbitrary UID)"]
        SvcSD["SDXL Service :80 -> :8080"] --> SDXL["Stable Diffusion XL Pod (GPU, arbitrary UID)"]
        RouteUI --> SvcUI["Dashboard Service :80 -> :8080"]
        SvcUI --> UI["Telemetry UI (nginx-unprivileged :8080)"]

        VLLM --> PVC1["Model & Cache PVCs"]
        SDXL --> PVC1
        NP["NetworkPolicy (openshift-ingress + openshift-monitoring)"] -.-> VLLM
        NP -.-> SDXL
        NP -.-> UI
    end

    subgraph Observability["Monitoring Stack"]
        SM["Prometheus ServiceMonitor"] --> VLLM
        SM --> SDXL
        DCGM["NVIDIA DCGM Exporter"] --> Prom["Prometheus"]
        SM --> Prom
        Prom --> Grafana["Grafana Dashboard"]
        UI -->|"HTTP API v1 (/api/v1/query & /alerts)"| Prom
    end
```

## OpenShift `restricted-v2` SCC Design Decisions

Standard upstream Kubernetes AI manifests frequently fail admission on OpenShift 4.x because OpenShift enforces `restricted-v2` by default. Every workload in this repository follows six strict invariants enforced automatically in CI by `scripts/verify-restricted-v2.py`:

1. **Dynamic Namespace UID/GID Allocation**: Pod and container specs intentionally omit hardcoded `runAsUser`, `runAsGroup`, and `fsGroup` values so OpenShift's namespace UID range allocator assigns an arbitrary non-root UID cleanly.
2. **Non-Root Enforcement**: `podSecurityContext.runAsNonRoot: true` is required across all inference and dashboard workloads.
3. **Privilege Dropping**: Every container sets `allowPrivilegeEscalation: false` and drops `ALL` Linux capabilities (`capabilities.drop: ["ALL"]`), with `seccompProfile.type: RuntimeDefault`.
4. **Unprivileged Listening Ports**: Inference endpoints and the `nginxinc/nginx-unprivileged` dashboard bind port `8080` rather than privileged port `80`.
5. **No Host Escalation or `hostPath` Mounts**: `hostNetwork`, `hostPID`, `hostIPC`, and `hostPath` volumes are disallowed; model weights and Hugging Face caches mount onto `PersistentVolumeClaim` resources instead.
6. **Least-Privilege ServiceAccount & Ingress**: Workloads use a dedicated `ServiceAccount` (`ai-model-sa`) with `automountServiceAccountToken: false` and a `NetworkPolicy` permitting ingress only from same-namespace pods, `openshift-ingress`, and `openshift-monitoring`.

## Telemetry Dashboard Data Flow

- **Live Mode**: When configured via `VITE_PROMETHEUS_URL` or the header input bar, `src/lib/prometheus.js` executes PromQL instant queries (`/api/v1/query`) for P95 inference latency, average GPU utilization (`nvidia_gpu_utilization_gpu`), active/total model targets, and 5-minute error rate, alongside active firing/pending alerts (`/api/v1/alerts`).
- **Sample Mode Fallback**: If no Prometheus URL is configured or the endpoint is unreachable (such as local evaluation or static previews), the UI falls back cleanly to representative sample telemetry in `src/data/sampleTelemetry.js` and surfaces connection errors transparently.

## Automated Verification Pipeline

GitHub Actions (`.github/workflows/ci.yml`) enforces four independent gates on every push and pull request:

1. **Frontend Gate**: ESLint (`--max-warnings 0`), Vitest + React Testing Library unit/component tests, and Vite production build.
2. **SCC Verifier Gate**: Python `unittest` suite (`tests/test_verify_restricted_v2.py`) verifying compliant manifests, violation detection across all `restricted-v2` rules, stdin piping, and JSON reporting.
3. **Helm & Manifest Gate**: `helm lint --strict`, `helm template` rendering, `verify-restricted-v2.py` enforcement against both `deployments/openshift/` and rendered Helm manifests, and YAML parsing checks across Prometheus/Ansible configs.
4. **Script Gate**: `shellcheck` static analysis on `scripts/deploy-model.sh`.
