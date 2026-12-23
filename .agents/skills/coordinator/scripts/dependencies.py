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
                require(self.parents[node] <= self.valid, "Upstream result needs review")
                if step in PASS:
                    require(item.get("outcome") == PASS[step] and item.get("findingCount") == 0,
                            f"Missing explicit {PASS[step]} verdict. Reopen {step} for a fresh review.")
                for key in self.outputs.get(node, ()):
                    output = item.get("artifacts", {}).get(key)
                    require(output, f"Missing reviewed output {key}")
                    data = file_data(self.roots[repo], output["path"])
                    require(hashlib.sha256(data).hexdigest() == output["sha256"],
                            f"Changed output {output['path']}")
                if step == "tasks":
                    original = self.files[repo]
                    now, self.checked[repo], body = task_list(self.roots[repo], original["path"])
                    appending = self.item(repo, "converge").get("status") == "pending"
                    require(now == original or (appending and digest(body[:original["size"]]) == original["hash"]
                            and now["ids"][:len(original["ids"])] == original["ids"]),
                            "Task definitions changed. Review tasks.md.")
                if TASK.fullmatch(step):
                    require(step in self.checked[repo], "Completed task is no longer checked")
                self.valid.add(node)
            except (ValueError, OSError) as exc:
                self.stale[node] = str(exc)

    def progress(self, repo):
        stage = self.current(repo)
        item = self.item(repo, stage)
        state = {"stage": stage, "ready": False}
        if repo in self.run.get("reviews", {}):
            state["lastReviews"] = self.run["reviews"][repo]
        if item:
            state["result"] = item
        if not stage:
            return state
        node = (repo, stage)
        waiting = self.parents[node] - self.valid
        if stage == "implement":
            waiting = {n for n in waiting if n[0] != repo or not TASK.fullmatch(n[1])}
            ready, blocked = [], {}
            for key in self.files[repo]["ids"]:
                task = (repo, key)
                if task in self.valid:
                    continue
                missing = self.parents[task] - self.valid
                if missing or task in self.stale:
                    blocked[key] = sorted(map(label, missing or {task}))
                else:
                    ready.append(key)
            state.update(readyTasks=ready, blockedTasks=blocked,
                         completedTasks=[key for key in self.files[repo]["ids"] if (repo, key) in self.valid])
        state["waiting"] = sorted(map(label, waiting))
        state["ready"] = bool(not waiting and item.get("status") != "pending"
                              and (stage != "implement" or state["readyTasks"]))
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
                output = self.item(*source)["artifacts"][key]
                path = Path(self.roots[source[0]]) / output["path"]
                inputs.append(f"{label(source)} {key} {path} SHA-256 {output['sha256']}")
            nodes.extend(parent for parent in self.parents[node] if parent[0] == repo)
        return sorted(set(inputs))

    def invalidate(self, seeds):
        affected = set(seeds)
        for node in self.nodes:
            if node in affected or self.parents[node] & affected:
                affected.add(node)
                repo, step = node
                require(self.item(*node).get("status") != "pending", "Reconcile affected pending messages first")
                if TASK.fullmatch(step):
                    self.run["completed"].get(repo, {}).pop(step, None)
                else:
                    self.run["results"].get(step, {}).pop(repo, None)
        return sorted(map(label, affected))

    def review(self, repo, stage, item, reply):
        """Only a fresh, explicit zero-finding verdict releases downstream work."""
        outcome, count = reply.get("outcome"), reply.get("findingCount")
        require(type(count) is int and count >= 0, "Report a nonnegative integer findingCount")
        expected = PASS[stage] if count == 0 else ("findings" if stage == "analyze" else "tasks_appended")
        require(outcome == expected, f"Expected explicit {expected} for {count} findings")
        original = self.files[repo]
        data = file_data(self.roots[repo], original["path"])
        before = item.get("reviewInput")
        require(before, "Missing review baseline. Reconcile the turn and request a fresh review.")
        require(hashlib.sha256(data[:before["size"]]).hexdigest() == before["hash"],
                "Existing task content changed during review")
        reviews = self.run.setdefault("reviews", {}).setdefault(repo, {})
        result = {"round": reviews.get(stage, {}).get("round", 0) + 1,
                  "outcome": outcome, "findingCount": count,
                  "turnId": reply["turnId"], "evidence": reply["evidence"]}
        reviews[stage] = result
        if outcome != "tasks_appended":
            require(len(data) == before["size"], "Expected tasks.md unchanged for this verdict")
        if count == 0:
            require("repairStage" not in reply, "A passing verdict cannot request repairs")
            item.update(outcome=outcome, findingCount=0)
            return
        if stage == "analyze":
            owner = reply.get("repairStage")
            require(owner in CORE[:CORE.index("analyze")], "Identify the earliest stage needing a correction")
            result.update(repairStage=owner, taskFile=original["path"], taskHash=original["hash"])
        else:
            owner = "implement"
            now, checked, _ = task_list(self.roots[repo], original["path"])
            added = now["ids"][len(original["ids"]):]
            require(len(added) == count and not checked.intersection(added),
                    "Expected one new unchecked task per reported finding")
            self.item(repo, "tasks")["file"] = now
            result.update(repairStage=owner, addedTasks=added)
        # Reopen the owner and downstream consumers, keeping already verified
        # task IDs when Converge appends work. No implicit second skill call.
        item["status"] = "reviewed"
        self.invalidated = self.invalidate({(repo, owner)})

    def accept(self, repo, stage, item, reply):
        """Validate actual files only after the Coordinator has reviewed the matching turn."""
        self.check_assignment(repo, stage, item.get("tasks", []))
        root = self.roots[repo]
        if stage in PASS:
            self.review(repo, stage, item, reply)
            if self.invalidated:
                return "rework"
        artifacts = reply.get("artifacts", {})
        require(isinstance(artifacts, dict) and set(artifacts) == self.outputs.get((repo, stage), set()),
                "Supply the exact required artifact names and repo-relative paths")
        if artifacts:
            item["artifacts"] = {key: {"path": name, "sha256": hashlib.sha256(file_data(root, name)).hexdigest()}
                                 for key, name in artifacts.items()}
        if stage == "tasks":
            item["file"] = task_list(root, reply.get("taskFile"))[0]
            prior = self.run.get("reviews", {}).get(repo, {}).get("analyze", {})
            if prior.get("repairStage") == "tasks":
                require(item["file"]["path"] == prior["taskFile"] and item["file"]["hash"] != prior["taskHash"],
                        "Correct the existing task definitions before requesting another analysis")
        if stage == "implement":
            assigned = set(item["tasks"])
            checked = self.checked[repo]
            require(assigned <= checked, "Assigned tasks remain unchecked")
            require(set(item["previouslyChecked"]) <= checked, "Previously checked tasks were reopened on disk")
            require(checked - set(item["previouslyChecked"]) <= assigned,
                    "Unassigned tasks were checked. Review before continuing.")
            completed = self.run["completed"].setdefault(repo, {})
            completed.update(dict.fromkeys(item["tasks"], {"turnId": reply["turnId"], "evidence": reply["evidence"]}))
            if set(completed) != set(self.files[repo]["ids"]):
                return "partial"
        return "done"
