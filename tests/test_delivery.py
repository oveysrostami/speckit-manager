"""Acceptance runs with actual temporary Spec Kit artifacts and a simulated Codex host."""
import json
from test_dependencies import API, CONTRACT, INTEGRATION
from test_dispatch import ASTRA, MODELS, SOL, STEPS, DispatchFixture

FRONT, BACK = "frontend", "backend"
TEXT = ("نمایش موجودی کیف پول طبق docs/wallet.md و تصمیم D1. فقط خواندن موجودی از قرارداد "
        "wallet.yaml و نمایش مبلغ و واحد پول. شارژ خارج از محدوده است. برای موجودی صفر عدد ۰ نمایش بده.")
FIX = "مشکلاتی که در تحلیل قبلی پیدا کردی رو برطرف کن."


class Delivery(DispatchFixture):
    def start(self, both=False):
        self.invoke("start", "order", data={**self.options,
                    "projects": [FRONT, BACK] if both else [FRONT],
                    "dependencies": [API, INTEGRATION] if both else []})

    def finish(self, repo, message, **extra):
        return self.invoke("record", "order", repo, data=self.reply(message, **extra))

    def tasks(self, repo):
        return self.docs(repo) / "tasks.md"

    def to_analysis(self, repo=FRONT):
        call = self.prepare("specify", repo, text=TEXT)
        self.assertEqual(call["prompt"], "$speckit-specify\n\n" + TEXT)
        self.finish(repo, call)
        self.finish(repo, self.prepare("clarify", repo))
        plan = self.prepare("plan", repo)
        if repo == BACK:
            path = self.projects[BACK] / CONTRACT
            path.parent.mkdir(parents=True)
            path.write_text("required: [amount]\n")
            self.finish(repo, plan, artifacts={"wallet": CONTRACT})
        else:
            self.finish(repo, plan)
        packet = self.prepare("tasks", repo)
        self.tasks(repo).write_text("- [ ] T001 Mock\n- [ ] T002 API\n- [ ] T006 Live\n")
        self.finish(repo, packet, taskFile=self.feature(repo) + "/tasks.md")

    def clean(self, repo=FRONT):
        self.finish(repo, self.prepare("analyze", repo), outcome="clean", findingCount=0)

    def check(self, repo, *keys):
        path = self.tasks(repo)
        text = path.read_text()
        for key in keys:
            text = text.replace("[ ] " + key, "[X] " + key)
        path.write_text(text)

    def test_five_findings_and_three_gaps_exact_prompts(self):
        self.start()
        self.to_analysis()
        self.finish(FRONT, self.prepare("analyze"), outcome="findings", findingCount=5)
        fix = self.prepare("analyze", text=FIX, files=[self.feature(FRONT) + "/spec.md"])
        self.assertEqual(fix["thinking"], ASTRA["thinking"])
        (self.docs(FRONT) / "spec.md").write_text("Resolved A1 through A5")
        self.finish(FRONT, fix)
        self.clean()
        impl = self.prepare("implement")
        self.check(FRONT, "T001", "T002", "T006")
        self.finish(FRONT, impl)
        review = self.prepare("converge")
        path = self.tasks(FRONT)
        added = ["T007", "T008", "T009"]
        path.write_text(path.read_text() + "".join(f"- [ ] {key} Gap\n" for key in added))
        self.finish(FRONT, review, outcome="tasks_appended", findingCount=3)
        impl = self.prepare("implement")
        self.assertEqual(self.active()["scope"]["tasks"], added)
        self.assertEqual(impl["model"], SOL["model"])
        self.check(FRONT, *added)
        self.finish(FRONT, impl)
        result = self.finish(FRONT, self.prepare("converge"), outcome="converged", findingCount=0)
        self.assertTrue(result["complete"])
        self.assertEqual([m["prompt"] for m in self.calls[1:]], [
            "$speckit-clarify", "$speckit-plan", "$speckit-tasks", "$speckit-analyze", FIX,
            "$speckit-analyze", "$speckit-implement", "$speckit-converge",
            "$speckit-implement", "$speckit-converge"])
        self.assertEqual(result["stats"], {"messages": 11, "corrections": 1})

    def test_live_test_only_waits_and_editorial_change_preserves_receipts(self):
        self.start(both=True)
        self.to_analysis(BACK)
        self.clean(BACK)
        slow = self.prepare("implement", BACK)
        self.to_analysis()
        self.clean()
        independent = self.prepare("implement")
        self.assertEqual(self.active()["scope"]["tasks"], ["T001", "T002"])
        self.check(FRONT, "T001", "T002")
        before = self.finish(FRONT, independent)
        self.assertEqual(before["next"][FRONT]["blockedTasks"], {"T006": ["backend:T002"]})
        spec = self.docs(BACK) / "spec.md"
        spec.write_text("## Clarifications\n[link](../README.md)")
        after = self.invoke("impact", "order", BACK, data={
            "kind": "editorial", "evidence": "Only Markdown link target in Clarifications"})
        for result in (before, after):
            result["next"][FRONT].pop("dependencySeconds")
        self.assertEqual(before["next"][FRONT], after["next"][FRONT])
        self.assertFalse(after["invalidated"])
        self.assertFalse(after["changed"])
        self.check(BACK, "T002")
        state = self.finish(BACK, slow, completedTasks=["T002"])
        self.assertEqual(state["next"][FRONT]["readyTasks"], ["T006"])
        self.assertEqual(state["next"][BACK]["readyTasks"], ["T001", "T006"])

    def test_parallel_dependency_change_wait_cursors_and_two_successful_receipts(self):
        self.start(both=True)
        self.to_analysis(BACK)
        self.clean(BACK)
        self.to_analysis()
        self.clean()
        backend, frontend = self.prepare("implement", BACK), self.prepare("implement")
        wait = self.invoke("wait", "order")
        self.assertEqual(len(wait["targets"]), 2)
        advance = {"threadId": frontend["threadId"], "turnId": self.last[FRONT], "cursor": "next"}
        changed = self.invoke("cursor", "order", FRONT, data=advance)
        self.assertEqual(changed["targets"][0]["afterCursor"], "next")
        self.invoke("cursor", "order", FRONT, data=advance, ok=False)
        self.assertEqual(changed, self.invoke("wait", "order"))  # timeout
        (self.projects[BACK] / CONTRACT).write_text("required: [amount, currency]\n")
        state = self.invoke("status", "order")
        change = {"kind": "contract", "stage": "plan", "artifact": "wallet",
                  "evidence": "Response currency now required. Only API adapter reads the field.",
                  "affected": [{"project": FRONT, "step": "T002"}]}
        self.invoke("impact", "order", BACK, data={**change, "sha256": "old"}, ok=False)
        self.invoke("impact", "order", BACK, data={**change, "sha256": state["changed"][0]["sha256"]})
        self.check(BACK, "T001", "T002", "T006")
        self.finish(BACK, backend)
        self.assertEqual(self.invoke("wait", "order")["targets"], [changed["targets"][0]])
        self.check(FRONT, "T001", "T002")
        state = self.finish(FRONT, frontend)
        self.assertEqual(state["next"][FRONT]["completedTasks"], ["T001"])
        self.assertEqual(state["next"][FRONT]["readyTasks"], ["T002", "T006"])
        self.assertEqual(state["next"][BACK]["completed"], 3)
        self.assertEqual(state["stats"]["messages"], 12)
        self.assertFalse(self.invoke("wait", "order")["targets"])
        self.assertEqual(state["next"][FRONT]["stage"], "implement")

    def test_compaction_wrong_feature_skill_and_task_stop_only_current_turn(self):
        self.start()
        self.to_analysis()
        self.clean()
        root = self.projects[FRONT]
        old = root / "specs/016-old"
        old.mkdir()
        (old / "spec.md").write_text("Old spec")
        packet = self.prepare("implement")
        state = self.active()
        self.assertEqual((state["feature"], state["stage"]), ("017-shop", "implement"))
        self.assertEqual(state["worktree"], str(root))
        self.check(FRONT, "T001")
        for mismatch in ({"feature": "specs/016-old"}, {"stage": "plan"}, {"completedTasks": ["T100"]}):
            self.invoke("record", "order", FRONT, data=self.reply(packet, **mismatch), ok=False)
        (old / "tasks.md").write_text("- [X] T001 Old task\n")
        self.invoke("record", "order", FRONT, data=self.reply(packet, completedTasks=["T001"]), ok=False)
        state = self.finish(FRONT, packet, status="blocked", evidence="Unrelated feature changed")
        self.assertFalse(state["next"][FRONT]["ready"])
        self.assertEqual(state["next"][FRONT]["lastReviews"]["analyze"]["outcome"], "clean")
        (root / ".specify/feature.json").write_text(json.dumps({"feature_directory": "specs/016-old"}))
        self.invoke("reopen", "order", "implement", FRONT)
        self.prepare("implement", ok=False)
        self.assertEqual(len(self.calls), 6)

    def test_upgrade_with_two_outstanding_legacy_implement_messages(self):
        self.start(both=True)
        for repo in (BACK, FRONT):
            self.to_analysis(repo)
            self.clean(repo)
        path = next((self.product / ".git/speckit-manager").glob("delivery-*.json"))
        old = json.loads(path.read_text())
        old.pop("features")
        old.pop("roots")
        old["results"]["implement"] = {
            r: {"ticket": "old-" + r, "status": "pending", "tasks": ["T001"], "previouslyChecked": []}
            for r in self.projects}
        path.write_text(json.dumps(old))
        for repo in (FRONT, BACK):
            args = ("worker", "order", self.product, self.bindings["controller"], repo, "old-" + repo)
            kwargs = {"cwd": self.projects[repo], "thread": self.thread(repo)["id"]}
            before = path.read_bytes()
            self.invoke(*args[:-1], "wrong", **kwargs, ok=False)
            self.invoke(*args, cwd=self.projects[repo], thread="another", ok=False)
            self.assertEqual(self.invoke(*args, **kwargs)["tasks"], ["T001"])
            self.assertEqual(before, path.read_bytes())
            self.invoke("record", "order", repo, data={"ticket": args[-1]}, ok=False)
            self.prepare("implement", repo, ok=False)
            turn = {"thread": self.thread(repo), "turnId": "original-" + repo, "stage": "implement"}
            self.invoke("sent", "order", repo, data={**turn, "previousTurnId": None,
                        "legacyEvidence": "Verified original assignment in the existing thread"})
            self.check(repo, "T001")
            self.invoke("record", "order", repo, data={**turn, "turnStatus": "completed",
                        "model": SOL["model"], "reasoningEffort": SOL["thinking"], "status": "done",
                        "feature": self.feature(repo), "evidence": "Confirmed old implementation and tests"})
            self.invoke(*args, **kwargs, ok=False)
            state = self.invoke("resume", "order", repo, data={"thread": self.thread(repo),
                                "feature": self.feature(repo), "evidence": "Matched prior files and turn"})
            self.assertEqual(state["next"][repo]["completedTasks"], ["T001"])
            self.assertNotIn("T001", state["next"][repo]["readyTasks"])
        self.assertEqual(len(self.calls), 10)

    def test_upgrade_partial_legacy_run_and_review_evidence_idempotent(self):
        self.start()
        self.to_analysis()
        self.clean()
        msg = self.prepare("implement")
        self.check(FRONT, "T001")
        self.finish(FRONT, msg, completedTasks=["T001"])
        path = next((self.product / ".git/speckit-manager").glob("delivery-*.json"))
        legacy = json.loads(path.read_text())
        for key in ("features", "roots", "checks", "messages", "reviews"):
            legacy.pop(key, None)
        prior = legacy["results"]["analyze"][FRONT]
        proof = {"threadId": self.thread(FRONT)["id"], "turnId": prior["turnId"], "turnStatus": "completed",
                 "model": ASTRA["model"], "reasoningEffort": ASTRA["thinking"], "stage": "analyze",
                 "outcome": prior.pop("outcome"), "findingCount": prior.pop("findingCount"),
                 "feature": self.feature(FRONT), "evidence": "Confirmed full report in prior turn"}
        path.write_text(json.dumps(legacy))
        data = {"feature": self.feature(FRONT), "thread": self.thread(FRONT),
                "evidence": "Reviewed local state and worktree against previous turns"}
        self.prepare("implement", ok=False)
        unverified = self.invoke("resume", "order", FRONT, data=data)
        self.assertIn("frontend:analyze", unverified["stale"])
        self.prepare("implement", ok=False)
        data["proofs"] = {"analyze": proof}
        first = self.invoke("resume", "order", FRONT, data=data)
        previous = path.read_bytes()
        second = self.invoke("resume", "order", FRONT, data=data)
        self.assertEqual(first, second)
        self.assertEqual(previous, path.read_bytes())
        self.assertEqual(first["models"], MODELS)
        self.assertEqual(first["next"][FRONT]["completedTasks"], ["T001"])
        self.assertEqual(self.prepare("implement")["model"], SOL["model"])
        self.assertEqual(self.active()["scope"]["tasks"], ["T002", "T006"])
        self.assertEqual(len(self.calls), 7)

    def test_preexisting_gate_separate_from_feature_and_test_reuse(self):
        self.start()
        self.to_analysis()
        self.clean()
        call = self.prepare("implement")
        self.check(FRONT, "T001", "T002", "T006")
        check = {"scope": "PHPStan", "revision": "rev-1", "gate": "ci", "result": "pre-existing",
                 "evidence": "CI log at rev-1"}
        self.invoke("record", "order", FRONT, data=self.reply(call, checks=[check]), ok=False)
        check["baseline"] = "Same diagnostic on parent at rev-0"
        passing = {"scope": "module", "revision": "rev-1", "gate": "acceptance",
                   "result": "passed", "evidence": "Test report at rev-1"}
        self.finish(FRONT, call, checks=[check, passing])
        packet = self.prepare("converge")
        self.assertEqual(self.active()["scope"]["checks"], [check, passing])
        state = self.finish(FRONT, packet, outcome="converged", findingCount=0)
        self.assertTrue(state["complete"] and state["ciBlocked"] and state["releaseBlocked"])
        self.assertFalse(state["invalidated"])
        self.assertEqual(state["stats"]["messages"], 7)
        retest = {"kind": "local", "evidence": "New rounding implementation",
                  "retest": [{"project": FRONT, "scope": "module", "gate": "acceptance", "revision": "rev-2"}]}
        state = self.invoke("impact", "order", FRONT, data=retest)
        self.assertFalse(state["complete"])
        self.assertEqual(state["next"][FRONT]["checks"][0], check)
        self.assertEqual(state["next"][FRONT]["checks"][1]["result"], "incomplete")
        result = self.invoke("checks", "order", FRONT, data={"checks": [{**passing, "revision": "rev-2"}]})
        self.assertTrue(result["complete"] and result["ciBlocked"])
        self.assertEqual(result["stats"]["messages"], 7)

    def test_parallel_findings_and_other_manager_finished_before_fix(self):
        self.start(both=True)
        self.to_analysis(BACK)
        self.to_analysis(FRONT)
        provider, client = self.prepare("analyze", BACK), self.prepare("analyze")
        state = self.finish(BACK, provider, outcome="findings", findingCount=1,
                            evidence="Incorrect Clarifications link")
        self.assertEqual(state["next"][FRONT]["action"], "pending")
        state = self.finish(FRONT, client, outcome="clean", findingCount=0)
        self.assertEqual(state["next"][FRONT]["readyTasks"], ["T001", "T002"])
        fix = self.prepare("analyze", BACK, text=FIX, files=[self.feature(BACK) + "/spec.md"])
        (self.docs(BACK) / "spec.md").write_text("## Clarifications\n[corrected](guide.md)")
        self.finish(BACK, fix)
        self.clean(BACK)
        state = self.invoke("status", "order")
        self.assertEqual(state["next"][FRONT]["attempts"]["analyze"], 1)
        self.assertEqual(state["next"][FRONT]["readyTasks"], ["T001", "T002"])
        self.assertFalse(state["invalidated"] or state["changed"])

    def test_missing_receipts_and_repeated_findings_require_narrow_review(self):
        self.start()
        self.docs(FRONT).mkdir(parents=True)
        (self.docs(FRONT) / "spec.md").write_text("Existing spec alone")
        data = {"thread": self.thread(FRONT), "feature": self.feature(FRONT), "evidence": "Reviewed files"}
        state = self.invoke("resume", "order", FRONT, data=data)
        self.assertFalse(state["next"][FRONT]["ready"])
        self.prepare("specify", ok=False)
        proof = {"threadId": self.thread(FRONT)["id"], "turnId": "old-spec", "turnStatus": "completed",
                 "stage": "specify", "feature": self.feature(FRONT), "model": ASTRA["model"],
                 "reasoningEffort": ASTRA["thinking"], "evidence": "Actual previous Specify turn"}
        state = self.invoke("resume", "order", FRONT, data={**data, "proofs": {"specify": proof}})
        self.assertEqual(state["stage"], "clarify")
        for step in ("clarify", "plan"):
            self.finish(FRONT, self.prepare(step))
        call = self.prepare("tasks")
        self.tasks(FRONT).write_text("- [ ] T001 First\n")
        self.finish(FRONT, call, taskFile=self.feature(FRONT) + "/tasks.md")
        finding = {"outcome": "findings", "findingCount": 1, "evidence": "A1 missing case"}
        self.finish(FRONT, self.prepare("analyze"), **finding)
        fix = self.prepare("analyze", text=FIX, files=[self.feature(FRONT) + "/spec.md"])
        (self.docs(FRONT) / "spec.md").write_text("Ineffective attempted correction")
        self.finish(FRONT, fix)
        state = self.finish(FRONT, self.prepare("analyze"), **finding)
        self.assertIn("Repeated findings", state["next"][FRONT]["review"])
        self.prepare("analyze", ok=False)
        self.assertFalse(state["complete"])
