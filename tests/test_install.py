import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from chat_fixture import env, initialize

ROOT = Path(__file__).resolve().parents[1]
SKILLS = Path(".agents/skills")


def snapshot(root):
    return {f.relative_to(root): f.read_bytes() for f in root.rglob("*") if f.is_file()}


needs_specify = unittest.skipUnless(shutil.which("specify"), "Specify CLI required for integration tests")


class InstallerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.product = self.root / "product docs"
        subprocess.run(["git", "init", "-q", self.product], check=True)
        self.config = self.product / "speckit-manager.json"
        self.api = self.root / "api"
        self.web = self.root / "web app"
        self.api.mkdir()
        self.web.mkdir()

    def cli(self, *args, ok=True):
        p = subprocess.run([sys.executable, ROOT / "install.py", *args], cwd=self.root,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stderr or p.stdout)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout if ok else p.stderr

    def install(self, *args, ok=True):
        return self.cli("--product", self.product, *args, ok=ok)

    def test_explicit_separate_product_required(self):
        linked = self.root / "linked"
        linked.symlink_to(self.product, target_is_directory=True)
        nested = self.product / "nested"
        nested.mkdir()
        original = snapshot(self.root)
        for args in [(), (self.api, self.web), ("--product", self.api), ("--product", ""),
                     ("--product", self.product, "--product", self.product),
                     ("--product", nested), ("--product", self.product, self.product),
                     ("--product", self.product, linked), ("--product", self.product, nested),
                     ("--product", self.product, self.root)]:
            with self.subTest(args=args):
                self.cli(*args, "--apply", ok=False)
                self.assertEqual(snapshot(self.root), original)

    def test_worktree_is_not_a_separate_repository(self):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                        "commit", "-qm", "test", "--allow-empty", "--no-gpg-sign"],
                       check=True, cwd=self.product)
        checkout = self.root / "other"
        subprocess.run(["git", "worktree", "add", "-q", "--detach", checkout],
                       check=True, cwd=self.product)
        self.assertIn("different Git repositories", self.install(checkout, "--apply", ok=False))
        self.assertFalse(self.config.exists())

    @needs_specify
    def test_product_first_then_add_projects(self):
        self.install("--apply")
        self.assertEqual(json.loads(self.config.read_text()), {"product": {"path": "."}, "projects": {}})
        self.assertFalse((self.root / ".specify").exists())
        self.install(self.web, "--apply")
        config = json.loads(self.config.read_text())
        config["projects"][self.web.name]["role"] = "Client engineer"
        self.config.write_text(json.dumps(config))
        self.install(self.api, "--apply")
        projects = json.loads(self.config.read_text())["projects"]
        self.assertEqual(set(projects), {self.api.name, self.web.name})
        self.assertEqual(projects[self.web.name]["role"], "Client engineer")

    def test_legacy_map_is_never_repurposed(self):
        for path in (self.config, self.api / self.config.name):
            path.write_text('{"projects": {"api": {"path": "."}}}')
            before = snapshot(self.root)
            self.install(self.api, "--apply", ok=False)
            self.assertEqual(snapshot(self.root), before)
            path.unlink()

    @needs_specify
    def test_multi_install_and_repeat(self):
        (self.web / "README.md").write_text("keep this")
        original = snapshot(self.root)
        self.install(self.web, self.api)
        self.assertEqual(snapshot(self.root), original)
        self.install(self.web, self.api, "--apply")
        mapping = json.loads(self.config.read_text())
        self.assertEqual(mapping["product"], {"path": "."})
        self.assertEqual(set(mapping["projects"]), {self.api.name, self.web.name})
        self.assertEqual((self.product / mapping["projects"]["api"]["path"]).resolve(), self.api)
        self.assertEqual((self.web / "README.md").read_text(), "keep this")
        for name in ("product-interview", "coordinator", "speckit-assess-decide"):
            self.assertTrue((self.product / SKILLS / name / "SKILL.md").is_file())
        init = self.product / SKILLS / "coordinator/scripts/constitution.py"
        setup = init.with_name("chat_setup.py")
        dispatch = init.with_name("dispatch.py")
        self.assertTrue(dispatch.is_file())
        for skill in ("coordinator-constitution", "cordinator-constituation"):
            self.assertTrue((self.product / SKILLS / skill / "SKILL.md").is_file())
        blocked = subprocess.run([sys.executable, "-B", init, "inspect"], cwd=self.product,
                                 env=env(), capture_output=True, text=True)
        self.assertIn("$coordinator init", blocked.stderr)
        initialize(self.product, {p.name: p for p in (self.api, self.web)}, script=setup)
        stage = subprocess.run([sys.executable, "-B", dispatch, "start", "example"], cwd=self.product,
                               env=env(), text=True, capture_output=True, check=True,
                               input=json.dumps({"projects": [self.api.name, self.web.name],
                                                 "through": "specify", "dependencies": [], "models": {"default": {
                                                     "model": "example", "thinking": "high"}}}))
        self.assertEqual(json.loads(stage.stdout)["stage"], "specify")
        report = subprocess.run([sys.executable, "-B", init, "inspect"], cwd=self.product,
                                env=env(), text=True, capture_output=True, check=True)
        statuses = json.loads(report.stdout)
        self.assertEqual(set(statuses), {self.api.name, self.web.name})
        for info in statuses.values():
            self.assertTrue(info["skill_available"])
            self.assertEqual(info["constitution"], "scaffold")
        self.assertFalse((self.product / SKILLS / "speckit-bug-test").exists())
        helper = self.product / SKILLS / "product-interview/scripts/product.py"
        subprocess.run([sys.executable, "-B", helper, "workspace"], cwd=self.product,
                       env=env(), check=True, capture_output=True)
        for p in (self.api, self.web):
            self.assertFalse((p / self.config.name).exists())
            for name in ("product-interview", "coordinator", "speckit-assess-decide"):
                self.assertFalse((p / SKILLS / name).exists())
            for name in ("speckit-specify", "speckit-bug-test", "speckit-converge"):
                self.assertTrue((p / SKILLS / name / "SKILL.md").is_file())
            self.assertTrue((p / ".specify/scripts/bash/check-prerequisites.sh").stat().st_mode & 0o111)
            result = subprocess.run([sys.executable, "-B", helper, "workspace"],
                                    cwd=p, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
        state = snapshot(self.root)
        self.install(self.api, self.web, "--apply")
        self.assertEqual(snapshot(self.root), state)
        skill = self.product / SKILLS / "coordinator/SKILL.md"
        skill.write_text("Custom local coordinator")
        self.install(self.api, self.web, "--apply", ok=False)
        self.assertEqual(skill.read_text(), "Custom local coordinator")

    @needs_specify
    def test_adopt_custom_spec_kit(self):
        subprocess.run(["specify", "init", "--here", "--integration", "codex", "--non-interactive"],
                       cwd=self.api, check=True, stdout=subprocess.DEVNULL)
        for path in [".specify/memory/constitution.md", ".specify/feature.json",
                     "specs/006-ample/spec.md", ".agents/skills/speckit-clarify/SKILL.md",
                     ".specify/presets/my-team/readme.md", "AGENTS.md"]:
            f = self.api / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("original " + path)
        existing = snapshot(self.api)
        self.install(self.api, "--apply")
        for name, old in existing.items():
            self.assertEqual((self.api / name).read_bytes(), old)
        self.assertTrue((self.api / SKILLS / "speckit-bug-assess/SKILL.md").is_file())
        self.assertTrue((self.product / SKILLS / "speckit-assess-shape/SKILL.md").is_file())

    def test_conflict_preflights_every_project(self):
        custom = self.web / SKILLS / "coordinator/SKILL.md"
        custom.parent.mkdir(parents=True)
        custom.write_text("other skill")
        before = snapshot(self.root)
        self.install(self.api, self.web, "--apply", ok=False)
        self.assertEqual(snapshot(self.root), before)

    def test_linked_path_rejected(self):
        (self.api / ".agents").symlink_to(self.web, target_is_directory=True)
        self.install(self.api, "--apply", ok=False)
        self.assertFalse(snapshot(self.web))

    def test_assessments_cannot_point_to_code(self):
        (self.product / ".specify").mkdir()
        (self.product / ".specify/assessments").symlink_to(self.web, target_is_directory=True)
        self.assertIn("linked product path", self.install(self.web, "--apply", ok=False))
        self.assertFalse(snapshot(self.web))
        self.assertFalse(self.config.exists())
