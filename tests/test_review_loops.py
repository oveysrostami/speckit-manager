"""Verify explicit review gates over multiple separate manager turns."""
from test_dispatch import ASTRA, SOL, DispatchFixture


class ReviewLoops(DispatchFixture):
    def finish(self, step, **extra):
        msg = self.prepare(step)
        return self.invoke("record", "order", "frontend", data=self.reply(msg, **extra))

    def to_analysis(self, through="converge"):
        self.invoke("start", "order", data={**self.options, "through": through, "projects": ["frontend"]})
        for stage in ("specify", "clarify", "plan"):
            self.finish(stage)
        self.path = self.projects["frontend"] / "tasks.md"
        self.path.write_text("- [ ] T001 Build the view\n")
        self.finish("tasks", taskFile="tasks.md")

    def implement(self, key):
        call = self.prepare("implement")
        self.assertEqual(call["model"], SOL["model"])
        self.assertIn(key, call["prompt"])
        self.path.write_text(self.path.read_text().replace("[ ] " + key, "[X] " + key))
        result = self.invoke("record", "order", "frontend", data=self.reply(call))
        self.assertEqual(result["next"]["frontend"]["stage"], "converge")
        self.assertFalse(result["complete"])

    def test_two_repairs_then_two_convergence_batches_require_fresh_verdicts(self):
        self.to_analysis()
        for n in (1, 2):
            call = self.prepare("analyze")
            self.assertIn(f"Review round {n}", call["prompt"])
            reply = self.reply(call, outcome="findings", findingCount=1, repairStage="tasks")
            state = self.invoke("record", "order", "frontend", data=reply)
            self.assertIn("frontend:analyze", state["invalidated"])
            self.assertEqual(state["stage"], "tasks")
            self.assertFalse(state["complete"])
            self.prepare("implement", ok=False)
            self.prepare("analyze", ok=False)
            repair = self.prepare("tasks")
            self.assertIn("in place", repair["prompt"])
            fixed = self.reply(repair, taskFile="tasks.md")
            self.invoke("record", "order", "frontend", data=fixed, ok=False)
            self.path.write_text(f"- [ ] T001 Build the view with correction {n}\n")
            state = self.invoke("record", "order", "frontend", data=fixed)
            self.assertEqual(state["stage"], "analyze")
            self.prepare("implement", ok=False)
            self.invoke("record", "order", "frontend", data=reply, ok=False)
        state = self.finish("analyze", outcome="clean", findingCount=0)
        self.assertEqual(state["next"]["frontend"]["lastReviews"]["analyze"]["round"], 3)
        self.implement("T001")
        for n, key in enumerate(("T002", "T003"), 1):
            call = self.prepare("converge")
            self.assertEqual(call["model"], ASTRA["model"])
            self.assertIn(f"Review round {n}", call["prompt"])
            self.path.write_text(self.path.read_text() + f"\n## Phase {n}: Convergence\n- [ ] {key} Fix gap\n")
            for wrong in ({"outcome": "converged", "findingCount": 0},
                          {"outcome": "tasks_appended", "findingCount": 2}):
                self.invoke("record", "order", "frontend", data=self.reply(call, **wrong), ok=False)
            reply = self.reply(call, outcome="tasks_appended", findingCount=1)
            state = self.invoke("record", "order", "frontend", data=reply)
            self.assertEqual(state["next"]["frontend"]["readyTasks"], [key])
            self.assertFalse(state["scopeComplete"])
            self.prepare("converge", ok=False)
            self.implement(key)
            self.invoke("record", "order", "frontend", data=reply, ok=False)
        state = self.finish("converge", outcome="converged", findingCount=0)
        self.assertTrue(state["complete"] and state["converged"])
        self.assertEqual(state["next"]["frontend"]["lastReviews"]["converge"]["round"], 3)
        self.assertTrue(self.invoke("status", "order")["complete"])

    def test_rejects_missing_conflicting_and_unverified_verdicts(self):
        self.to_analysis()
        call = self.prepare("analyze")
        for bad in ({}, {"outcome": "clean"}, {"outcome": "clean", "findingCount": 1},
                    {"outcome": "clean", "findingCount": False}, {"outcome": "findings", "findingCount": 0},
                    {"outcome": "findings", "findingCount": 1, "repairStage": "implement"}):
            self.invoke("record", "order", "frontend", data=self.reply(call, **bad), ok=False)
        original = self.path.read_bytes()
        self.path.write_text("- [X] T001 Build the view\n")
        clean = self.reply(call, outcome="clean", findingCount=0)
        self.invoke("record", "order", "frontend", data=clean, ok=False)
        self.path.write_bytes(original)
        self.invoke("record", "order", "frontend", data=clean)
        self.implement("T001")
        msg = self.prepare("converge")
        for bad in ({}, {"outcome": "converged", "findingCount": 1},
                    {"outcome": "tasks_appended", "findingCount": 1}, {"outcome": "clean", "findingCount": 0}):
            self.invoke("record", "order", "frontend", data=self.reply(msg, **bad), ok=False)
        self.path.write_bytes(self.path.read_bytes() + b"\n")
        self.invoke("record", "order", "frontend",
                    data=self.reply(msg, outcome="converged", findingCount=0), ok=False)
        self.assertFalse(self.invoke("status", "order")["complete"])

    def test_plan_correction_then_fresh_tasks_and_analyze_with_scope_limit(self):
        self.to_analysis(through="analyze")
        result = self.finish("analyze", outcome="findings", findingCount=3, repairStage="plan")
        self.assertEqual(result["stage"], "plan")
        self.finish("plan")
        self.finish("tasks", taskFile="tasks.md")
        result = self.finish("analyze", outcome="clean", findingCount=0)
        self.assertTrue(result["scopeComplete"])
        self.assertFalse(result["complete"] or result["converged"])
        self.prepare("implement", ok=False)

    def test_contract_repair_reopens_dependent_plan_and_releases_only_after_review(self):
        edge = {"producer": "backend", "stage": "plan", "artifact": "api",
                "consumer": "frontend", "required_before": "plan"}
        self.invoke("start", "order", data={**self.options, "dependencies": [edge]})
        root = self.projects["backend"]
        (root / "api.yaml").write_text("version: 1")
        for stage in ("specify", "clarify", "plan", "tasks"):
            packet = self.prepare(stage, "backend")
            reply = self.reply(packet)
            if stage == "plan":
                reply["artifacts"] = {"api": "api.yaml"}
            if stage == "tasks":
                (root / "tasks.md").write_text("- [ ] T001 Document the endpoint\n")
                reply["taskFile"] = "tasks.md"
            self.invoke("record", "order", "backend", data=reply)
        for stage in ("specify", "clarify", "plan"):
            self.finish(stage)
        report = self.reply(self.prepare("analyze", "backend"),
                            outcome="findings", findingCount=1, repairStage="plan")
        state = self.invoke("record", "order", "backend", data=report)
        self.assertIn("frontend:plan", state["invalidated"])
        self.assertNotIn("frontend:clarify", state["invalidated"])
        self.prepare("plan", ok=False)
        packet = self.prepare("plan", "backend")
        (root / "api.yaml").write_text("version: 2")
        self.invoke("record", "order", "backend", data=self.reply(packet, artifacts={"api": "api.yaml"}))
        self.assertIn(str(root / "api.yaml"), self.prepare("plan")["prompt"])
        self.prepare("implement", "backend", ok=False)
