"""Worktree-local assignment recovery and evidence for existing deliveries."""
import hashlib
import json
from pathlib import Path

from chat_setup import PRODUCT, digest, git, require, verify_host
from dependencies import PASS, file_data, task_list


def marker(root):
    path = Path(root) / ".specify/feature.json"
    require(not path.is_symlink(), "Linked feature marker")
    if path.exists():
        value = json.loads(path.read_text())["feature_directory"]
        return str(Path(value).relative_to(root) if Path(value).is_absolute() else Path(value))


def active_path(setup, repo):
    entry = setup["targets"][repo]
    if entry["common"]:
        folder = Path(git(entry["path"], "rev-parse", "--absolute-git-dir")) / "speckit-manager"
        path = folder / "active.json"
    else:
        folder = Path(setup["targets"][PRODUCT]["common"]) / "speckit-manager"
        path = folder / ("active-" + digest(entry["path"]) + ".json")
    require(not folder.is_symlink() and not path.is_symlink(), "Linked assignment storage")
    return path


def feature_path(flow, repo, path=None):
    root = flow.roots[repo]
    pinned = flow.run.get("features", {}).get(repo)
    native = marker(root)
    current = pinned or path or native
    require(current and current == str(Path(current)) and current != "."
            and (path is None or path == current) and (not native or native == current),
            "Feature mismatch. Check the selected spec and Spec Kit marker.")
    file_data(root, current + "/spec.md")
    return current


def snapshot(root, feature):
    """Compare only the feature documents and sibling metadata, never the entire checkout."""
    directory = Path(root) / feature
    local, others = {}, []
    base = directory.parent
    # A root-level feature folder must not trigger a walk of the entire repository.
    if base == Path(root):
        folders = [d for d in base.iterdir() if not d.is_symlink() and (d / "spec.md").is_file()]
    else:
        folders = [base]
    for path in (p for folder in folders for p in folder.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        name = str(path.relative_to(root))
        if path.is_relative_to(directory):
            local[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            info = path.stat()
            others.append((name, info.st_size, info.st_mtime_ns))
    return {"local": local, "siblings": digest(json.dumps(sorted(others)))}


def verify_scope(flow, repo, step, item, reply):
    if step.startswith("bug-"):
        return
    run, root = flow.run, flow.roots[repo]
    if step == "specify" and reply["status"] != "done" and not reply.get("feature"):
        return
    feature = feature_path(flow, repo, reply["feature"])
    if step == "specify":
        require(feature != item.get("previousFeature") or feature == run.get("features", {}).get(repo),
                "Existing feature still selected. Reconcile Specify instead of accepting old work.")
        run.setdefault("features", {})[repo] = feature
    if step == "plan" and reply["status"] == "done":
        file_data(root, feature + "/plan.md")
    if step == "tasks" and reply["status"] == "done":
        require(reply["taskFile"] == feature + "/tasks.md", "Tasks from another feature")
    if "baseline" not in item:
        return
    before, after = item["baseline"], snapshot(root, feature)
    require(before["siblings"] == after["siblings"], "Unrelated feature changed. Review the turn.")
    changes = {k for k in before["local"].keys() | after["local"].keys()
               if before["local"].get(k) != after["local"].get(k)}
    if item["kind"] == "correction" and reply["status"] == "done":
        require(changes and changes <= set(item["files"]), "No correction or changes outside findings")
    elif step == "analyze":
        require(not changes, "Analyze must be read-only")


def save_checks(run, repo, checks):
    """One current result per scope. A different revision never inherits a pass."""
    records = run.setdefault("checks", {}).setdefault(repo, [])
    for check in checks:
        require(check["result"] in ("passed", "feature", "pre-existing", "environment",
                                    "dependency", "incomplete", "release")
                and all(check[k].strip() for k in ("scope", "revision", "evidence"))
                and check["gate"] in ("development", "acceptance", "ci", "release"),
                "Review the check, exact revision, gate and evidence")
        if check["result"] == "pre-existing":
            require(check.get("baseline", "").strip(), "Supply pre-existing failure evidence")
        records[:] = [r for r in records if (r["scope"], r["gate"]) != (check["scope"], check["gate"])]
        records.append({k: check[k] for k in ("scope", "revision", "gate", "result", "evidence", "baseline")
                        if k in check})


def recover(flow, setup, repo, data):
    """Import only reviewed, real turns. Existing results survive gaps in older formats."""
    run, root = flow.run, flow.roots[repo]
    verify_host(setup["targets"][repo], data["thread"])
    feature = feature_path(flow, repo, data["feature"])
    require(data["evidence"].strip(), "Verify worktree, feature and prior evidence")
    require(not any(flow.item(repo, s).get("status") == "pending" for s in flow.order),
            "Reconcile the existing turn first")
    run.setdefault("features", {})[repo] = feature
    run.setdefault("roots", {})[repo] = root
    proofs = data.get("proofs", {})
    require(proofs.keys() <= set(flow.order), "Stage outside run")
    for step in flow.order:
        proof = proofs.get(step)
        item = flow.item(repo, step)
        if not proof:
            continue
        turn = proof["turnId"]
        pair = item.get("pair", run["models"].get(step, run["models"].get("default")))
        require(turn.strip() and proof["threadId"] == setup["targets"][repo]["thread"]
                and proof["turnStatus"] == "completed" and proof["stage"] == step
                and proof["feature"] == feature and proof["evidence"].strip()
                and (proof["model"], proof["reasoningEffort"]) == (pair["model"], pair["thinking"]),
                "Missing or inconsistent prior turn evidence")
        require(turn not in run["turns"] or item.get("turnId") == turn, "Reused turn")
        if item.get("status") == "done":
            require(item.get("turnId", turn) == turn, "Do not replace a different verified result")
        result = {**item, "turnId": turn, "evidence": proof["evidence"], "status": "done"}
        if step == "plan":
            file_data(root, feature + "/plan.md")
        if step == "tasks":
            result["file"] = task_list(root, feature + "/tasks.md")[0]
            if "file" in item:
                require(item["file"] == result["file"], "Review changes to prior tasks separately")
        if step in PASS:
            require(proof["outcome"] == PASS[step] and type(proof["findingCount"]) is int
                    and proof["findingCount"] == 0, "Verify the explicit report")
            result.update(outcome=PASS[step], findingCount=0)
            run.setdefault("reviews", {}).setdefault(repo, {})[step] = {
                "round": run.get("reviews", {}).get(repo, {}).get(step, {}).get("round", 1),
                "outcome": PASS[step], "findingCount": 0, "evidence": proof["evidence"]}
        for key in flow.outputs.get((repo, step), set()):
            output = proof["artifacts"][key]
            require(item.get("artifacts", {}).get(key, output) == output,
                    "Review changes to prior artifacts separately")
            require(hashlib.sha256(file_data(root, output["path"])).hexdigest() == output["sha256"],
                    "Verify the reviewed artifact version")
            result.setdefault("artifacts", {})[key] = output
        if step == "implement":
            tasks, checked, _ = task_list(root, feature + "/tasks.md")
            ids = set(proof["completedTasks"])
            require(ids and ids <= checked, "Check implementation evidence and matching tasks")
            completed = run["completed"].setdefault(repo, {})
            for key in ids:
                completed.setdefault(key, {"turnId": turn, "evidence": proof["evidence"]})
            if set(completed) != set(tasks["ids"]):
                result["status"] = "partial"
        if turn not in run["turns"]:
            run["turns"].append(turn)
        run["results"].setdefault(step, {})[repo] = result
    save_checks(run, repo, data.get("checks", []))
    run.setdefault("uncertain", {}).pop(repo, None)
    current = flow.current(repo)
    blocked = flow.item(repo, current)
    if blocked.get("status") == "blocked" and data.get("resolution", "").strip():
        blocked["status"] = "correction" if blocked.get("kind") == "correction" else "recheck"
        blocked["resolution"] = data["resolution"]
    if data.get("uncertain"):
        run["uncertain"][repo] = data["uncertain"]
    elif current == "specify" and not flow.item(repo, current):
        run["uncertain"][repo] = "Verify prior Specify evidence before editing an existing feature"
    elif current and not flow.item(repo, current) and any(
            flow.item(repo, s) for s in flow.order[flow.order.index(current) + 1:]):
        run["uncertain"][repo] = f"Reconcile missing {current} evidence before continuing"
    elif current in ("plan", "tasks") and not flow.item(repo, current) and (
            Path(root) / feature / (current + ".md")).exists() and not data.get("resolution", "").strip():
        run["uncertain"][repo] = f"Check existing {current}.md before repeating this step"
    if flow.item(repo, "tasks").get("file", {}).get("path", feature + "/tasks.md") != feature + "/tasks.md":
        raise ValueError("Prior task file belongs to a different feature")
    if flow.item(repo, "plan").get("status") == "done":
        file_data(root, feature + "/plan.md")
    if flow.item(repo, "implement").get("status") == "done":
        tasks, checked, _ = task_list(root, feature + "/tasks.md")
        require(set(tasks["ids"]) == set(run["completed"].get(repo, {})) == checked,
                "Reconcile prior implementation receipts")
