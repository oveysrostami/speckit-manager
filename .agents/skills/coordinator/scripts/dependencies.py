"""Repo-local Spec Kit order, cross-repository prerequisites and reviewed inputs."""
from graphlib import CycleError, TopologicalSorter
import hashlib
from pathlib import Path
import re

from chat_setup import CORE, EXTENSIONS, digest, require

BUG = tuple("bug-" + step for step in EXTENSIONS["bug"])
PASS = {"analyze": "clean", "converge": "converged"}
TASK = re.compile(r"T\d{3,}")
BOX = re.compile(r"^([ \t]*[-*+] \[)([ xX])(\]\s+(T\d{3,})\b.*)$", re.M)


def stages(run):
    end = run["through"]
    order = CORE if end in CORE else BUG
    require(end in order, "Unknown final stage")
    return order[:order.index(end) + 1]


def file_data(root, name):
    require(isinstance(name, str) and name and not Path(name).is_absolute(), "Expected a relative file")
    path = Path(root)
    for part in Path(name).parts:
        require(part not in ("..", ".git"), "File outside the project")
        path /= part
        require(not path.is_symlink(), f"Linked dependency: {name}")
    require(path.is_file(), f"Missing dependency: {name}")
    data = path.read_bytes()
    require(data.strip(), f"Empty dependency: {name}")
    return data


def task_list(root, name):
    require(isinstance(name, str) and Path(name).name == "tasks.md", "Expected the project's tasks.md")
    text = file_data(root, name).decode("utf-8")
    boxes = [(match[4], match[2] != " ") for match in BOX.finditer(text)]
    require(boxes and len(dict(boxes)) == len(boxes), "Expected unique Spec Kit task IDs in tasks.md")
    # Only checkbox changes are expected during implementation.
    body = BOX.sub(r"\g<1> \g<3>", text).rstrip()
    return {"path": name, "ids": [key for key, _ in boxes], "hash": digest(body), "size": len(body)}, {
        key for key, checked in boxes if checked}, body


def endpoints(rule):
    require(isinstance(rule, dict) and rule.keys() <= {
        "producer", "consumer", "stage", "task", "required_before", "required_before_task", "artifact"
    }, "Invalid dependency fields")
    require(("stage" in rule) != ("task" in rule)
            and ("required_before" in rule) != ("required_before_task" in rule),
            "Choose one prerequisite and one consumer stage or task")
    for field in ("task", "required_before_task"):
        if field in rule:
            require(TASK.fullmatch(rule[field]), "Use a task ID like T001")
    for field in ("stage", "required_before"):
        if field in rule:
            require(rule[field] in CORE + BUG, "Unknown Spec Kit stage")
    if "artifact" in rule:
        require("stage" in rule and re.fullmatch(r"[\w.-]+", rule["artifact"]),
                "Use a named output of a producer stage")
    return ((rule["producer"], rule.get("stage", rule.get("task"))),
            (rule["consumer"], rule.get("required_before", rule.get("required_before_task"))))


def label(node):
    return f"{node[0]}:{node[1]}"


class Flow:
    def __init__(self, run, setup):
        self.run = run
        self.order = stages(run)
        self.roots = {r: setup["targets"][r]["path"] for r in run["projects"]}
        self.files = {}
        self.parents = {}
        self.outputs = {}
        self.inputs = {}
        self.checked = {}
        self.stale = {}
        self.changed = {}
        self.invalidated = []
        self.valid = set()
        for repo in self.roots:
            for index, stage in enumerate(self.order):
                self.parents[repo, stage] = {(repo, self.order[index - 1])} if index else set()
            tasks = self.item(repo, "tasks")
            if tasks.get("status") == "done":
                self.files[repo] = tasks["file"]
                if "implement" in self.order:
                    for task in tasks["file"]["ids"]:
                        self.parents[repo, task] = {(repo, "analyze")}
        require(isinstance(run["dependencies"], list), "Expected a dependency list")
        for rule in run["dependencies"]:
            source, target = endpoints(rule)
            for repo, step in (source, target):
                require(repo in self.roots, "Unknown dependency project")
                if TASK.fullmatch(step) and "implement" in self.order:
                    require(repo not in self.files or step in self.files[repo]["ids"],
                            f"Unknown task {repo}:{step}. Review dependencies.")
                    self.parents.setdefault((repo, step), {(repo, "analyze")})
                require((repo, step) in self.parents, "Dependency outside authorized stages")
            self.parents[target].add(source)
            if "artifact" in rule:
                self.outputs.setdefault(source, set()).add(rule["artifact"])
                self.inputs.setdefault(target, []).append((source, rule["artifact"]))
        # A prerequisite for Implement applies to every individual implementation task.
        for node, parents in self.parents.items():
            repo, step = node
            if TASK.fullmatch(step):
                parents.update(self.parents[repo, "implement"])
                if (repo, "implement") in self.inputs:
                    self.inputs.setdefault(node, []).extend(self.inputs[repo, "implement"])
        for repo, step in self.parents:
            if TASK.fullmatch(step):
                self.parents[repo, "implement"].add((repo, step))
        try:
            self.nodes = list(TopologicalSorter(self.parents).static_order())
        except CycleError as exc:
            raise ValueError("Dependency cycle " + " → ".join(map(label, exc.args[1]))) from exc
        self.verify()

    def item(self, repo, stage):
        return self.run["results"].get(stage, {}).get(repo, {})

    def current(self, repo):
        for stage in self.order:
            if self.item(repo, stage).get("status") == "pending":
                return stage
        return next((s for s in self.order if self.item(repo, s).get("status") != "done"), None)

    def completed(self, node):
        repo, step = node
        if TASK.fullmatch(step):
            return step in self.run["completed"].get(repo, {})
        return self.item(repo, step).get("status") == "done"

    def verify(self):
        for node in self.nodes:
            if not self.completed(node):
                continue
            repo, step = node
            item = self.item(*node)
            try:
                # A changed input holds new work. It cannot erase a completed receipt.
                receipt = self.run["completed"][repo][step] if TASK.fullmatch(step) else item
                require(receipt.get("turnId") in self.run["turns"] and receipt.get("evidence"),
                        "Reconcile this result with the original turn")
                if step in PASS:
                    require(item.get("outcome") == PASS[step] and item.get("findingCount") == 0,
                            f"Missing explicit {PASS[step]} verdict. Reopen {step} for a fresh review.")
                for key in self.outputs.get(node, ()):
                    output = item.get("artifacts", {}).get(key)
                    require(output, f"Missing reviewed output {key}")
                    data = file_data(self.roots[repo], output["path"])
                    actual = hashlib.sha256(data).hexdigest()
                    if actual != output["sha256"]:
                        self.changed[node, key] = {"path": output["path"], "sha256": actual,
                                                   "previous": output["sha256"]}
                if step == "tasks":
                    original = self.files[repo]
                    now, self.checked[repo], body = task_list(self.roots[repo], original["path"])
                    appending = self.item(repo, "converge").get("status") == "pending"
                    require(now == original or (appending and digest(body[:original["size"]]) == original["hash"]
                            and now["ids"][:len(original["ids"])] == original["ids"]),
                            "Task definitions changed. Review tasks.md.")
                if TASK.fullmatch(step):
                    require(step in self.checked.get(repo, ()), "Completed task is no longer checked")
                if step == "implement" and repo in self.files:
                    require(set(self.files[repo]["ids"]) == set(self.run["completed"].get(repo, {})),
                            "Confirm the remaining implementation evidence")
                self.valid.add(node)
            except (ValueError, OSError) as exc:
                self.stale[node] = str(exc)

    def missing(self, node):
        """Follow local prerequisites, crossing repositories only at the actual handoff."""
        todo, missing, seen = [node], set(), set()
        while todo:
            current = todo.pop()
            if current in seen:
                continue
            seen.add(current)
            for source, key in self.inputs.get(current, ()):
                if (source, key) in self.changed:
                    missing.add(source)
            for parent in self.parents[current]:
                if node[1] == "implement" and parent[0] == node[0] and TASK.fullmatch(parent[1]):
                    continue  # Individual task gates are evaluated separately.
                if parent not in self.valid:
                    missing.add(parent)
                elif parent[0] == node[0]:
                    todo.append(parent)
        return missing

    def progress(self, repo):
        stage = self.current(repo)
        item = self.item(repo, stage)
        ids = self.files.get(repo, {}).get("ids", [])
        done = [key for key in ids if (repo, key) in self.valid]
        state = {"stage": stage, "ready": False, "feature": self.run.get("features", {}).get(repo),
                 "completedTasks": done, "remaining": len(ids) - len(done), "completed": len(done),
                 "checks": self.run.get("checks", {}).get(repo, []),
                 "action": item.get("status", "dispatch" if stage else "verify acceptance")}
        if self.run.get("uncertain", {}).get(repo):
            state["review"] = self.run["uncertain"][repo]
        if repo in self.run.get("reviews", {}):
            state["lastReviews"] = {s: {k: v for k, v in r.items() if k != "turnId"}
                                    for s, r in self.run["reviews"][repo].items()}
        if item:
            state["result"] = {k: item[k] for k in ("status", "evidence", "tasks", "kind") if k in item}
        if state.get("review"):
            state["action"] = "review"
        if not stage:
            return state
        node = (repo, stage)
        waiting = self.missing(node)
        if stage == "implement" and repo in self.files:
            ready, blocked = [], {}
            for key in self.files[repo]["ids"]:
                task = (repo, key)
                if task in self.valid:
                    continue
                missing = self.missing(task)
                if missing or task in self.stale:
                    blocked[key] = sorted(map(label, missing or {task}))
                else:
                    ready.append(key)
            state.update(readyTasks=ready, blockedTasks=blocked,
                         completedTasks=[key for key in self.files[repo]["ids"] if (repo, key) in self.valid])
        state["waiting"] = sorted(map(label, waiting))
        state["reasons"] = {label(n): self.stale.get(n, "review changed input" if n in self.valid
                            else "prerequisite outstanding") for n in waiting}
        if waiting:
            state["action"] = "wait for prerequisites"
        state["ready"] = bool(not waiting and "review" not in state and item.get("status") not in ("pending", "blocked")
                              and (stage != "implement" or state.get("readyTasks")))
        return state

    def check_assignment(self, repo, stage, tasks):
        require(stage and stage == self.current(repo), "Only this project's current stage is available")
        if stage == "implement":
            known = self.files[repo]["ids"]
            require(tasks and len(set(tasks)) == len(tasks) and set(tasks) <= set(known),
                    "Select a nonempty set of known implementation tasks")
            nodes = [(repo, key) for key in tasks]
        else:
            require(not tasks, "Task selection is only for Implement")
            nodes = [(repo, stage)]
        inputs = []
        seen = set()
        while nodes:
            node = nodes.pop()
            if node in seen:
                continue
            seen.add(node)
            missing = self.parents[node] - self.valid
            require(not missing and node not in self.stale, f"Waiting for {sorted(map(label, missing or {node}))}")
            for source, key in self.inputs.get(node, ()):
                require((source, key) not in self.changed, "Review changed input before dispatch")
                output = self.item(*source)["artifacts"][key]
                path = Path(self.roots[source[0]]) / output["path"]
                inputs.append(f"{label(source)} {key} {path} SHA-256 {output['sha256']}")
            nodes.extend(parent for parent in self.parents[node] if parent[0] == repo)
        return sorted(set(inputs))

    def invalidate(self, seeds, reason, *, propagate=False):
        """Recheck named results only. Keep in-flight receipts until their own settlement."""
        affected = set(seeds)
        require(affected <= self.parents.keys(), "Unknown affected stage or task")
        if propagate:
            for node in self.nodes:
                if TASK.fullmatch(node[1]) and affected.intersection(self.parents[node]):
                    affected.add(node)
        for repo, step in list(affected):
            if TASK.fullmatch(step):
                affected.add((repo, "implement"))
            if (TASK.fullmatch(step) or step == "implement") and "converge" in self.order:
                affected.add((repo, "converge"))
        for repo, step in sorted(affected):
            pending = next((s for s in self.order if self.item(repo, s).get("status") == "pending"), None)
            if pending and (step in self.order or step in self.item(repo, pending).get("tasks", [])):
                self.run.setdefault("deferred", {}).setdefault(repo, {})[step] = reason
                continue
            if TASK.fullmatch(step):
                old = self.run["completed"].get(repo, {}).pop(step, None)
            else:
                old = self.run["results"].get(step, {}).pop(repo, None)
            if old:
                self.run.setdefault("history", []).append({"project": repo, "step": step,
                                                            "reason": reason, "prior": old})
        self.invalidated = sorted(map(label, affected))
        return self.invalidated

    def impact(self, repo, change):
        """The coordinator reviews the diff and identifies the smallest affected scope."""
        kind, reason = change["kind"], change["evidence"]
        require(kind in ("editorial", "local", "contract", "product") and reason.strip(),
                "Review the specific diff first")
        targets = {(t["project"], t["step"]) for t in change.get("affected", [])}
        require(kind != "editorial" or not targets, "Editorial changes do not reopen work")
        require(kind != "local" or all(r == repo for r, _ in targets), "Local changes stay local")
        require(kind != "contract" or "artifact" in change, "Identify the reviewed contract")
        require(all((r, step) in self.parents for r, step in targets), "Unknown target")
        if "artifact" in change:
            key = change["artifact"]
            source = (repo, change["stage"])
            output = self.item(*source)["artifacts"][key]
            actual = hashlib.sha256(file_data(self.roots[repo], output["path"])).hexdigest()
            require(change["sha256"] == actual, "Review the current file revision")
            consumers = {n[0] for n, edges in self.inputs.items() if (source, key) in edges}
            require(kind in ("contract", "editorial") and all(r in consumers | {repo} for r, _ in targets),
                    "Identify actual contract consumers")
            output["sha256"] = actual
        if "taskFile" in change:
            old = self.files[repo]
            now, _, _ = task_list(self.roots[repo], change["taskFile"])
            require(now["path"] == old["path"] and set(old["ids"]) <= set(now["ids"])
                    and (kind != "editorial" or old["ids"] == now["ids"]),
                    "Preserve the existing task file and IDs")
            if set(now["ids"]) != set(old["ids"]) and "implement" in self.order:
                targets.add((repo, "implement"))
            self.item(repo, "tasks")["file"] = now
        for scope in change.get("retest", []):
            require(kind != "editorial" and scope["project"] in ({repo} | {r for r, _ in targets}),
                    "Retest only the affected scope")
            records = self.run.get("checks", {}).get(scope["project"], [])
            old = next((c for c in records if c["scope"] == scope["scope"] and c["gate"] == scope["gate"]), None)
            require(old and old["result"] == "passed" and scope["revision"].strip(), "Unknown prior pass")
            self.run.setdefault("pastChecks", []).append(old.copy())
            old.update(result="incomplete", revision=scope["revision"], evidence=reason)
        self.run.setdefault("changes", []).append({"project": repo, **change})
        return self.invalidate(targets, reason)

    def review(self, repo, stage, item, reply):
        outcome, count = reply.get("outcome"), reply.get("findingCount")
        require(type(count) is int and count >= 0, "Report a nonnegative integer findingCount")
        expected = PASS[stage] if count == 0 else ("findings" if stage == "analyze" else "tasks_appended")
        require(outcome == expected, f"Expected explicit {expected} for {count} findings")
        original = self.files[repo]
        data = file_data(self.roots[repo], original["path"])
        before = item.get("reviewInput")
        require(before and hashlib.sha256(data[:before["size"]]).hexdigest() == before["hash"],
                "Missing baseline or existing tasks changed during review")
        if outcome != "tasks_appended":
            require(len(data) == before["size"], "Expected tasks.md unchanged for this verdict")
        reviews = self.run.setdefault("reviews", {}).setdefault(repo, {})
        previous = reviews.get(stage, {})
        result = {"round": previous.get("round", 0) + 1, "outcome": outcome, "findingCount": count,
                  "turnId": reply["turnId"], "evidence": reply["evidence"]}
        reviews[stage] = result
        if not count:
            require("repairStage" not in reply, "A passing verdict cannot request repairs")
            item.update(outcome=outcome, findingCount=0)
            return "done"
        if (previous.get("outcome") == outcome and previous["findingCount"] == count
                and previous["evidence"] == reply["evidence"]):
            self.run.setdefault("uncertain", {})[repo] = "Repeated findings. Review the failed correction."
        if stage == "analyze":
            require(reply.get("repairStage", "tasks") in CORE[:4], "Invalid correction stage")
            return "correction"
        now, checked, _ = task_list(self.roots[repo], original["path"])
        added = now["ids"][len(original["ids"]):]
        require(len(added) == count and not checked.intersection(added),
                "Expected one new unchecked task per reported finding")
        self.item(repo, "tasks")["file"] = now
        result["addedTasks"] = added
        self.item(repo, "implement")["status"] = "partial"
        return "recheck"

    def accept(self, repo, stage, item, reply):
        """The assignment was gated at issue. Changes during flight get a separate review."""
        root = self.roots[repo]
        if item.get("kind") == "correction":
            old = self.files[repo]
            now, checked, _ = task_list(root, old["path"])
            require(set(old["ids"]) <= set(now["ids"]) and checked == set(item["previouslyChecked"]),
                    "Correction must preserve existing task IDs and checkboxes")
            self.item(repo, "tasks")["file"] = now
            if now["ids"] != old["ids"] and self.completed((repo, "implement")):
                self.invalidate({(repo, "implement")}, "New tasks from correction")
            return "recheck"
        if stage in PASS:
            status = self.review(repo, stage, item, reply)
            if status != "done":
                return status
        artifacts = reply.get("artifacts", {})
        require(isinstance(artifacts, dict) and set(artifacts) == self.outputs.get((repo, stage), set()),
                "Supply the exact required artifact names and repo-relative paths")
        if artifacts:
            item["artifacts"] = {key: {"path": name, "sha256": hashlib.sha256(file_data(root, name)).hexdigest()}
                                 for key, name in artifacts.items()}
        if stage == "tasks":
            item["file"] = task_list(root, reply.get("taskFile"))[0]
            require(set(self.run["completed"].get(repo, {})) <= set(item["file"]["ids"]),
                    "Keep verified task IDs")
        if stage == "implement":
            assigned = set(item["tasks"])
            checked = self.checked.get(repo, set())
            finished = set(reply.get("completedTasks", item["tasks"]))
            require(finished and finished <= assigned and finished <= checked and (repo, "tasks") not in self.stale,
                    "Confirm only assigned completed tasks against the actual checklist")
            prior = set(item["previouslyChecked"])
            require(prior <= checked and checked - prior <= finished, "Unexpected changes to task checkboxes")
            completed = self.run["completed"].setdefault(repo, {})
            completed.update(dict.fromkeys(finished, {"turnId": reply["turnId"], "evidence": reply["evidence"]}))
            if set(completed) != set(self.files[repo]["ids"]):
                return "partial"
        return "done"
