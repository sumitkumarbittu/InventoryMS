"""Gate integration tests use isolated synthetic Git repositories only."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class CLI(unittest.TestCase):
    def run_cmd(self, *args, ok=True):
        process = subprocess.run(
            args, cwd=self.repo, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            timeout=60, check=False,
        )
        self.assertEqual(process.returncode == 0, ok, process.stdout)
        return process.stdout

    def gate(self, *args, ok=True):
        return self.run_cmd(sys.executable, "scripts/validation/gate.py", *args, ok=ok)

    def commit(self):
        self.run_cmd("git", "add", ".")
        self.run_cmd("git", "commit", "-qm", "synthetic fixture")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns(
            "__pycache__", ".ims-dek", ".git", ".pytest_cache", ".venv",
            "node_modules", "dist", ".mypy_cache", ".ruff_cache", ".env",
            "*.env.local", ".DS_Store", "datasets",
        ))
        for test in (self.repo / "tests/gates").rglob("test_*.py"):
            test.unlink()
        registry = self.repo / "engineering/requirements/registry.json"
        requirements = json.loads(registry.read_text())
        for item in requirements:
            if "00" in item["phases"]:
                item["test_ids"] = ["tests/gates/phase00/test_fixture.py"]
        registry.write_text(json.dumps(requirements))
        (self.repo / ".gitignore").write_text(
            ".ims-dek/\n.pytest_cache/\n__pycache__/\n"
        )
        self.run_cmd("git", "init", "-q")
        self.run_cmd("git", "config", "user.name", "Fixture")
        self.run_cmd("git", "config", "user.email", "fixture@example.invalid")
        self.commit()

    def fixture(self, passing=True, routine=True):
        if routine:
            path = self.repo / "engineering/gates/G00.json"
            gate = json.loads(path.read_text())
            gate["human_decisions"] = []
            path.write_text(json.dumps(gate))
        test = self.repo / "tests/gates/phase00/test_fixture.py"
        test.parent.mkdir(parents=True, exist_ok=True)
        test.write_text("def test_fixture(): assert " + ("True" if passing else "False") + "\n")
        self.commit()
        return test

    def signed_phase(self, phase, key):
        self.gate("verify", "--phase", phase)
        pointer = json.loads((self.repo / f".ims-dek/latest/G{phase}.json").read_text())
        report = self.repo / ".ims-dek" / pointer["path"]
        body = json.loads(report.read_text())
        import hashlib
        decision = Path(self.tmp.name) / f"G{phase}-decision.json"
        decision.write_text(json.dumps({
            "phase": phase, "commit": body["commit"],
            "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
            "decision_scope_sha256": body["decision_scope_sha256"],
            "reviewer": "owner", "review_ref": "synthetic-test-only",
            "decisions": {name: "approved" for name in body["human_decisions"]},
        }))
        self.run_cmd("ssh-keygen", "-Y", "sign", "-f", str(key),
                     "-n", "ims-dek-gate", str(decision))
        self.gate("human-accept", "--phase", phase,
                  "--attestation", str(decision))

    def owner_fixture(self):
        key = Path(self.tmp.name) / "owner_key"
        self.run_cmd("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
        (self.repo / "engineering/trust/allowed_signers").write_text(
            "owner " + key.with_suffix(".pub").read_text()
        )
        self.commit()
        self.fixture(routine=False)
        self.signed_phase("00", key)
        return key

    def small_g01_g02(self, key):
        registry_path = self.repo / "engineering/requirements/registry.json"
        registry = json.loads(registry_path.read_text())
        for phase in ("01", "02"):
            test = self.repo / f"tests/gates/phase{phase}/test_fixture.py"
            test.write_text("def test_fixture(): assert True\n")
            gate_path = self.repo / f"engineering/gates/G{phase}.json"
            gate = json.loads(gate_path.read_text())
            gate["commands"] = [{"id": f"pytest-{phase}", "kind": "pytest",
                                 "args": [f"tests/gates/phase{phase}"], "retained": True}]
            gate_path.write_text(json.dumps(gate))
        for item in registry:
            item["test_ids"] = [f"tests/gates/phase{p}/test_fixture.py"
                                for p in ("00", "01", "02") if p in item["phases"]]
        registry_path.write_text(json.dumps(registry))
        self.commit()
        self.gate("verify", "--phase", "01")
        self.signed_phase("02", key)

    def test_routine_phase_auto_authorizes(self):
        self.fixture()
        self.assertIn("AUTO_AUTHORIZED", self.gate("verify", "--phase", "00"))
        self.assertIn("G00: AUTO_AUTHORIZED", self.gate("status"))
        self.assertIn("PREFLIGHT: PASS", self.gate("preflight", "--phase", "01"))

    def test_failed_verification_never_authorizes(self):
        self.fixture(passing=False)
        self.assertIn("pytest-00: FAIL", self.gate("verify", "--phase", "00", ok=False))
        self.assertFalse((self.repo / ".ims-dek/authorizations/G00.json").exists())

    def test_missing_evidence_blocks(self):
        self.fixture()
        path = self.repo / "engineering/evidence/phase-00/baseline-audit.md"
        path.unlink()
        self.commit()
        self.assertIn("VERIFY: FAIL", self.gate("verify", "--phase", "00", ok=False))
        self.assertFalse((self.repo / ".ims-dek/authorizations/G00.json").exists())

    def test_missing_requirement_trace_blocks(self):
        self.fixture()
        path = self.repo / "engineering/requirements/registry.json"
        registry = json.loads(path.read_text())
        next(item for item in registry if item["id"] == "ENG-01")["test_ids"] = []
        path.write_text(json.dumps(registry))
        self.commit()
        self.assertIn("VERIFY: FAIL", self.gate("verify", "--phase", "00", ok=False))

    def test_open_release_blocker_blocks(self):
        self.fixture()
        path = self.repo / "engineering/defects.json"
        defects = json.loads(path.read_text())
        defects.append({"id": "SYNTHETIC", "gate": "00", "status": "open",
                        "release_blocking": True})
        path.write_text(json.dumps(defects))
        self.commit()
        self.assertIn("VERIFY: FAIL", self.gate("verify", "--phase", "00", ok=False))

    def test_regression_invalidates_authorization(self):
        test = self.fixture()
        self.gate("verify", "--phase", "00")
        test.write_text("def test_fixture(): assert False\n")
        self.commit()
        self.assertIn("pytest-00: FAIL",
                      self.gate("preflight", "--phase", "01", ok=False))

    def test_retained_source_regression_blocks_next_phase(self):
        self.fixture()
        gate_path = self.repo / "engineering/gates/G01.json"
        gate = json.loads(gate_path.read_text())
        gate["commands"] = gate["commands"][:1]
        gate_path.write_text(json.dumps(gate))
        registry_path = self.repo / "engineering/requirements/registry.json"
        registry = json.loads(registry_path.read_text())
        for item in registry:
            if "01" in item["phases"]:
                if "00" in item["phases"]:
                    item["test_ids"].append("tests/gates/phase01/test_fixture.py")
                else:
                    item["test_ids"] = ["tests/gates/phase01/test_fixture.py"]
        registry_path.write_text(json.dumps(registry))
        marker = self.repo / "frontend/src/fixture_marker.txt"
        marker.write_text("healthy")
        test = self.repo / "tests/gates/phase01/test_fixture.py"
        test.write_text(
            "from pathlib import Path\n"
            "def test_source():\n"
            "    assert Path('frontend/src/fixture_marker.txt').read_text() == 'healthy'\n"
        )
        self.commit()
        self.gate("verify", "--phase", "00")
        self.assertIn("AUTO_AUTHORIZED", self.gate("verify", "--phase", "01"))
        marker.write_text("broken")
        self.commit()
        self.assertIn("pytest-01: FAIL",
                      self.gate("preflight", "--phase", "02", ok=False))

    def test_policy_change_reverifies_routine_phase(self):
        self.fixture()
        self.gate("verify", "--phase", "00")
        policy = self.repo / "engineering/policies/core.md"
        policy.write_text(policy.read_text() + "\nSynthetic policy change.\n")
        self.commit()
        self.assertIn("PREFLIGHT: PASS",
                      self.gate("preflight", "--phase", "01"))

    def test_human_decision_cannot_be_faked(self):
        self.fixture(routine=False)
        self.assertIn("HUMAN_REQUIRED", self.gate("verify", "--phase", "00"))
        self.assertIn("not authorized",
                      self.gate("preflight", "--phase", "01", ok=False))
        report_ref = json.loads((self.repo / ".ims-dek/latest/G00.json").read_text())
        report = self.repo / ".ims-dek" / report_ref["path"]
        import hashlib
        fake = Path(self.tmp.name) / "fake-decision.json"
        fake.write_text(json.dumps({
            "phase": "00", "commit": self.run_cmd("git", "rev-parse", "HEAD").strip(),
            "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
            "decision_scope_sha256": json.loads(report.read_text())["decision_scope_sha256"],
            "reviewer": "fake", "review_ref": "fake",
            "decisions": {
                "legacy_data_preservation": "approved",
                "licensing_and_academic_attribution": "approved",
            },
        }))
        fake.with_suffix(".json.sig").write_text("not a signature")
        self.assertIn("signature invalid",
                      self.gate("human-accept", "--phase", "00",
                                "--attestation", str(fake), ok=False))
        self.assertFalse((self.repo / ".ims-dek/authorizations/G00.json").exists())

    def test_trusted_human_signature_allows_progression(self):
        key = Path(self.tmp.name) / "owner_key"
        self.run_cmd("ssh-keygen", "-q", "-t", "ed25519", "-N", "",
                     "-f", str(key))
        trust = self.repo / "engineering/trust/allowed_signers"
        trust.write_text("owner " + key.with_suffix(".pub").read_text())
        self.commit()
        self.fixture(routine=False)
        self.gate("verify", "--phase", "00")
        pointer = json.loads((self.repo / ".ims-dek/latest/G00.json").read_text())
        report = self.repo / ".ims-dek" / pointer["path"]
        import hashlib
        decision = Path(self.tmp.name) / "decision.json"
        decision.write_text(json.dumps({
            "phase": "00",
            "commit": self.run_cmd("git", "rev-parse", "HEAD").strip(),
            "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
            "decision_scope_sha256": json.loads(report.read_text())["decision_scope_sha256"],
            "reviewer": "owner", "review_ref": "synthetic-test-only",
            "decisions": {
                "legacy_data_preservation": "approved",
                "licensing_and_academic_attribution": "approved",
            },
        }))
        self.run_cmd("ssh-keygen", "-Y", "sign", "-f", str(key),
                     "-n", "ims-dek-gate", str(decision))
        self.assertIn("HUMAN_ACCEPTED",
                      self.gate("human-accept", "--phase", "00",
                                "--attestation", str(decision)))
        self.assertIn("PREFLIGHT: PASS", self.gate("preflight", "--phase", "01"))

    def test_ci_cannot_authorize(self):
        self.fixture()
        self.assertIn("CI: PASS", self.gate("ci", "--phase", "00"))
        self.assertFalse((self.repo / ".ims-dek/authorizations/G00.json").exists())

    def test_unrelated_g03_policy_keeps_signed_g00_decision(self):
        self.owner_fixture()
        path = self.repo / "engineering/gates/G03.json"
        gate = json.loads(path.read_text())
        gate["notes"] += " Synthetic downstream clarification."
        path.write_text(json.dumps(gate))
        self.commit()
        self.assertIn("PREFLIGHT: PASS", self.gate("preflight", "--phase", "01"))
        self.assertIn("HUMAN_ACCEPTED", self.gate("status"))

    def test_material_g02_permission_change_blocks_reuse(self):
        key = self.owner_fixture()
        self.small_g01_g02(key)
        path = self.repo / "backend/db/runtime_permissions.sql"
        path.write_text(path.read_text() + "\nGRANT SELECT ON ims.stock_movements TO ims_runtime;\n")
        self.commit()
        self.assertIn("human decision scope changed",
                      self.gate("preflight", "--phase", "03", ok=False))

    def test_tampered_signed_attestation_is_rejected(self):
        self.owner_fixture()
        path = self.repo / ".ims-dek/attestations/G00/decision.json"
        path.write_text(path.read_text().replace('"approved"', '"rejected"', 1))
        self.assertIn("human attestation changed", self.gate("status"))

    def test_untrusted_signature_is_rejected(self):
        self.owner_fixture()
        other = Path(self.tmp.name) / "other_key"
        self.run_cmd("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(other))
        (self.repo / "engineering/trust/allowed_signers").write_text(
            "owner " + other.with_suffix(".pub").read_text()
        )
        self.commit()
        self.assertIn("signature invalid", self.gate("status"))

    def test_signed_decision_survives_routine_technical_reverification(self):
        self.owner_fixture()
        att = self.repo / ".ims-dek/attestations/G00/decision.json"
        original = att.read_bytes()
        readme = self.repo / "README.md"
        readme.write_text(readme.read_text() + "\nSynthetic routine edit.\n")
        self.commit()
        self.assertIn("PREFLIGHT: PASS", self.gate("preflight", "--phase", "01"))
        self.assertEqual(att.read_bytes(), original)
        self.assertIn("HUMAN_ACCEPTED", self.gate("status"))

    def test_relevant_g00_evidence_change_blocks_downstream(self):
        self.owner_fixture()
        path = self.repo / "engineering/evidence/phase-00/owner-decisions.md"
        path.write_text(path.read_text() + "\nSynthetic changed owner scope.\n")
        self.commit()
        self.assertIn("human decision scope changed",
                      self.gate("preflight", "--phase", "01", ok=False))


if __name__ == "__main__":
    unittest.main()
