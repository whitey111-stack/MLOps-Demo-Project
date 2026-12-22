"""Unit, SARIF, CLI, and regression tests for openshift_scc_lint and scripts/verify-restricted-v2.py."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import openshift_scc_lint as verifier  # noqa: E402

SCRIPT_PATH = REPO_ROOT / "scripts" / "verify-restricted-v2.py"
spec = importlib.util.spec_from_file_location("verify_restricted_v2_script", SCRIPT_PATH)
assert spec and spec.loader
legacy_script = importlib.util.module_from_spec(spec)
sys.modules["verify_restricted_v2_script"] = legacy_script
spec.loader.exec_module(legacy_script)


COMPLIANT_DEPLOYMENT = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: compliant-llm
spec:
  template:
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: vllm
          image: vllm/vllm-openai:v0.6.4
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          ports:
            - containerPort: 8080
"""

BAD_DEPLOYMENT = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: bad-workload
spec:
  template:
    spec:
      hostNetwork: true
      securityContext:
        runAsUser: 1000
        fsGroup: 1000
      volumes:
        - name: host-vol
          hostPath:
            path: /var/log
      containers:
        - name: app
          image: nginx:latest
          securityContext:
            privileged: true
            capabilities:
              add:
                - SYS_ADMIN
          ports:
            - containerPort: 80
"""


class VerifyRestrictedV2Tests(unittest.TestCase):
    def test_compliant_deployment_has_no_violations(self) -> None:
        count, violations = verifier.check_yaml_stream(COMPLIANT_DEPLOYMENT, "inline.yaml")
        self.assertEqual(count, 1)
        self.assertEqual(violations, [])

    def test_strict_profile_requires_automount_false(self) -> None:
        missing_automount = COMPLIANT_DEPLOYMENT.replace(
            "      automountServiceAccountToken: false\n", ""
        )
        _, standard_violations = verifier.check_yaml_stream(
            missing_automount, "inline.yaml", profile="restricted-v2"
        )
        self.assertEqual(standard_violations, [])

        _, strict_violations = verifier.check_yaml_stream(
            missing_automount, "inline.yaml", profile="restricted-v2-strict"
        )
        self.assertEqual(len(strict_violations), 1)
        self.assertEqual(strict_violations[0].rule_id, "SCC011")

    def test_non_workload_documents_are_ignored(self) -> None:
        svc = """
apiVersion: v1
kind: Service
metadata:
  name: test-svc
spec:
  ports:
    - port: 80
      targetPort: 8080
"""
        count, violations = verifier.check_yaml_stream(svc, "svc.yaml")
        self.assertEqual(count, 0)
        self.assertEqual(violations, [])

    def test_detects_hardcoded_uid_gid_and_missing_security_controls(self) -> None:
        count, violations = verifier.check_yaml_stream(BAD_DEPLOYMENT, "bad.yaml")
        self.assertEqual(count, 1)
        rules = {v.rule for v in violations}
        rule_ids = {v.rule_id for v in violations}
        self.assertIn("pod.hostNetwork", rules)
        self.assertIn("pod.volumes.hostPath", rules)
        self.assertIn("pod.securityContext.runAsUser", rules)
        self.assertIn("pod.securityContext.fsGroup", rules)
        self.assertIn("containers[app].privileged", rules)
        self.assertIn("containers[app].runAsNonRoot", rules)
        self.assertIn("containers[app].allowPrivilegeEscalation", rules)
        self.assertIn("containers[app].capabilities.drop", rules)
        self.assertIn("containers[app].capabilities.add", rules)
        self.assertIn("containers[app].seccompProfile", rules)
        self.assertIn("containers[app].ports", rules)
        self.assertTrue({"SCC001", "SCC002", "SCC003", "SCC004", "SCC005", "SCC006", "SCC007", "SCC008", "SCC009", "SCC010"}.issubset(rule_ids))

    def test_sarif_output_is_valid_2_1_0(self) -> None:
        _, violations = verifier.check_yaml_stream(BAD_DEPLOYMENT, "manifests/bad.yaml")
        sarif = verifier.to_sarif(violations)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"]), 1)
        run = sarif["runs"][0]
        self.assertEqual(run["tool"]["driver"]["name"], "openshift-scc-lint")
        self.assertGreaterEqual(len(run["tool"]["driver"]["rules"]), 10)
        self.assertEqual(len(run["results"]), len(violations))
        self.assertEqual(
            run["results"][0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
            "manifests/bad.yaml",
        )

    def test_cronjob_workloads_are_inspected(self) -> None:
        cronjob = """
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-eval
spec:
  schedule: "0 2 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          securityContext:
            runAsNonRoot: true
            seccompProfile:
              type: RuntimeDefault
          containers:
            - name: runner
              image: python:3.11-slim
              securityContext:
                allowPrivilegeEscalation: false
                capabilities:
                  drop: ["ALL"]
"""
        count, violations = verifier.check_yaml_stream(cronjob, "cron.yaml")
        self.assertEqual(count, 1)
        self.assertEqual(violations, [])

    def test_cli_stdin_json_and_sarif_file_output(self) -> None:
        buf = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(COMPLIANT_DEPLOYMENT)):
            with redirect_stdout(buf):
                rc = verifier.main(["--format", "json", "-"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["compliant"])
        self.assertEqual(parsed["workloads_checked"], 1)
        self.assertEqual(parsed["violation_count"], 0)

        with tempfile.TemporaryDirectory() as tmpdir:
            sarif_path = Path(tmpdir) / "report.sarif"
            out_buf = io.StringIO()
            with mock.patch.object(sys, "stdin", io.StringIO(COMPLIANT_DEPLOYMENT)):
                with redirect_stdout(out_buf):
                    rc2 = verifier.main(["--format", "sarif", "--output", str(sarif_path), "-"])
            self.assertEqual(rc2, 0)
            self.assertTrue(sarif_path.is_file())
            sarif_doc = json.loads(sarif_path.read_text(encoding="utf-8"))
            self.assertEqual(sarif_doc["version"], "2.1.0")
            self.assertEqual(sarif_doc["runs"][0]["results"], [])

    def test_repo_openshift_manifests_are_compliant_via_package_and_legacy_script(self) -> None:
        openshift_dir = REPO_ROOT / "deployments" / "openshift"
        buf1 = io.StringIO()
        with redirect_stdout(buf1):
            rc1 = verifier.main(["--profile", "restricted-v2-strict", str(openshift_dir)])
        self.assertEqual(rc1, 0, msg=buf1.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = legacy_script.main([str(openshift_dir)])
        self.assertEqual(rc2, 0, msg=buf2.getvalue())


if __name__ == "__main__":
    unittest.main()
