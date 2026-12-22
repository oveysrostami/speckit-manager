"""Exercise the chat protocol without creating real Codex chats or worktrees."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from chat_fixture import ROOT, SETUP, call, env, initialize, scaffold

PRODUCT = ROOT / ".agents/skills/product-interview/scripts/product.py"
CONSTITUTION = SETUP.with_name("constitution.py")


def git(path, *args):
    return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                    "-c", "commit.gpgsign=false", *args], cwd=path, text=True).strip()


class ChatSetupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.product = self.home / "product"
        self.api = self.home / "api"
        for root in (self.product, self.api):
            root.mkdir()
            git(root, "init", "-q", "-b", "main")
            (root / "README.md").write_text(root.name)
            git(root, "add", "README.md")
            git(root, "commit", "-qm", "Initial")
            scaffold(root, root == self.product)
        self.config = self.product / "speckit-manager.json"
        self.config.write_text(json.dumps({"product": {"path": "."},
                                           "projects": {"api": {"path": "../api"}}}))

    def command(self, *args, ok=True, thread="fixture-controller"):
        p = subprocess.run([sys.executable, "-B", *args], env=env(thread), cwd=self.product,
                           capture_output=True, text=True, input="")
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(p.returncode == 0, ok, p.stderr or p.stdout)
        return p.stdout if ok else p.stderr

    def begin(self):
        call(self.product, "begin", "--language", "فارسی")

    def plan(self, api):
        call(self.product, "select", "@product", "--current")
        plan = call(self.product, "plan", reply={"@product": {"existing": "@self"}, "api": api})
        call(self.product, "bind", "@product", "--thread", "@self")
        return plan["targets"]["api"]

    def test_gate_is_per_chat_and_per_map(self):
        for args in ((PRODUCT, "workspace"), (PRODUCT, "check", "wallet"),
                     (PRODUCT, "approve", "wallet", "digest"), (PRODUCT, "handoff", "wallet", "F-001"),
                     (CONSTITUTION, "inspect"), (CONSTITUTION, "preview", "api"),
                     (CONSTITUTION, "apply", "api", "--approved", "bad")):
            self.assertIn("$coordinator init", self.command(*args, ok=False))
        call(self.product, "begin", "--language", "", ok=False)
        call(self.product, "begin", "--language", "en", thread="", ok=False)
        original = self.config.read_bytes()
        files = git(self.product, "status", "--porcelain")
        result = initialize(self.product, {"api": self.api})
        self.assertTrue(result["ready"])
        self.assertEqual(result["language"], "فارسی")
        self.assertEqual(self.config.read_bytes(), original)
        self.assertEqual(git(self.product, "status", "--porcelain"), files)
        self.command(PRODUCT, "workspace", thread="different", ok=False)
        self.command(PRODUCT, "workspace", thread="", ok=False)
        call(self.product, "check", thread="manager-api", ok=False)
        self.assertIn(str(self.api), self.command(PRODUCT, "workspace"))
        self.config.write_text(json.dumps({"product": {"path": "."}, "projects": {}}))
        call(self.product, "check", ok=False)

    def test_pending_blocks_everything_until_all_chats_reply(self):
        self.begin()
        call(self.product, "select", "api", "--current")
        choice = self.plan({"existing": "api-chat", "cwd": str(self.api)})
        call(self.product, "finish", ok=False)
        call(self.product, "check", ok=False)
        self.command(ROOT / "install.py", "--product", self.product, "--setup-session", "--apply", ok=False)
        bind = ("bind", "api", "--thread", "api-chat")
        for path, challenge, thread in [(self.api, "stale", "api-chat"),
                                        (self.product, choice["challenge"], "api-chat"),
                                        (self.api, choice["challenge"], "wrong-chat")]:
            reply = call(path, "probe", challenge, thread=thread)
            call(self.product, *bind, reply=reply, ok=False)
            call(self.product, "finish", ok=False)
        reply = call(self.api, "probe", choice["challenge"], thread="api-chat")
        call(self.product, *bind, reply=reply)
        ready = call(self.product, "finish")
        worker = ("worker", self.product, ready["controller"], choice["challenge"])
        self.assertEqual(call(self.api, *worker, thread="api-chat")["name"], "api")
        call(self.product, *worker, thread="api-chat", ok=False)
        call(self.api, *worker, thread="other", ok=False)
        self.begin()
        call(self.product, "check", ok=False)
        call(self.api, *worker, thread="api-chat", ok=False)

    def test_duplicate_manager_and_unavailable_repo(self):
        self.begin()
        for key in ("@product", "api"):
            call(self.product, "select", key, "--current")
        choices = {k: {"existing": "one-chat", "cwd": str(p)}
                   for k, p in (("@product", self.product), ("api", self.api))}
        call(self.product, "plan", reply=choices, ok=False)
        targets = call(self.product, "plan", reply={k: {"create": k} for k in choices})["targets"]
        for name, choice in targets.items():
            path = self.api if name == "api" else self.product
            reply = call(path, "probe", choice["challenge"], thread="one-chat")
            call(self.product, "bind", name, "--thread", "one-chat", reply=reply)
        call(self.product, "finish", ok=False)
        initialize(self.product, {"api": self.api})
        self.api.rename(self.home / "moved")
        call(self.product, "check", ok=False)
        self.begin()
        call(self.product, "finish", ok=False)

    def test_live_remote_and_local_refs_include_full_branch_names(self):
        self.begin()
        git(self.api, "branch", "feature/wallet")
        git(self.api, "remote", "add", "upstream", str(self.product))
        git(self.product, "branch", "release/app")
        refs = call(self.product, "branches", "api")
        self.assertIn("refs/heads/feature/wallet", refs["branches"])
        base = "refs/remotes/upstream/release/app"
        self.assertEqual(refs["branches"][base], git(self.product, "rev-parse", "HEAD"))
        self.assertEqual(refs["unavailable_remotes"], [])
        git(self.product, "branch", "-D", "release/app")
        call(self.product, "select", "api", "--branch", base, "--commit", refs["branches"][base], ok=False)
        git(self.api, "remote", "add", "missing", str(self.home / "nowhere"))
        self.assertEqual(call(self.product, "branches", "api")["unavailable_remotes"], ["missing"])

    def test_no_chat_plan_until_all_checkout_and_manager_choices_are_explicit(self):
        start = call(self.product, "begin", "--language", "فارسی")
        self.assertEqual(start["repositories"]["api"]["branch"], "main")
        self.assertEqual(start["next"], "select")
        choices = {"@product": {"create": "product-id"}, "api": {"create": "api-id"}}
        selected = call(self.product, "select", "@product", "--current")
        self.assertNotIn("challenge", selected)
        call(self.product, "plan", reply=choices, ok=False)
        call(self.product, "bind", "@product", "--thread", "@self", ok=False)
        call(self.product, "select", "api", "--current")
        self.assertEqual(call(self.product, "pending")["next"], "plan")
        call(self.product, "plan", reply={"api": {"create": "api-id"}}, ok=False)
        wrong = {"existing": "api-chat", "cwd": str(self.product)}
        call(self.product, "plan", reply={**choices, "api": wrong}, ok=False)
        self.assertEqual(call(self.product, "pending")["next"], "plan")
        targets = call(self.product, "plan", reply=choices)["targets"]
        for name, entry in targets.items():
            self.assertEqual(entry["action"], "create_thread")
            self.assertEqual(entry["target"]["projectId"], choices[name]["create"])
            self.assertEqual(entry["target"]["environment"], {"type": "local"})
        call(self.product, "plan", reply=choices, ok=False)
        self.assertEqual(call(self.product, "pending")["next"], "bind")
        call(self.product, "bind", "@product", "--thread", "@self", ok=False)

    def test_empty_product_requires_an_explicit_choice(self):
        git(self.product, "switch", "--orphan", "empty")
        start = call(self.product, "begin", "--language", "fa")
        info = start["repositories"]["@product"]
        self.assertEqual(info["branch"], "empty")
        self.assertIsNone(info["head"])
        call(self.product, "select", "api", "--current")
        call(self.product, "select", "@product", "--branch", "refs/heads/empty",
             "--commit", "missing", ok=False)
        self.assertEqual(call(self.product, "pending")["next"], "select")
        self.assertEqual(self.plan({"create": "api-id"})["action"], "create_thread")

    def test_create_on_an_unfetched_remote_base_uses_the_exact_revision(self):
        self.begin()
        git(self.api, "remote", "add", "upstream", str(self.product))
        git(self.product, "branch", "feature/release")
        base = git(self.product, "rev-parse", "HEAD")
        refs = git(self.api, "show-ref")
        call(self.product, "select", "api", "--branch", "refs/remotes/upstream/feature/release",
             "--commit", base)
        entry = self.plan({"create": "api-id"})
        state = entry["target"]["environment"]["startingState"]
        self.assertEqual(state, {"type": "branch", "branchName": base, "onMissing": "error"})
        self.assertEqual(git(self.api, "rev-parse", "--verify", base + "^{commit}"), base)
        self.assertEqual(git(self.api, "show-ref"), refs)

    def test_fork_from_another_checkout_requires_the_same_project(self):
        self.begin()
        base = git(self.api, "rev-parse", "HEAD")
        parent = self.home / "existing"
        git(self.api, "worktree", "add", "-q", "--detach", str(parent), base)
        git(parent, "commit", "-qm", "parent", "--allow-empty")
        call(self.product, "select", "api", "--branch", "refs/heads/main", "--commit", base)
        call(self.product, "select", "@product", "--current")
        call(self.product, "plan", reply={"@product": {"existing": "@self"},
             "api": {"existing": "parent", "cwd": str(self.product)}}, ok=False)
        entry = self.plan({"existing": "parent", "cwd": str(parent)})
        self.assertEqual(entry["source_head"], git(parent, "rev-parse", "HEAD"))
        call(self.product, "prepare-fork", "api", "--thread", "child", "--cwd", parent, ok=False)
        self.assertEqual(git(parent, "rev-parse", "HEAD"), entry["source_head"])

    def test_current_checkout_does_not_switch_or_accept_substitute_thread(self):
        self.begin()
        call(self.product, "select", "api", "--current")
        entry = self.plan({"existing": "chosen", "cwd": str(self.api)})
        self.assertEqual(entry["action"], "reuse")
        reply = call(self.api, "probe", entry["challenge"], thread="different")
        call(self.product, "bind", "api", "--thread", "different", reply=reply, ok=False)
        git(self.api, "switch", "-qc", "changed")
        reply = call(self.api, "probe", entry["challenge"], thread="chosen")
        call(self.product, "bind", "api", "--thread", "chosen", reply=reply, ok=False)
        self.assertEqual(git(self.api, "branch", "--show-current"), "changed")

    def fork_fixture(self, remote=False):
        self.begin()
        if remote:
            git(self.api, "remote", "add", "origin", str(self.product))
            branch = "refs/remotes/origin/main"
            base = git(self.product, "rev-parse", "HEAD")
        else:
            branch = "refs/heads/release"
            base = git(self.api, "rev-parse", "HEAD")
            git(self.api, "branch", "release")
            git(self.api, "commit", "-qm", "new source", "--allow-empty")
        call(self.product, "select", "api", "--branch", branch, "--commit", base)
        plan = self.plan({"existing": "parent", "cwd": str(self.api)})
        self.assertEqual(plan["action"], "fork_thread")
        self.assertEqual(plan["source"], "parent")
        self.assertNotIn("target", plan)
        child = self.home / "native-fork"
        git(self.api, "worktree", "add", "-q", "--detach", str(child), "HEAD")
        return plan, child, base

    def test_fork_uses_only_child_and_selected_base(self):
        plan, child, base = self.fork_fixture()
        parent_head = git(self.api, "rev-parse", "HEAD")
        args = ("prepare-fork", "api")
        call(self.product, *args, "--thread", "parent", "--cwd", child, ok=False)
        call(self.product, *args, "--thread", "child", "--cwd", self.api, ok=False)
        reply = call(child, "probe", plan["challenge"], thread="child")
        call(self.product, "bind", "api", "--thread", "child", reply=reply, ok=False)
        call(self.product, *args, "--thread", "child", "--cwd", child)
        self.assertEqual(git(child, "rev-parse", "HEAD"), base)
        self.assertEqual(git(self.api, "rev-parse", "HEAD"), parent_head)
        self.assertEqual(git(self.api, "branch", "--show-current"), "main")
        reply = call(child, "probe", plan["challenge"], thread="child")
        call(self.product, "bind", "api", "--thread", "parent", reply=reply, ok=False)
        call(self.product, "bind", "api", "--thread", "child", reply=reply)
        scaffold(child)
        ready = call(self.product, "finish")
        self.assertEqual(ready["targets"]["api"]["thread"], "child")
        self.assertEqual(ready["targets"]["api"]["path"], str(child))

    def test_fork_never_overwrites_changes(self):
        _, child, _ = self.fork_fixture()
        (child / "README.md").write_text("keep me")
        head = git(child, "rev-parse", "HEAD")
        call(self.product, "prepare-fork", "api", "--thread", "child", "--cwd", child, ok=False)
        self.assertEqual(git(child, "rev-parse", "HEAD"), head)
        self.assertEqual((child / "README.md").read_text(), "keep me")

    def test_fork_remote_base_can_be_fetched_without_moving_local_refs(self):
        _, child, base = self.fork_fixture(remote=True)
        refs = git(self.api, "show-ref")
        call(self.product, "prepare-fork", "api", "--thread", "child", "--cwd", child)
        self.assertEqual(git(child, "rev-parse", "HEAD"), base)
        self.assertEqual(git(self.api, "show-ref"), refs)

    def test_wrong_worktree_and_wrong_commit(self):
        self.begin()
        oid = git(self.api, "rev-parse", "HEAD")
        call(self.product, "select", "api", "--branch", "refs/heads/main", "--commit", oid)
        choice = self.plan({"create": "api-project"})
        other = self.home / "wrong-base"
        # Test fixture only. In production the skill requests a native Codex worktree.
        git(self.api, "worktree", "add", "-q", "--detach", str(other), oid)
        git(other, "commit", "-qm", "unexpected", "--allow-empty")
        for path in (self.product, self.api, other):
            reply = call(path, "probe", choice["challenge"], thread="api-chat")
            call(self.product, "bind", "api", "--thread", "api-chat", reply=reply, ok=False)

    @unittest.skipUnless(shutil.which("specify"), "Specify CLI required for integration tests")
    def test_native_result_fixtures_route_both_product_and_code(self):
        self.begin()
        config = self.config.read_bytes()
        for name, source in (("@product", self.product), ("api", self.api)):
            git(source, "remote", "add", "origin", str(source))
            git(source, "fetch", "-q", "origin")
            branch = "refs/remotes/origin/main" if name == "api" else "refs/heads/main"
            base = call(self.product, "branches", name)["branches"][branch]
            call(self.product, "select", name, "--branch", branch, "--commit", base)
        targets = call(self.product, "plan", reply={
            "@product": {"create": "product-project"}, "api": {"create": "api-project"}})["targets"]
        for name, source in (("@product", self.product), ("api", self.api)):
            choice = targets[name]
            self.assertEqual(choice["action"], "create_thread")
            self.assertEqual(choice["target"]["environment"], {
                "type": "worktree", "startingState": {"type": "branch", "onMissing": "error",
                "branchName": "origin/main" if name == "api" else "main"}})
            # Simulate the paths returned by Codex. The manager never creates them.
            selected = self.home / ("active-" + source.name)
            git(source, "worktree", "add", "-q", "--detach", str(selected), choice["commit"])
            reply = call(selected, "probe", choice["challenge"], thread=name + "-owner")
            call(self.product, "bind", name, "--thread", name + "-owner", reply=reply)
        call(self.product, "finish", ok=False)
        setup = (ROOT / "install.py", "--product", self.product, "--setup-session")
        self.command(*setup)
        active = self.home / "active-product"
        self.assertFalse((active / ".specify").exists())
        self.command(*setup, "--apply")
        call(self.product, "finish")
        self.assertEqual(self.config.read_bytes(), config)
        self.assertFalse((active / "speckit-manager.json").exists())
        self.assertIn(str(active), self.command(PRODUCT, "workspace"))
        self.assertEqual(json.loads(self.command(CONSTITUTION, "inspect"))["api"]["root"],
                         str(self.home / "active-api"))
        base = active / ".specify/assessments/wallet"
        base.mkdir(parents=True)
        for name in ("intake", "research", "problem", "concept"):
            (base / (name + ".md")).write_text(name)
        (base / "decision.md").write_text("- **Verdict**: go\n")
        shutil.copyfile(ROOT / "examples/wallet.fa.md", base / "product-definition.md")
        fingerprint = self.command(PRODUCT, "check", "wallet").splitlines()[0].split()[-1]
        self.command(PRODUCT, "approve", "wallet", fingerprint)
        self.assertTrue((base / "product-approval.sha256").is_file())
        self.assertFalse((self.product / ".specify/assessments").exists())
        self.command(*setup, "--apply", ok=False)
        git(active, "commit", "-qm", "later changes", "--allow-empty")
        call(self.product, "check")
        (active / ".specify").rename(active / "gone")
        call(self.product, "check", ok=False)
