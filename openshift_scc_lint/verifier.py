"""Core OpenShift 4.x restricted-v2 SCC manifest verification engine and SARIF exporter."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import yaml

WORKLOAD_KINDS = {
    "Pod",
    "Deployment",
    "StatefulSet",
    "DaemonSet",
    "ReplicaSet",
    "ReplicationController",
    "Job",
    "CronJob",
}

ALLOWED_SECCOMP_TYPES = {"RuntimeDefault", "Localhost"}
ALLOWED_ADD_CAPABILITIES = {"NET_BIND_SERVICE"}
YAML_SUFFIXES = {".yaml", ".yml"}

RULE_CATALOG: Dict[str, Dict[str, str]] = {
    "SCC001": {
        "name": "DisallowHostNamespaces",
        "shortDescription": "Host namespaces (hostNetwork, hostPID, hostIPC) are disallowed under restricted-v2 SCC.",
        "level": "error",
    },
    "SCC002": {
        "name": "DisallowHostPathVolumes",
        "shortDescription": "hostPath volumes are disallowed under restricted-v2 SCC.",
        "level": "error",
    },
    "SCC003": {
        "name": "OmitHardcodedUidGid",
        "shortDescription": "Omit hardcoded runAsUser, runAsGroup, and fsGroup so OpenShift can allocate namespace UID/GID ranges.",
        "level": "error",
    },
    "SCC004": {
        "name": "DisallowPrivilegedContainers",
        "shortDescription": "Containers must not run with privileged: true.",
        "level": "error",
    },
    "SCC005": {
        "name": "RequireRunAsNonRoot",
        "shortDescription": "Workloads must enforce runAsNonRoot: true at pod or container level.",
        "level": "error",
    },
    "SCC006": {
        "name": "DisablePrivilegeEscalation",
        "shortDescription": "Containers must explicitly set allowPrivilegeEscalation: false.",
        "level": "error",
    },
    "SCC007": {
        "name": "DropAllCapabilities",
        "shortDescription": "Containers must drop ALL Linux capabilities.",
        "level": "error",
    },
    "SCC008": {
        "name": "RestrictAddedCapabilities",
        "shortDescription": "Containers may only add NET_BIND_SERVICE under restricted-v2 SCC.",
        "level": "error",
    },
    "SCC009": {
        "name": "RequireSeccompProfile",
        "shortDescription": "Workloads must configure seccompProfile.type as RuntimeDefault or Localhost.",
        "level": "error",
    },
    "SCC010": {
        "name": "RequireUnprivilegedPorts",
        "shortDescription": "Container ports should bind unprivileged ports (>= 1024).",
        "level": "error",
    },
    "SCC011": {
        "name": "StrictServiceAccountToken",
        "shortDescription": "Strict profile recommends automountServiceAccountToken: false unless Kubernetes API access is required.",
        "level": "warning",
    },
}


@dataclass(frozen=True)
class Violation:
    source: str
    kind: str
    name: str
    rule_id: str
    rule: str
    message: str

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


def extract_pod_spec(doc: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Return the PodSpec dictionary for supported workload kinds, or None."""
    kind = doc.get("kind")
    if kind not in WORKLOAD_KINDS:
        return None
    spec = doc.get("spec")
    if not isinstance(spec, dict):
        return None
    if kind == "Pod":
        return spec
    if kind == "CronJob":
        job_template = spec.get("jobTemplate") or {}
        job_spec = job_template.get("spec") or {}
        template = job_spec.get("template") or {}
        pod_spec = template.get("spec")
        return pod_spec if isinstance(pod_spec, dict) else None
    template = spec.get("template") or {}
    pod_spec = template.get("spec")
    return pod_spec if isinstance(pod_spec, dict) else None


def _has_valid_seccomp(sec_ctx: Optional[dict[str, Any]]) -> bool:
    if not isinstance(sec_ctx, dict):
        return False
    profile = sec_ctx.get("seccompProfile")
    if not isinstance(profile, dict):
        return False
    return profile.get("type") in ALLOWED_SECCOMP_TYPES


def check_document(
    doc: Any,
    source: str,
    *,
    profile: str = "restricted-v2",
) -> List[Violation]:
    """Validate a single parsed Kubernetes/OpenShift YAML document."""
    if not isinstance(doc, dict):
        return []

    pod_spec = extract_pod_spec(doc)
    if pod_spec is None:
        return []

    kind = str(doc.get("kind", "Unknown"))
    metadata = doc.get("metadata") or {}
    name = str(metadata.get("name", "<unnamed>"))
    violations: List[Violation] = []

    def add(rule_id: str, rule: str, message: str) -> None:
        violations.append(
            Violation(
                source=source,
                kind=kind,
                name=name,
                rule_id=rule_id,
                rule=rule,
                message=message,
            )
        )

    # 1. Host namespaces must not be enabled
    for field in ("hostNetwork", "hostPID", "hostIPC"):
        if pod_spec.get(field) is True:
            add(
                "SCC001",
                f"pod.{field}",
                f"`spec.{field}` must not be true under restricted-v2 SCC",
            )

    # 2. hostPath volumes are disallowed under restricted-v2
    for vol in pod_spec.get("volumes") or []:
        if isinstance(vol, dict) and "hostPath" in vol and vol["hostPath"] is not None:
            vol_name = vol.get("name", "<unnamed>")
            add(
                "SCC002",
                "pod.volumes.hostPath",
                f"volume `{vol_name}` uses `hostPath`, which is disallowed under restricted-v2 SCC",
            )

    # 3. Pod-level securityContext checks
    pod_sc = pod_spec.get("securityContext")
    if not isinstance(pod_sc, dict):
        pod_sc = {}

    if pod_sc.get("runAsUser") is not None:
        add(
            "SCC003",
            "pod.securityContext.runAsUser",
            "omit hardcoded `pod.securityContext.runAsUser` so OpenShift can allocate namespace UIDs",
        )
    if pod_sc.get("fsGroup") is not None:
        add(
            "SCC003",
            "pod.securityContext.fsGroup",
            "omit hardcoded `pod.securityContext.fsGroup` so OpenShift can allocate namespace GIDs",
        )
    if pod_sc.get("runAsGroup") is not None:
        add(
            "SCC003",
            "pod.securityContext.runAsGroup",
            "omit hardcoded `pod.securityContext.runAsGroup` so OpenShift can allocate namespace GIDs",
        )

    if profile == "restricted-v2-strict" and pod_spec.get("automountServiceAccountToken") is not False:
        add(
            "SCC011",
            "pod.automountServiceAccountToken",
            "strict profile requires `automountServiceAccountToken: false` on PodSpec",
        )

    pod_run_as_non_root = pod_sc.get("runAsNonRoot") is True
    pod_seccomp_ok = _has_valid_seccomp(pod_sc)

    # 4. Container & initContainer checks
    containers: List[Tuple[str, dict[str, Any]]] = []
    for section in ("initContainers", "containers"):
        for item in pod_spec.get(section) or []:
            if isinstance(item, dict):
                containers.append((section, item))

    for section, container in containers:
        c_name = str(container.get("name", "<unnamed>"))
        prefix = f"{section}[{c_name}]"
        c_sc = container.get("securityContext")
        if not isinstance(c_sc, dict):
            c_sc = {}

        if c_sc.get("privileged") is True:
            add("SCC004", f"{prefix}.privileged", f"{prefix} must not set `privileged: true`")

        if c_sc.get("runAsUser") is not None:
            add(
                "SCC003",
                f"{prefix}.runAsUser",
                f"{prefix} must omit hardcoded `runAsUser` for OpenShift namespace UID allocation",
            )
        if c_sc.get("runAsGroup") is not None:
            add(
                "SCC003",
                f"{prefix}.runAsGroup",
                f"{prefix} must omit hardcoded `runAsGroup` for OpenShift namespace GID allocation",
            )

        c_run_as_non_root = c_sc.get("runAsNonRoot")
        if c_run_as_non_root is False or (c_run_as_non_root is not True and not pod_run_as_non_root):
            add(
                "SCC005",
                f"{prefix}.runAsNonRoot",
                f"{prefix} requires `runAsNonRoot: true` at the pod or container securityContext level",
            )

        if c_sc.get("allowPrivilegeEscalation") is not False:
            add(
                "SCC006",
                f"{prefix}.allowPrivilegeEscalation",
                f"{prefix} must explicitly set `allowPrivilegeEscalation: false`",
            )

        caps = c_sc.get("capabilities")
        if not isinstance(caps, dict):
            caps = {}
        dropped = {str(cap).upper() for cap in (caps.get("drop") or [])}
        if "ALL" not in dropped:
            add(
                "SCC007",
                f"{prefix}.capabilities.drop",
                f"{prefix} must drop `ALL` Linux capabilities (`capabilities.drop: [ALL]`)",
            )

        added = {str(cap).upper() for cap in (caps.get("add") or [])}
        disallowed_added = sorted(added - ALLOWED_ADD_CAPABILITIES)
        if disallowed_added:
            add(
                "SCC008",
                f"{prefix}.capabilities.add",
                f"{prefix} adds disallowed capabilities under restricted-v2: {', '.join(disallowed_added)}",
            )

        if not (pod_seccomp_ok or _has_valid_seccomp(c_sc)):
            add(
                "SCC009",
                f"{prefix}.seccompProfile",
                f"{prefix} requires `seccompProfile.type` set to `RuntimeDefault` or `Localhost`",
            )

        for port in container.get("ports") or []:
            if isinstance(port, dict):
                port_num = port.get("containerPort")
                if isinstance(port_num, int) and port_num < 1024:
                    add(
                        "SCC010",
                        f"{prefix}.ports",
                        f"{prefix} binds privileged containerPort {port_num}; use an unprivileged port (>= 1024)",
                    )

    return violations


def check_yaml_stream(
    stream: str,
    source: str,
    *,
    profile: str = "restricted-v2",
) -> Tuple[int, List[Violation]]:
    """Parse a multi-document YAML string and return (workload_count, violations)."""
    workloads = 0
    violations: List[Violation] = []
    for doc in yaml.safe_load_all(stream):
        if isinstance(doc, dict) and extract_pod_spec(doc) is not None:
            workloads += 1
        violations.extend(check_document(doc, source, profile=profile))
    return workloads, violations


def iter_manifest_files(paths: Iterable[str]) -> List[Path]:
    """Expand file and directory paths into a sorted list of YAML manifest files."""
    files: List[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            for candidate in sorted(path.rglob("*")):
                if candidate.is_file() and candidate.suffix.lower() in YAML_SUFFIXES:
                    files.append(candidate)
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"Path not found: {raw}")
    return files


def to_sarif(violations: Iterable[Violation], tool_version: str = "1.2.0") -> Dict[str, Any]:
    """Convert violations to a SARIF 2.1.0 dictionary compatible with GitHub Code Scanning."""
    rules = [
        {
            "id": rule_id,
            "name": meta["name"],
            "shortDescription": {"text": meta["shortDescription"]},
            "defaultConfiguration": {"level": meta["level"]},
        }
        for rule_id, meta in sorted(RULE_CATALOG.items())
    ]

    results = []
    for v in violations:
        uri = v.source.replace("\\", "/")
        if uri == "<stdin>":
            uri = "stdin.yaml"
        level = RULE_CATALOG.get(v.rule_id, {}).get("level", "error")
        results.append(
            {
                "ruleId": v.rule_id,
                "level": level,
                "message": {"text": f"{v.kind}/{v.name} ({v.rule}): {v.message}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri},
                        }
                    }
                ],
            }
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "openshift-scc-lint",
                        "version": tool_version,
                        "informationUri": "https://github.com/whitey111-stack/MLOps-Demo-Project",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
