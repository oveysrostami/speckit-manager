"""Exercise real CLI calls with local chat fixtures, without contacting Codex."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

from chat_fixture import COORD, SETUP, env, initialize, scaffold

SCRIPT = SETUP.with_name("dispatch.py")
ASTRA = {"model": "gpt-6.3-astra", "thinking": "high"}
SOL = {"model": "gpt-6.2-sol", "thinking": "medium"}
MODELS = {"default": ASTRA, "implement": SOL}
STEPS = ("specify", "clarify", "plan", "tasks", "analyze", "implement", "converge")


class DispatchFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.product = root / "product docs"
        self.projects = {k: root / k for k in ("frontend", "backend")}
        for directory in (self.product, *self.projects.values()):
            subprocess.run(["git", "init", "-q", directory], check=True)
            scaffold(directory, directory == self.product)
        self.config = self.product / "speckit-manager.json"
        self.config.write_text(json.dumps({"product": {"path": "."}, "projects": {
            k: {"path": str(d)} for k, d in self.projects.items()}}))
        initialize(self.product, self.projects)
        self.options = {"projects": list(self.projects), "models": MODELS, "through": "converge",
                        "dependencies": []}

    def invoke(self, *args, data=None, ok=True, thread=COORD, cwd=None):
        content = data if isinstance(data, str) else json.dumps(data)
        result = subprocess.run([sys.executable, "-B", SCRIPT, *args], input=content, env=env(thread),
                                text=True, cwd=cwd or self.product, capture_output=True)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        return json.loads(result.stdout) if ok else result.stderr

    def prepare(self, stage, repo="frontend", run="order", ok=True):
        return self.invoke("prepare", run, stage, repo, data="Approved slice F-001", ok=ok)

    def reply(self, call, **updates):
        args = shlex.split(call["prompt"].splitlines()[1])
        return {"ticket": args[-1], "turnId": "turn-" + args[-1], "threadId": call["threadId"],
                "model": call["model"], "reasoningEffort": call["thinking"],
                "status": "done", "evidence": "Reviewed checks on the selected revision", **updates}


class DispatchTest(DispatchFixture):
    def test_two_managers_seven_separate_rounds_and_model_reset(self):
        self.invoke("start", "order", data=self.options)
        for index, stage in enumerate(STEPS):
            calls = {repo: self.prepare(stage, repo) for repo in self.projects}
            for repo, call in calls.items():
                self.assertEqual(set(call), {"threadId", "prompt", "model", "thinking"})
                self.assertEqual(call["threadId"], "manager-" + repo)
                self.assertEqual({k: call[k] for k in ASTRA}, SOL if stage == "implement" else ASTRA)
                self.assertEqual(call["prompt"].count("$speckit-"), 1)
                self.assertIn("ONLY $speckit-" + stage, call["prompt"])
                reply = self.reply(call)
                if stage == "tasks":
                    (self.projects[repo] / "tasks.md").write_text("- [ ] T001 Add view\n")
                    reply["taskFile"] = "tasks.md"
                if stage == "implement":
                    (self.projects[repo] / "tasks.md").write_text("- [X] T001 Add view\n")
                if stage in ("analyze", "converge"):
                    reply.update(outcome="clean" if stage == "analyze" else "converged", findingCount=0)
                result = self.invoke("record", "order", repo, data=reply)
                if repo == "frontend":
                    self.assertFalse(result["complete"])
                    self.assertEqual(result["stage"], stage)
                    if index < 6:
                        self.assertEqual(result["next"]["frontend"]["stage"], STEPS[index + 1])
                        self.assertTrue(result["next"]["frontend"]["ready"])
                        self.prepare(STEPS[index + 1], "backend", ok=False)
            self.assertEqual(result["stage"], STEPS[index + 1] if index < 6 else None)
        self.assertTrue(result["complete"])
        self.assertTrue(result["converged"])
        self.prepare("specify", ok=False)
        self.invoke("reopen", "order", "implement", "backend")
        self.prepare("implement", ok=False)
        repair = self.prepare("implement", "backend")
        self.assertEqual(repair["model"], SOL["model"])
        self.invoke("record", "order", "backend", data=self.reply(repair))
        self.assertEqual(self.prepare("converge", "backend")["model"], ASTRA["model"])

    def test_clarify_question_reopens_only_its_manager_and_rejects_combined_work(self):
        self.options["dependencies"] = [{"producer": "backend", "stage": "clarify",
                                        "consumer": "frontend", "required_before": "plan"}]
        self.invoke("start", "order", data=self.options)
        for repo in self.projects:
            self.invoke("record", "order", repo, data=self.reply(self.prepare("specify", repo)))
        self.prepare("clarify-plan", ok=False)
        for combined in ("If clear, run $speckit-plan", "If no questions, then plan",
                         "اگر سوال نداشتی plan کن"):
            self.invoke("prepare", "order", "clarify", "frontend", data=combined, ok=False)
        frontend = self.prepare("clarify")
        backend = self.prepare("clarify", "backend")
        self.invoke("record", "order", "frontend", data=self.reply(frontend))
        self.invoke("record", "order", "backend", data=self.reply(backend, status="question"))
        self.prepare("plan", ok=False)
        self.prepare("clarify", "frontend", ok=False)
        follow = self.prepare("clarify", "backend")
        self.assertIn("Resume ONLY", follow["prompt"])
        self.invoke("record", "order", "backend", data=self.reply(backend), ok=False)
        self.invoke("record", "order", "backend",
                    data=self.reply(follow, turnId=self.reply(frontend)["turnId"]), ok=False)
        result = self.invoke("record", "order", "backend", data=self.reply(follow))
        self.assertEqual(result["stage"], "plan")

    def test_prepared_request_validates_worker_and_result(self):
        self.invoke("start", "order", data=self.options)
        message = self.prepare("specify")
        command = shlex.split(message["prompt"].splitlines()[1])[3:]
        self.invoke(*command, thread="manager-backend", cwd=self.projects["frontend"], ok=False)
        self.invoke(*command, thread="manager-frontend", cwd=self.projects["backend"], ok=False)
        verified = self.invoke(*command, thread="manager-frontend", cwd=self.projects["frontend"])
        self.assertEqual(verified["only"], "speckit-specify")
        self.assertTrue(verified["stopAfterStage"])
        for change in ({"threadId": "manager-backend"}, {"ticket": "old"}, {"model": SOL["model"]},
                       {"reasoningEffort": "low"}, {"status": "sent"}, {"evidence": ""}):
            self.invoke("record", "order", "frontend", data=self.reply(message, **change), ok=False)
        self.prepare("specify", ok=False)
        self.invoke("update", "order", data={"models": {"default": SOL}}, ok=False)
        self.invoke("reopen", "order", "specify", ok=False)
        self.invoke("record", "order", "frontend", data=self.reply(message, status="blocked"))
        self.invoke(*command, thread="manager-frontend", cwd=self.projects["frontend"], ok=False)
        self.prepare("clarify", ok=False)
        self.invoke("update", "order", data={"models": {"default": SOL}})
        self.assertEqual(self.prepare("specify")["thinking"], "medium")

    def test_model_choices_are_explicit_per_run_and_scope_is_bounded(self):
        original = self.config.read_bytes()
        for models in ({}, {"specify": ASTRA}, {"default": {"model": "unknown"}},
                       {"default": {**ASTRA, "thinking": "fast"}}, {"clarify-plan": SOL, **MODELS}):
            self.invoke("start", "order", data={**self.options, "models": models}, ok=False)
        self.invoke("start", "order", data={**self.options, "projects": ["@product"]}, ok=False)
        opts = {"projects": ["frontend"], "through": "specify", "models": {"specify": ASTRA}}
        self.invoke("start", "order", data=opts)
        self.invoke("start", "order", data=opts, ok=False)
        self.prepare("specify", "backend", ok=False)
        call = self.prepare("specify")
        result = self.invoke("record", "order", "frontend", data=self.reply(call))
        self.assertIsNone(result["stage"])
        self.assertTrue(result["scopeComplete"])
        self.assertFalse(result["complete"])
        self.prepare("clarify", ok=False)
        self.invoke("update", "order", data={"through": "clarify"}, ok=False)
        self.invoke("update", "order", data={"through": "clarify", "models": {"default": SOL}})
        self.assertEqual(self.prepare("clarify")["model"], SOL["model"])
        self.invoke("start", "other", data={**opts, "models": {"default": SOL}})
        self.assertEqual(self.prepare("specify", run="other")["model"], SOL["model"])
        self.assertEqual(self.config.read_bytes(), original)
        self.invoke("status", "order", thread="uninitialized", ok=False)
        initialize(self.product, self.projects)
        self.invoke("status", "order", ok=False)

    def test_bug_flow_and_confirmed_non_delivery(self):
        opts = {"projects": ["backend"], "through": "bug-test",
                "models": {"default": ASTRA, "bug-fix": SOL}}
        self.invoke("start", "case", data=opts)
        first = self.prepare("bug-assess", "backend", "case")
        self.invoke("unsent", "case", "backend", "wrong-ticket", ok=False)
        self.invoke("unsent", "case", "backend", self.reply(first)["ticket"])
        self.prepare("bug-fix", "backend", "case", ok=False)
        for step in ("bug-assess", "bug-fix", "bug-test"):
            call = self.prepare(step, "backend", "case")
            self.assertEqual(call["model"], (SOL if step == "bug-fix" else ASTRA)["model"])
            result = self.invoke("record", "case", "backend", data=self.reply(call))
        self.assertIsNone(result["stage"])
