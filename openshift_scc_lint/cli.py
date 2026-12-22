"""Command-line interface for openshift-scc-lint."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

import yaml

from .verifier import Violation, check_yaml_stream, iter_manifest_files, to_sarif

__version__ = "1.2.0"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="openshift-scc-lint",
        description="Verify Kubernetes/OpenShift manifests against OpenShift restricted-v2 SCC rules.",
    )
    parser.add_argument(
        "targets",
        nargs="+",
        help="YAML files, directories containing YAML manifests, or '-' to read from stdin.",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--profile",
        choices=("restricted-v2", "restricted-v2-strict"),
        default="restricted-v2",
        help="Security policy profile (default: restricted-v2).",
    )
    parser.add_argument(
        "--output",
        default="",
        help="Optional file path to write formatted report output in addition to console summary.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def format_report(
    fmt: str,
    total_workloads: int,
    violations: List[Violation],
) -> str:
    if fmt == "json":
        payload = {
            "compliant": len(violations) == 0,
            "workloads_checked": total_workloads,
            "violation_count": len(violations),
            "violations": [v.to_dict() for v in violations],
        }
        return json.dumps(payload, indent=2)
    if fmt == "sarif":
        return json.dumps(to_sarif(violations, tool_version=__version__), indent=2)
    if violations:
        lines = [
            f"FAIL: {len(violations)} restricted-v2 violation(s) across {total_workloads} workload(s):"
        ]
        for v in violations:
            lines.append(f"  - [{v.rule_id}] [{v.source}] {v.kind}/{v.name} ({v.rule}): {v.message}")
        return "\n".join(lines)
    return f"PASS: {total_workloads} workload(s) verified compliant with OpenShift restricted-v2 SCC."


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    total_workloads = 0
    all_violations: List[Violation] = []

    try:
        for target in args.targets:
            if target == "-":
                content = sys.stdin.read()
                count, violations = check_yaml_stream(content, "<stdin>", profile=args.profile)
                total_workloads += count
                all_violations.extend(violations)
            else:
                for manifest_path in iter_manifest_files([target]):
                    content = manifest_path.read_text(encoding="utf-8")
                    count, violations = check_yaml_stream(
                        content, str(manifest_path), profile=args.profile
                    )
                    total_workloads += count
                    all_violations.extend(violations)
    except (FileNotFoundError, yaml.YAMLError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    rendered = format_report(args.format, total_workloads, all_violations)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
        print(
            f"Wrote {args.format.upper()} report ({len(all_violations)} violation(s) across {total_workloads} workload(s)) to {out_path}"
        )
    else:
        print(rendered)

    return 0 if not all_violations else 1


def console_main() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    console_main()
