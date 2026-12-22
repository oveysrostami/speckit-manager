"""Exercise review and write boundaries without sending messages or invoking a model."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from chat_fixture import env, initialize, scaffold

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / ".agents/skills/coordinator/scripts/constitution.py"
DOC = Path(".specify/memory/constitution.md")
SKILL = Path(".agents/skills/speckit-constitution/SKILL.md")
DRAFT = """# Service Constitution

## Core Principles

All public responses MUST have contract tests.

## Governance

Review amendments with maintainers.

**Version**: 1.1.0 | **Ratified**: 2026-01-01 | **Last Amended**: 2026-01-14
"""


class ConstitutionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.product = self.home / "product"
        subprocess.run(["git", "init", "-q", self.product], check=True)
        self.api = self.home / "api"
        self.web = self.home / "web app"
        self.config = self.product / "speckit-manager.json"
        self.config.write_text(json.dumps({
            "product": {"path": "."},
            "projects": {name: {"path": "../" + name} for name in ("api", "web app")}
        }))
        for root in (self.product, self.api, self.web):
            (root / SKILL).parent.mkdir(parents=True)
            (root / SKILL).write_text("Local skill")
            (root / DOC).parent.mkdir(parents=True)
            (root / "README.md").write_text("Test public responses")
            scaffold(root, product=root == self.product)
        (self.api / DOC).write_text("# Service Constitution\n\nVersion 1.0.0\n")
        template = b"# [PROJECT_NAME] Constitution\n"
        (self.web / DOC).write_bytes(template)
        (self.web / DOC).with_name(".constitution-template.json").write_text(
            json.dumps({"sha256": hashlib.sha256(template).hexdigest()}))
        initialize(self.product, {"api": self.api, "web app": self.web})

    def run_helper(self, *args, draft=DRAFT, ok=True):
        result = subprocess.run([sys.executable, "-B", HELPER, *args], input=draft,
                                env=env(), text=True, capture_output=True, cwd=self.product)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        return result.stdout if ok else result.stderr

    def snapshot(self):
        return {p: p.read_bytes() for p in self.home.rglob("*") if p.is_file()}

    def preview(self, name="api"):
        message = self.run_helper("preview", name, "--evidence", "README.md")
        self.assertIn("+All public responses", message)
        return message.splitlines()[0].split()[-1]

    def apply(self, token, name="api", **kwargs):
        return self.run_helper("apply", name, "--evidence", "README.md",
                               "--approved", token, **kwargs)

    def test_inspect_and_preview_are_read_only(self):
        before = self.snapshot()
        data = json.loads(self.run_helper("inspect"))
        self.assertEqual(set(data), {"api", "web app"})
        self.assertEqual(data["api"]["constitution"], "existing")
        self.assertEqual(data["web app"]["constitution"], "scaffold")
        self.assertIn("README.md", data["api"]["evidence_hints"])
        self.preview()
        self.preview("web app")
        self.run_helper("apply", "api", ok=False)
        self.assertEqual(before, self.snapshot())

    def test_partial_approval_and_repeat(self):
        token = self.preview()
        self.preview("web app")
        before = self.snapshot()
        self.apply(token, "web app", ok=False)
        self.apply(token)
        before[self.api / DOC] = DRAFT.encode()
        self.assertEqual(self.snapshot(), before)
        changed = (self.api / DOC).stat().st_mtime_ns
        self.assertIn("Unchanged", self.run_helper("preview", "api"))
        self.assertIn("Unchanged", self.apply(token))
        self.assertEqual((self.api / DOC).stat().st_mtime_ns, changed)

    def test_stale_review_and_changed_evidence(self):
        token = self.preview()
        self.apply(token, draft=DRAFT + "Another rule.", ok=False)
        self.run_helper("apply", "api", "--approved", token, ok=False)
        for path in (DOC, SKILL, Path("README.md"), Path(".specify/extensions.yml"),
                     Path(".specify/templates/constitution-template.md")):
            with self.subTest(path=path):
                token = self.preview()
                target = self.api / path
                target.parent.mkdir(exist_ok=True)
                target.write_text("# Changed after preview")
                before = self.snapshot()
                self.apply(token, ok=False)
                self.assertEqual(before, self.snapshot())

    def test_missing_document_created_only_after_review(self):
        (self.api / DOC).unlink()
        (self.api / DOC).parent.rmdir()
        self.assertEqual(json.loads(self.run_helper("inspect"))["api"]["constitution"], "missing")
        token = self.preview()
        self.apply("wrong", ok=False)
        self.assertFalse((self.api / DOC).parent.exists())
        self.apply(token)
        self.assertEqual((self.api / DOC).read_text(), DRAFT)

    def test_unknown_repo_template_and_symlinks(self):
        self.run_helper("preview", "product", ok=False)
        self.run_helper("preview", "api", draft="# [PROJECT_NAME] Constitution", ok=False)
        self.run_helper("preview", "api", "--evidence", "../product/README.md", ok=False)
        token = self.preview()
        (self.api / DOC).unlink()
        (self.api / DOC).symlink_to(self.web / DOC)
        before = self.snapshot()
        self.apply(token, ok=False)
        self.assertEqual(self.snapshot(), before)
        self.assertTrue((self.api / DOC).is_symlink())

    def test_remapped_project_invalidates_review(self):
        token = self.preview()
        self.api.rename(self.home / "moved")
        self.config.write_text(self.config.read_text().replace("../api", "../moved"))
        self.apply(token, ok=False)
        self.assertIn("1.0.0", (self.home / "moved" / DOC).read_text())
