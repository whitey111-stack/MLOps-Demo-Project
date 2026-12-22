#!/usr/bin/env python3
"""Backward-compatible wrapper around the installable `openshift_scc_lint` package.

Usage:
  python3 scripts/verify-restricted-v2.py deployments/openshift
  helm template ai-models deployments/helm/ai-models | python3 scripts/verify-restricted-v2.py -
  python3 scripts/verify-restricted-v2.py --format sarif --output scc.sarif deployments/openshift
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from openshift_scc_lint.cli import main  # noqa: E402
from openshift_scc_lint.verifier import (  # noqa: E402, F401
    Violation,
    check_document,
    check_yaml_stream,
    extract_pod_spec,
    iter_manifest_files,
    to_sarif,
)

if __name__ == "__main__":
    raise SystemExit(main())
