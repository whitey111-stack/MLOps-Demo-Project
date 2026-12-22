"""OpenShift restricted-v2 SCC compliance verifier for Kubernetes/OpenShift manifests."""

from .verifier import (
    ALLOWED_ADD_CAPABILITIES,
    ALLOWED_SECCOMP_TYPES,
    RULE_CATALOG,
    WORKLOAD_KINDS,
    Violation,
    check_document,
    check_yaml_stream,
    extract_pod_spec,
    iter_manifest_files,
    to_sarif,
)
from .cli import main

__version__ = "1.2.0"

__all__ = [
    "__version__",
    "ALLOWED_ADD_CAPABILITIES",
    "ALLOWED_SECCOMP_TYPES",
    "RULE_CATALOG",
    "WORKLOAD_KINDS",
    "Violation",
    "check_document",
    "check_yaml_stream",
    "extract_pod_spec",
    "iter_manifest_files",
    "to_sarif",
    "main",
]
