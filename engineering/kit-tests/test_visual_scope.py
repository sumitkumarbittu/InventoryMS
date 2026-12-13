"""Visual decisions remain scoped while cryptographic and technical gates stay strict."""

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[2] / "scripts/validation/gate.py"
SPEC = importlib.util.spec_from_file_location("gate_visual", SOURCE)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


class VisualScope(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.patch = patch.object(gate, "ROOT", self.repo)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic test")
        self.git("config", "user.email", "synthetic@example.invalid")
        files = {
            "engineering/trust/allowed_signers": "owner synthetic-key\n",
            "engineering/gates/G04.json": "visual gate four\n",
            "engineering/gates/G05.json": "visual gate five\n",
            "engineering/phases/phase-04/SPEC.md": "foundation\n",
            "engineering/phases/phase-05/SPEC.md": "operations\n",
            "engineering/policies/frontend.md": "accessible visual policy\n",
            "engineering/evidence/phase-04/design-system.md": "approved shell\n",
            "engineering/evidence/phase-05/browser-review.md": "approved operations\n",
            "frontend/src/App.tsx": (
                "import { Dashboard } from './pages/Dashboard'\n"
                "<Route path=\"/dashboard\" element={<Dashboard />} />\n"),
            "frontend/src/Shell.tsx": (
                "const links = [\n"
                "  ['/dashboard', 'Overview', 'overview'],\n"
                "] as const\n"
                "function Shell() { return 'accessible navigation'; }\n"),
            "frontend/src/icons.tsx": (
                "type IconName = 'overview' | 'menu'\n"
                "const paths = {\n"
                "  overview: <path d=\"M1 1\" />,\n"
                "  menu: <path d=\"M2 2\" />,\n"
                "}\n"),
            "frontend/src/App.css": ".shell { color: var(--ink); }\n",
            "frontend/src/pages/ResourcePage.tsx": "approved product workflow\n",
        }
        for name, content in files.items():
            self.write(name, content)
        self.commit()
        self.approved = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "synthetic visual revision")

    def decision(self, phase, commit):
        return gate.scope_digest(phase, commit, ["frontend_visual_acceptance"])

    def add_feature(self):
        app = self.repo / "frontend/src/App.tsx"
        app.write_text(app.read_text() +
                       "import { Datasets } from './pages/Datasets'\n"
                       "<Route path=\"/datasets\" element={<Datasets />} />\n")
        shell = self.repo / "frontend/src/Shell.tsx"
        shell.write_text(shell.read_text().replace("] as const",
                    "  ['/datasets', 'Datasets', 'datasets'],\n] as const"))
        icons = self.repo / "frontend/src/icons.tsx"
        icons.write_text(icons.read_text().replace("'overview' | 'menu'",
                    "'overview' | 'menu' | 'datasets'").replace("  menu:",
                    "  datasets: <path d=\"M3 3\" />,\n  menu:"))
        self.write("frontend/src/pages/Datasets.tsx", "feature-specific dataset page\n")
        self.write("frontend/src/pages/Datasets.css", ".dataset { color: var(--ink); }\n")
        self.commit()
        return self.git("rev-parse", "HEAD")

    def test_additive_feature_keeps_visual_decisions(self):
        before = {i: self.decision(i, self.approved) for i in (4, 5)}
        after = self.add_feature()
        for i in (4, 5):
            self.assertEqual(before[i], self.decision(i, after))
            self.assertNotEqual(
                gate.scope_digest(i, self.approved, ["frontend_visual_acceptance"], True),
                gate.scope_digest(i, after, ["frontend_visual_acceptance"], True),
            )
        self.assertIn("frontend/src/", gate.scope_paths(12, ["frontend_visual_acceptance"]))

    def test_shared_shell_or_trust_change_invalidates_g04(self):
        original = self.decision(4, self.approved)
        self.add_feature()
        shell = self.repo / "frontend/src/Shell.tsx"
        shell.write_text(shell.read_text().replace("accessible navigation", "broken navigation"))
        self.commit()
        self.assertNotEqual(original, self.decision(4, self.git("rev-parse", "HEAD")))
        trust = self.repo / "engineering/trust/allowed_signers"
        trust.write_text("different signer\n")
        self.commit()
        self.assertNotEqual(original, self.decision(4, self.git("rev-parse", "HEAD")))

    def test_operational_workflow_change_invalidates_g05(self):
        original = self.decision(5, self.approved)
        self.add_feature()
        page = self.repo / "frontend/src/pages/ResourcePage.tsx"
        page.write_text("changed product workflow\n")
        self.commit()
        self.assertNotEqual(original, self.decision(5, self.git("rev-parse", "HEAD")))

    def test_legacy_signature_covers_every_relevant_original_byte(self):
        decisions = ["frontend_visual_acceptance"]
        full = gate.scope_snapshot(4, self.approved, decisions, True)
        relevant = gate.scope_snapshot(4, self.approved, decisions)
        self.assertTrue(set(relevant).issubset(full))
        self.assertTrue(all(relevant[path] == full[path] for path in relevant))
        extended = self.add_feature()
        full_extended = gate.scope_snapshot(4, extended, decisions, True)
        relevant_extended = gate.scope_snapshot(4, extended, decisions)
        self.assertTrue(any(relevant_extended[path] != full_extended[path]
                            for path in relevant_extended))


if __name__ == "__main__":
    unittest.main()
