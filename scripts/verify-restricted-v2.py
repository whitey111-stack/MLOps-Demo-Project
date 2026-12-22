#!/usr/bin/env python3
"""OpenShift restricted-v2 SCC compliance verifier for Kubernetes/OpenShift manifests.

Validates raw YAML manifest files, directories, or piped `helm template` output
against OpenShift 4.x `restricted-v2` Security Context Constraint requirements:

  - Non-root execution (`runAsNonRoot: true`) without hardcoded UID/GID ranges
  - No `privileged: true`, `hostNetwork`, `hostPID`, `hostIPC`, or `hostPath` volumes
  - `allowPrivilegeEscalation: false` on every container and initContainer
  - `capabilities.drop` includes `ALL`; `capabilities.add` permits only `NET_BIND_SERVICE`
  - `seccompProfile.type` set to `RuntimeDefault` or `Localhost`
  - Unprivileged container ports (`>= 1024`)

Usage:
  python3 scripts/verify-restricted-v2.py deployments/openshift
  helm template ai-models deployments/helm/ai-models | python3 scripts/verify-restricted-v2.py -
  python3 scripts/verify-restricted-v2.py --format json deployments/openshift
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, List, Optional, Tuple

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


@dataclass(frozen=True)
class Violation:
    source: str
    kind: str
    name: str
    rule: str
    message: str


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


def check_document(doc: Any, source: str) -> List[Violation]:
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

    def add(rule: str, message: str) -> None:
        violations.append(
            Violation(source=source, kind=kind, name=name, rule=rule, message=message)
        )

    # 1. Host namespaces must not be enabled
    for field in ("hostNetwork", "hostPID", "hostIPC"):
        if pod_spec.get(field) is True:
            add(f"pod.{field}", f"`spec.{field}` must not be true under restricted-v2 SCC")

    # 2. hostPath volumes are disallowed under restricted-v2
    for vol in pod_spec.get("volumes") or []:
        if isinstance(vol, dict) and "hostPath" in vol and vol["hostPath"] is not None:
            vol_name = vol.get("name", "<unnamed>")
            add(
                "pod.volumes.hostPath",
                f"volume `{vol_name}` uses `hostPath`, which is disallowed under restricted-v2 SCC",
            )

    # 3. Pod-level securityContext checks
    pod_sc = pod_spec.get("securityContext")
    if not isinstance(pod_sc, dict):
        pod_sc = {}

    if pod_sc.get("runAsUser") is not None:
        add(
            "pod.securityContext.runAsUser",
            "omit hardcoded `pod.securityContext.runAsUser` so OpenShift can allocate namespace UIDs",
        )
    if pod_sc.get("fsGroup") is not None:
        add(
            "pod.securityContext.fsGroup",
            "omit hardcoded `pod.securityContext.fsGroup` so OpenShift can allocate namespace GIDs",
        )
    if pod_sc.get("runAsGroup") is not None:
        add(
            "pod.securityContext.runAsGroup",
            "omit hardcoded `pod.securityContext.runAsGroup` so OpenShift can allocate namespace GIDs",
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
            add(f"{prefix}.privileged", f"{prefix} must not set `privileged: true`")

        if c_sc.get("runAsUser") is not None:
            add(
                f"{prefix}.runAsUser",
                f"{prefix} must omit hardcoded `runAsUser` for OpenShift namespace UID allocation",
            )
        if c_sc.get("runAsGroup") is not None:
            add(
                f"{prefix}.runAsGroup",
                f"{prefix} must omit hardcoded `runAsGroup` for OpenShift namespace GID allocation",
            )

        c_run_as_non_root = c_sc.get("runAsNonRoot")
        if c_run_as_non_root is False or (c_run_as_non_root is not True and not pod_run_as_non_root):
            add(
                f"{prefix}.runAsNonRoot",
                f"{prefix} requires `runAsNonRoot: true` at the pod or container securityContext level",
            )

        if c_sc.get("allowPrivilegeEscalation") is not False:
            add(
                f"{prefix}.allowPrivilegeEscalation",
                f"{prefix} must explicitly set `allowPrivilegeEscalation: false`",
            )

        caps = c_sc.get("capabilities")
        if not isinstance(caps, dict):
            caps = {}
        dropped = {str(cap).upper() for cap in (caps.get("drop") or [])}
        if "ALL" not in dropped:
            add(
                f"{prefix}.capabilities.drop",
                f"{prefix} must drop `ALL` Linux capabilities (`capabilities.drop: [ALL]`)",
            )

        added = {str(cap).upper() for cap in (caps.get("add") or [])}
        disallowed_added = sorted(added - ALLOWED_ADD_CAPABILITIES)
        if disallowed_added:
            add(
                f"{prefix}.capabilities.add",
                f"{prefix} adds disallowed capabilities under restricted-v2: {', '.join(disallowed_added)}",
            )

        if not (pod_seccomp_ok or _has_valid_seccomp(c_sc)):
            add(
                f"{prefix}.seccompProfile",
                f"{prefix} requires `seccompProfile.type` set to `RuntimeDefault` or `Localhost`",
            )

        for port in container.get("ports") or []:
            if isinstance(port, dict):
                port_num = port.get("containerPort")
                if isinstance(port_num, int) and port_num < 1024:
                    add(
                        f"{prefix}.ports",
                        f"{prefix} binds privileged containerPort {port_num}; use an unprivileged port (>= 1024)",
                    )

    return violations


def check_yaml_stream(stream: str, source: str) -> Tuple[int, List[Violation]]:
    """Parse a multi-document YAML string and return (workload_count, violations)."""
    workloads = 0
    violations: List[Violation] = []
    for doc in yaml.safe_load_all(stream):
        if isinstance(doc, dict) and extract_pod_spec(doc) is not None:
            workloads += 1
        violations.extend(check_document(doc, source))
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


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify Kubernetes/OpenShift manifests against OpenShift restricted-v2 SCC rules."
    )
    parser.add_argument(
        "targets",
        nargs="+",
        help="YAML files, directories containing YAML manifests, or '-' to read from stdin.",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    total_workloads = 0
    all_violations: List[Violation] = []

    try:
        for target in args.targets:
            if target == "-":
                content = sys.stdin.read()
                count, violations = check_yaml_stream(content, "<stdin>")
                total_workloads += count
                all_violations.extend(violations)
            else:
                for manifest_path in iter_manifest_files([target]):
                    content = manifest_path.read_text(encoding="utf-8")
                    count, violations = check_yaml_stream(content, str(manifest_path))
                    total_workloads += count
                    all_violations.extend(violations)
    except (FileNotFoundError, yaml.YAMLError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        payload = {
            "compliant": len(all_violations) == 0,
            "workloads_checked": total_workloads,
            "violation_count": len(all_violations),
            "violations": [asdict(v) for v in all_violations],
        }
        print(json.dumps(payload, indent=2))
    else:
        if all_violations:
            print(
                f"FAIL: {len(all_violations)} restricted-v2 violation(s) across {total_workloads} workload(s):"
            )
            for v in all_violations:
                print(f"  - [{v.source}] {v.kind}/{v.name} ({v.rule}): {v.message}")
        else:
            print(f"PASS: {total_workloads} workload(s) verified compliant with OpenShift restricted-v2 SCC.")

    return 0 if not all_violations else 1


if __name__ == "__main__":
    raise SystemExit(main())
