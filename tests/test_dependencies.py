"""End-to-end coordinator commands with independent local repositories and simulated Codex turns."""
import hashlib
import shlex

from test_dispatch import DispatchFixture, STEPS, SOL

API = {"producer": "backend", "stage": "plan", "artifact": "wallet",
       "consumer": "frontend", "required_before": "plan"}
INTEGRATION = {"producer": "backend", "task": "T002",
               "consumer": "frontend", "required_before_task": "T006"}
CONTRACT = "specs/001/contracts/wallet.yaml"


class DependencyTest(DispatchFixture):
    def start(self, *dependencies):
        return self.invoke("start", "order", data={**self.options, "dependencies": list(dependencies)})

    def finish(self, repo, stage, **extra):
        return self.invoke("record", "order", repo, data=self.reply(self.prepare(stage, repo), **extra))

    def task_path(self, repo):
        return self.projects[repo] / "tasks.md"

    def to_implementation(self):
        self.start()
        for repo in self.projects:
            for stage in STEPS[:3]:
                self.finish(repo, stage)
            text = ("- [ ] T003 [P] Render using mock\n- [ ] T006 Live test\n" if repo == "frontend"
                    else "- [ ] T002 Expose API\n- [ ] T008 Update docs\n")
            self.task_path(repo).write_text(text)
            self.finish(repo, "tasks", taskFile="tasks.md")
            self.finish(repo, "analyze", outcome="clean", findingCount=0)
        return self.invoke("update", "order", data={"dependencies": [INTEGRATION]})

    def check(self, repo, task):
        path = self.task_path(repo)
        path.write_text(path.read_text().replace("[ ] " + task, "[X] " + task))

    def test_contract_handoff_changes_and_transitive_reopen(self):
        review = {"producer": "frontend", "stage": "plan", "consumer": "backend", "required_before": "tasks"}
        self.start(API, review)
        for repo in self.projects:
            self.finish(repo, "specify")
            state = self.finish(repo, "clarify")
        self.assertEqual(state["next"]["frontend"]["waiting"], ["backend:plan"])
        self.prepare("plan", ok=False)
        packet = self.prepare("plan", "backend")
        reply = self.reply(packet, artifacts={"wallet": CONTRACT})
        record = ("record", "order", "backend")
        self.invoke(*record, data=self.reply(packet), ok=False)
        self.invoke(*record, data=reply, ok=False)
        path = self.projects["backend"] / CONTRACT
        path.parent.mkdir(parents=True)
        path.write_text("openapi: 3.1.0")
        for bad in ("../backend/" + CONTRACT, str(path), "link.yaml"):
            if bad == "link.yaml":
                (self.projects["backend"] / bad).symlink_to(path)
            self.invoke(*record, data=self.reply(packet, artifacts={"wallet": bad}), ok=False)
        state = self.invoke(*record, data=reply)
        self.assertTrue(state["next"]["frontend"]["ready"])
        self.prepare("tasks", "backend", ok=False)
        front = self.prepare("plan")
        self.assertIn(str(path), front["prompt"])
        self.assertIn(hashlib.sha256(path.read_bytes()).hexdigest(), front["prompt"])
        command = shlex.split(front["prompt"].splitlines()[1])[3:]
        path.write_text("openapi: 3.1.1")
        self.invoke(*command, thread="manager-frontend", cwd=self.projects["frontend"], ok=False)
        self.invoke("record", "order", "frontend", data=self.reply(front), ok=False)
        self.invoke("reopen", "order", "plan", "backend", ok=False)
        self.invoke("record", "order", "frontend", data=self.reply(front, status="blocked"))
        self.invoke("reopen", "order", "plan", "backend")
        self.finish("backend", "plan", artifacts={"wallet": CONTRACT})
        self.finish("frontend", "plan")
        path.write_text("openapi: 3.2.0")
        state = self.invoke("status", "order")
        self.assertIn("frontend:plan", state["stale"])
        self.assertIn("backend:plan", state["stale"])
        self.prepare("tasks", ok=False)
        state = self.invoke("reopen", "order", "plan", "backend")
        self.assertIn("frontend:plan", state["invalidated"])
        self.assertNotIn("frontend:clarify", state["invalidated"])
        self.assertTrue(state["next"]["backend"]["ready"])
        self.assertFalse(state["next"]["frontend"]["ready"])

    def test_partial_implementation_task_barrier_and_convergence(self):
        state = self.to_implementation()
        frontend, backend = "frontend", "backend"
        self.assertEqual(state["next"][frontend]["readyTasks"], ["T003"])
        self.assertEqual(state["next"][frontend]["blockedTasks"], {"T006": ["backend:T002"]})
        self.invoke("prepare", "order", "implement", frontend, "--tasks", "T006", data="test", ok=False)
        call = self.prepare("implement")
        self.assertIn("T003", call["prompt"])
        self.assertNotIn("T006", call["prompt"])
        self.assertEqual(call["model"], SOL["model"])
        self.invoke("record", "order", frontend, data=self.reply(call), ok=False)
        self.check(frontend, "T003")
        self.check(frontend, "T006")
        self.invoke("record", "order", frontend, data=self.reply(call), ok=False)
        path = self.task_path(frontend)
        path.write_text(path.read_text().replace("[X] T006", "[ ] T006"))
        self.invoke("record", "order", frontend, data=self.reply(call))
        self.prepare("implement", ok=False)
        self.prepare("converge", ok=False)
        api = self.invoke("prepare", "order", "implement", backend, "--tasks", "T002", data="API")
        self.check(backend, "T002")
        self.prepare("implement", ok=False)  # A checkbox alone is insufficient.
        state = self.invoke("record", "order", backend, data=self.reply(api))
        self.assertEqual(state["next"][frontend]["readyTasks"], ["T006"])
        self.assertEqual(state["next"][backend]["readyTasks"], ["T008"])
        test = self.prepare("implement")
        self.assertNotIn("T003", test["prompt"])
        self.check(frontend, "T006")
        self.invoke("record", "order", frontend, data=self.reply(test))
        convergence = self.prepare("converge")
        path.write_text(path.read_text() + "\n## Phase 2: Convergence\n- [ ] T007 Missing error case\n")
        state = self.invoke("record", "order", frontend,
                            data=self.reply(convergence, outcome="tasks_appended", findingCount=1))
        self.assertEqual(state["next"][frontend]["readyTasks"], ["T007"])
        follow = self.prepare("implement")
        self.check(frontend, "T007")
        self.invoke("record", "order", frontend, data=self.reply(follow))
        self.finish(frontend, "converge", outcome="converged", findingCount=0)
        state = self.invoke("reopen", "order", "T002", backend)
        self.assertIn("frontend:T006", state["invalidated"])
        self.assertNotIn("frontend:T003", state["invalidated"])
        self.assertIn("frontend:converge", state["invalidated"])
        self.assertFalse(state["next"][frontend]["ready"])

    def test_malformed_or_cyclic_edges_and_task_file_drift(self):
        reverse = {"producer": "frontend", "task": "T006", "consumer": "backend", "required_before_task": "T002"}
        loop = {"producer": "frontend", "stage": "implement", "consumer": "backend", "required_before": "plan"}
        for deps in ([API, loop], [INTEGRATION, reverse], [{**API, "producer": "@product"}],
                     [{**API, "required_before": "later"}], [{**API, "task": "T001"}],
                     [{**INTEGRATION, "task": "not-a-task"}]):
            self.invoke("start", "order", data={**self.options, "dependencies": deps}, ok=False)
        self.to_implementation()
        self.invoke("update", "order", data={"dependencies": [{**INTEGRATION, "task": "T999"}]}, ok=False)
        self.invoke("update", "order", data={"dependencies": [API]}, ok=False)
        path = self.task_path("backend")
        path.write_text(path.read_text().replace("Expose API", "Change schema"))
        self.prepare("implement", "backend", ok=False)
        state = self.invoke("status", "order")
        self.assertIn("backend:tasks", state["stale"])
        self.assertEqual(state["next"]["frontend"]["readyTasks"], ["T003"])
        self.assertFalse(state["complete"])

    def test_stage_and_task_edges_in_both_directions(self):
        self.to_implementation()
        deps = [{"producer": "backend", "task": "T002", "consumer": "frontend",
                 "required_before": "implement"},
                {"producer": "frontend", "stage": "implement", "consumer": "backend",
                 "required_before_task": "T008"}]
        state = self.invoke("update", "order", data={"dependencies": deps})
        self.assertFalse(state["next"]["frontend"]["ready"])
        self.assertEqual(state["next"]["backend"]["readyTasks"], ["T002"])
        self.prepare("implement", ok=False)
        packet = self.prepare("implement", "backend")
        self.check("backend", "T002")
        state = self.invoke("record", "order", "backend", data=self.reply(packet))
        self.assertTrue(state["next"]["frontend"]["ready"])
        self.assertFalse(state["next"]["backend"]["ready"])
        call = self.prepare("implement")
        for key in ("T003", "T006"):
            self.check("frontend", key)
        state = self.invoke("record", "order", "frontend", data=self.reply(call))
        self.assertEqual(state["next"]["backend"]["readyTasks"], ["T008"])
        self.assertEqual(state["next"]["backend"]["completedTasks"], ["T002"])
