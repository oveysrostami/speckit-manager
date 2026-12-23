"""Exercise real CLI calls with local chat fixtures, without contacting Codex."""
import json
from pathlib import Path
import uuid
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
        self.bindings = initialize(self.product, self.projects)
        self.sent = {}
        self.last = {}
        self.calls = []
        self.options = {"projects": list(self.projects), "models": MODELS, "through": "converge",
                        "dependencies": []}

    def invoke(self, *args, data=None, ok=True, thread=COORD, cwd=None):
        if args[0] == "reopen":
            args += ("--reason", "Reviewed change")
        content = data if isinstance(data, str) else json.dumps(data)
        result = subprocess.run([sys.executable, "-B", SCRIPT, *args], input=content, env=env(thread),
                                text=True, cwd=cwd or self.product, capture_output=True)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        return json.loads(result.stdout) if ok else result.stderr

    def feature(self, repo):
        return "specs/017-shop" if repo == "frontend" else "specs/021-api"

    def docs(self, repo):
        return self.projects[repo] / self.feature(repo)

    def thread(self, repo):
        return {"id": "manager-" + repo, "cwd": str(self.projects[repo]), "hostId": "local",
                "status": {"type": "idle"}}

    def active(self, repo="frontend"):
        return json.loads((self.projects[repo] / ".git/speckit-manager/active.json").read_text())

    def prepare(self, stage, repo="frontend", run="order", ok=True, *, text=None, tasks=(), files=None, send=True):
        thread = self.thread(repo)
        if text is None:
            text = "Approved slice F-001" if stage == "specify" or stage.startswith("bug-") else ""
        data = {"thread": thread, "lastTurnId": self.last.get(repo), "text": text}
        if files:
            data["files"] = files
        args = ("--tasks", *tasks) if tasks else ()
        call = self.invoke("prepare", run, stage, repo, *args, data=data, ok=ok)
        if not ok or not send:
            return call
        turn = str(uuid.uuid4())
        self.invoke("sent", run, repo, data={"thread": thread, "turnId": turn, "stage": stage,
                    "previousTurnId": self.last.get(repo), "prompt": call["prompt"]})
        self.last[repo] = turn
        self.sent[id(call)] = {"thread": thread, "turnId": turn, "stage": stage, "turnStatus": "completed"}
        self.calls.append(call)
        if stage == "specify":
            self.docs(repo).mkdir(parents=True, exist_ok=True)
            (self.docs(repo) / "spec.md").write_text("# Shop")
            (self.projects[repo] / ".specify/feature.json").write_text(json.dumps(
                {"feature_directory": self.feature(repo)}))
        if stage == "plan":
            (self.docs(repo) / "plan.md").write_text("Plan for approved slice")
        return call

    def reply(self, call, **updates):
        repo = call["threadId"].removeprefix("manager-")
        return {**self.sent[id(call)], "feature": self.feature(repo), "model": call["model"],
                "reasoningEffort": call["thinking"], "status": "done",
                "evidence": "Reviewed checks on the selected revision", **updates}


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
                expected = "$speckit-" + stage + ("\n\nApproved slice F-001" if index == 0 else "")
                self.assertEqual(call["prompt"], expected)
                reply = self.reply(call)
                if stage == "tasks":
                    (self.docs(repo) / "tasks.md").write_text("- [ ] T001 Add view\n")
                    reply["taskFile"] = self.feature(repo) + "/tasks.md"
                if stage == "implement":
                    (self.docs(repo) / "tasks.md").write_text("- [X] T001 Add view\n")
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
        self.assertEqual(result["stats"]["messages"], 14)
        self.assertEqual(len(self.calls), 14)
        from chat_fixture import call as setup
        checked = setup(self.product, "check")
        for repo in self.projects:
            self.assertEqual(checked["targets"][repo]["thread"], self.bindings["targets"][repo]["thread"])
        self.assertNotIn("challenge", json.dumps(checked))
        for key in ("ticket", "controller", "challenge", "turnId", "assignment", "threadId"):
            self.assertNotIn(key, json.dumps(result))
        self.prepare("specify", ok=False)
        self.invoke("reopen", "order", "implement", "backend", ok=False)
        self.invoke("reopen", "order", "T001", "backend")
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
            self.invoke("prepare", "order", "clarify", "frontend", data={"text": combined, "thread": self.thread("frontend"), "lastTurnId": self.last["frontend"]}, ok=False)
        frontend = self.prepare("clarify")
        backend = self.prepare("clarify", "backend")
        self.invoke("record", "order", "frontend", data=self.reply(frontend))
        self.invoke("record", "order", "backend", data=self.reply(backend, status="question"))
        self.prepare("plan", ok=False)
        self.prepare("clarify", "frontend", ok=False)
        for answer in ("One currency", "Two decimal places"):
            follow = self.prepare("clarify", "backend", text=answer)
            self.assertEqual(follow["prompt"], answer)
            self.assertEqual(follow["model"], ASTRA["model"])
            self.invoke("record", "order", "backend", data=self.reply(follow, status="question"))
            self.prepare("plan", ok=False)
        follow = self.prepare("clarify", "backend", text="No expiry")
        self.assertEqual(follow["prompt"], "No expiry")
        self.assertEqual(sum(c["prompt"] == "$speckit-clarify" for c in self.calls), 2)
        self.invoke("record", "order", "backend", data=self.reply(backend), ok=False)
        self.invoke("record", "order", "backend",
                    data=self.reply(follow, turnId=self.reply(frontend)["turnId"]), ok=False)
        result = self.invoke("record", "order", "backend", data=self.reply(follow))
        self.assertEqual(result["stage"], "plan")

    def test_actual_turn_metadata_without_ticket_and_binding_repair(self):
        from chat_fixture import call as setup
        self.invoke("start", "order", data=self.options)
        thread = self.thread("frontend")
        for wrong in ({"archived": True}, {"deleted": True}, {"id": "another"}, {"hostId": "remote"},
                      {"cwd": str(self.projects["backend"])}):
            self.invoke("prepare", "order", "specify", "frontend", data={
                "thread": {**thread, **wrong}, "lastTurnId": None, "text": "Feature"}, ok=False)
        message = self.prepare("specify")
        for change in ({"thread": self.thread("backend")}, {"turnId": "old"}, {"model": SOL["model"]},
                       {"reasoningEffort": "low"}, {"status": "sent"}, {"evidence": ""},
                       {"stage": "plan"}, {"turnStatus": "inProgress"}):
            self.invoke("record", "order", "frontend", data=self.reply(message, **change), ok=False)
        self.prepare("specify", ok=False)
        self.invoke("reopen", "order", "specify", "frontend", ok=False)
        self.invoke("record", "order", "frontend", data=self.reply(message))
        self.invoke("record", "order", "frontend", data=self.reply(message), ok=False)
        self.assertEqual(len(self.calls), 1)
        setup(self.product, "repair", "frontend")
        root = self.projects["frontend"]
        plan = setup(self.product, "plan", reply={"frontend": {"existing": "new", "cwd": str(root)}})
        probe = setup(root, "probe", plan["targets"]["frontend"]["challenge"], thread="new")
        setup(self.product, "bind", "frontend", "--thread", "new", reply=probe)
        repaired = setup(self.product, "finish")
        self.assertEqual(repaired["targets"]["backend"], self.bindings["targets"]["backend"])
        self.assertEqual(self.invoke("status", "order")["next"]["frontend"]["stage"], "clarify")
        self.prepare("clarify", ok=False)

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
        self.invoke("record", "order", "frontend", data=self.reply(self.calls[-1]))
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
        self.prepare("bug-assess", "backend", "case", send=False)
        data = {"thread": self.thread("backend"), "lastTurnId": None, "evidence": "Host rejected before send"}
        self.invoke("unsent", "case", "backend", data={**data, "lastTurnId": "stale"}, ok=False)
        self.invoke("unsent", "case", "backend", data=data)
        self.prepare("bug-fix", "backend", "case", ok=False)
        for step in ("bug-assess", "bug-fix", "bug-test"):
            call = self.prepare(step, "backend", "case")
            self.assertEqual(call["model"], (SOL if step == "bug-fix" else ASTRA)["model"])
            result = self.invoke("record", "case", "backend", data=self.reply(call))
        self.assertIsNone(result["stage"])
