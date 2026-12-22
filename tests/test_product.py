"""Exercise the same helper and Markdown as the installed skill, without a model."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from chat_fixture import env, initialize, scaffold

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/skills/product-interview/scripts/product.py"
EXAMPLE = (ROOT / "examples/wallet.fa.md").read_text(encoding="utf-8")


class ProductTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.config = self.root / "speckit-manager.json"
        self.config.write_text('{"product":{"path":"."},"projects":{}}')
        self.base = self.root / ".specify/assessments/wallet"
        self.base.mkdir(parents=True)
        for name in ("intake", "research", "problem", "concept"):
            (self.base / (name + ".md")).write_text("# Test fixture " + name)
        self.decision = self.base / "decision.md"
        self.decision.write_text("- **Verdict**: go\n")
        self.doc = self.base / "product-definition.md"
        self.doc.write_text(EXAMPLE, encoding="utf-8")
        scaffold(self.root, product=True)
        initialize(self.root, {})

    def invoke(self, action, *options, ok=True, slug="wallet"):
        p = subprocess.run([sys.executable, "-B", str(SCRIPT), action, slug, *options],
                           cwd=self.root, env=env(), capture_output=True, text=True)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(p.returncode == 0, ok, p.stderr or p.stdout)
        return p.stdout if ok else p.stderr

    def review(self):
        return self.invoke("check").splitlines()[0].split()[-1]

    def test_require_product_map_even_for_existing_docs(self):
        digest = self.review()
        self.config.unlink()
        self.invoke("approve", digest, ok=False)
        for invalid in ('{"projects":{}}', '{"product":{"path":"../api"},"projects":{}}',
                        '{"product":{"path":"."},"projects":{"api":{"path":"."}}}'):
            self.config.write_text(invalid)
            self.invoke("check", ok=False)
            self.invoke("approve", digest, ok=False)
            self.invoke("handoff", "F-002", ok=False)
        self.assertFalse((self.base / "product-approval.sha256").exists())

    def test_linked_map_is_not_a_product_binding(self):
        target = self.config.rename(self.root / "other.json")
        self.config.symlink_to(target)
        self.invoke("check", ok=False)

    def test_scoped_delivery(self):
        self.invoke("handoff", "F-001", ok=False)
        self.invoke("approve", self.review())
        packet = self.invoke("handoff", "F-002")
        self.assertIn("### F-002", packet)
        self.assertIn("### BR-002", packet)
        self.assertIn("### D-003", packet)
        self.assertIn("### Q-004", packet)
        self.assertNotIn("### F-001", packet)
        self.assertNotIn("### D-002", packet)
        self.assertNotIn("یه بار دیگه بفرستیم", packet)
        self.assertIn("### F-001", self.invoke("handoff", "F-001", "F-002"))
        for key in ["F-003", "F-004", "D-001", "F-999"]:
            self.invoke("handoff", key, ok=False)
        self.assertEqual(self.doc.read_text(), EXAMPLE)

    def test_revision_and_evidence_invalidate_approval(self):
        before = self.review()
        self.doc.write_text(EXAMPLE + "\nتغییر\n")
        self.invoke("approve", before, ok=False)
        self.invoke("approve", self.review())
        (self.base / "research.md").write_text("revised")
        self.invoke("handoff", "F-002", ok=False)

    def test_incomplete_or_rejected_assessment(self):
        for verdict in ("kill", "needs-clarification", "go | needs-clarification | kill", "go\n- **Verdict**: kill"):
            self.decision.write_text(f"- **Verdict**: {verdict}\n")
            self.invoke("check", ok=False)
        self.decision.write_text("- **Verdict**: go\n")
        (self.base / "research.md").unlink()
        self.invoke("check", ok=False)

    def test_blockers_and_invalid_records(self):
        for edit in [
            EXAMPLE.replace("[open]", "[blocking]"),
            EXAMPLE.replace("[now]", "[draft]"),
            EXAMPLE.replace("### BR-001", "### BR-902"),
            EXAMPLE + "\n### D-001 [accepted] duplicate\nText",
            EXAMPLE.replace("D-003 [accepted]", "D-003 [proposed]"),
            EXAMPLE + "\n{{unfinished}}",
        ]:
            with self.subTest(tail=edit[-30:]):
                self.doc.write_text(edit)
                self.invoke("check", ok=False)

    def test_quoted_references_are_data(self):
        self.doc.write_text(EXAMPLE + "\n> ### Q-990 [blocking] F-999 {{raw}}\n")
        self.review()

    def test_paths(self):
        self.invoke("check", ok=False, slug="../wallet")
        self.invoke("check", ok=False, slug="/tmp")
        output = self.root / "other"
        output.write_text("unchanged")
        (self.base / "product-approval.sha256").symlink_to(output)
        self.invoke("approve", "deadbeef", ok=False)
        self.assertEqual(output.read_text(), "unchanged")
        self.doc.unlink()
        self.doc.symlink_to(output)
        self.invoke("check", ok=False)
