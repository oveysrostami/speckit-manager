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
        self.path = self.docs("frontend") / "tasks.md"
        self.path.write_text("- [ ] T001 Build the view\n")
        self.finish("tasks", taskFile=self.feature("frontend") + "/tasks.md")

    def implement(self, key):
        call = self.prepare("implement")
        self.assertEqual(call["model"], SOL["model"])
        self.assertEqual(self.active()["scope"]["tasks"], [key])
        self.path.write_text(self.path.read_text().replace("[ ] " + key, "[X] " + key))
        result = self.invoke("record", "order", "frontend", data=self.reply(call))
        self.assertEqual(result["next"]["frontend"]["stage"], "converge")
        self.assertFalse(result["complete"])

    def test_two_repairs_then_two_convergence_batches_require_fresh_verdicts(self):
        self.to_analysis()
        for n in (1, 2):
            call = self.prepare("analyze")
            self.assertEqual(call["prompt"], "$speckit-analyze")
            reply = self.reply(call, outcome="findings", findingCount=5, evidence=f"Five findings, round {n}")
            state = self.invoke("record", "order", "frontend", data=reply)
            self.assertFalse(state["invalidated"])
            self.assertEqual(state["stage"], "analyze")
            self.assertFalse(state["complete"])
            self.prepare("implement", ok=False)
            self.prepare("analyze", ok=False)
            text = "مشکلاتی که در تحلیل قبلی پیدا کردی رو برطرف کن."
            repair = self.prepare("analyze", text=text, files=[self.feature("frontend") + "/tasks.md"])
            self.assertEqual(repair["prompt"], text)
            self.assertEqual(repair["model"], ASTRA["model"])
            fixed = self.reply(repair, taskFile=self.feature("frontend") + "/tasks.md")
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
            self.assertEqual(call["prompt"], "$speckit-converge")
            self.path.write_text(self.path.read_text() + f"\n## Phase {n}: Convergence\n- [ ] {key} Fix gap\n")
            for wrong in ({"outcome": "converged", "findingCount": 0},
                          {"outcome": "tasks_appended", "findingCount": 2}):
                self.invoke("record", "order", "frontend", data=self.reply(call, **wrong), ok=False)
            reply = self.reply(call, outcome="tasks_appended", findingCount=1, evidence=f"Missing {key}")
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

    def test_plan_correction_in_place_with_model_override_and_scope_limit(self):
        self.to_analysis(through="analyze")
        result = self.finish("analyze", outcome="findings", findingCount=3, repairStage="plan")
        self.assertEqual(result["stage"], "analyze")
        self.invoke("update", "order", data={"models": {"default": ASTRA, "correction": SOL}})
        plan = self.feature("frontend") + "/plan.md"
        fix = self.prepare("analyze", text="Fix the findings.", files=[plan])
        self.assertEqual(fix["model"], SOL["model"])
        (self.projects["frontend"] / plan).write_text("Updated affected sections")
        self.invoke("record", "order", "frontend", data=self.reply(fix))
        result = self.finish("analyze", outcome="clean", findingCount=0)
        self.assertTrue(result["scopeComplete"])
        self.assertFalse(result["complete"] or result["converged"])
        self.prepare("implement", ok=False)

    def test_contract_repair_needs_explicit_impact_review(self):
        edge = {"producer": "backend", "stage": "plan", "artifact": "api",
                "consumer": "frontend", "required_before": "plan"}
        self.invoke("start", "order", data={**self.options, "dependencies": [edge]})
        root = self.projects["backend"]
        root = self.docs("backend")
        api = self.feature("backend") + "/api.yaml"
        for stage in ("specify", "clarify", "plan", "tasks"):
            packet = self.prepare(stage, "backend")
            reply = self.reply(packet)
            if stage == "plan":
                (root / "api.yaml").write_text("version: 1")
                reply["artifacts"] = {"api": api}
            if stage == "tasks":
                (root / "tasks.md").write_text("- [ ] T001 Document the endpoint\n")
                reply["taskFile"] = self.feature("backend") + "/tasks.md"
            self.invoke("record", "order", "backend", data=reply)
        for stage in ("specify", "clarify", "plan"):
            self.finish(stage)
        report = self.reply(self.prepare("analyze", "backend"),
                            outcome="findings", findingCount=1, repairStage="plan")
        state = self.invoke("record", "order", "backend", data=report)
        self.assertFalse(state["invalidated"])
        packet = self.prepare("analyze", "backend", text="Fix the issues.", files=[api])
        (root / "api.yaml").write_text("version: 2")
        state = self.invoke("record", "order", "backend", data=self.reply(packet))
        self.assertFalse(state["next"]["frontend"]["ready"])
        state = self.invoke("impact", "order", "backend", data={
            "kind": "contract", "stage": "plan", "artifact": "api",
            "sha256": state["changed"][0]["sha256"], "evidence": "Client must review new version",
            "affected": [{"project": "frontend", "step": "plan"}]})
        self.assertEqual(state["invalidated"], ["frontend:plan"])
        self.assertEqual(self.prepare("plan")["prompt"], "$speckit-plan")
        self.prepare("implement", "backend", ok=False)
