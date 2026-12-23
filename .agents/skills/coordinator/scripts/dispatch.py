"""Prepare single-stage Codex calls. Only the Coordinator contacts chats or reviews replies."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from chat_setup import CORE, PRODUCT, digest, identity, require, save, session, verify_host
from delivery_state import active_path, feature_path, marker, recover, save_checks, snapshot, verify_scope
from dependencies import BUG, PASS, TASK, Flow, endpoints, file_data, label, stages

EFFORTS = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"}
STAGE_NAME = r"\b(?:" + "|".join((*CORE, *BUG)) + r")\b"
EXTRA_COMMAND = re.compile(
    r"[$/]speckit[-.]\w|speckit[-.]" + STAGE_NAME +
    r"|\b(?:run|start|execute|then|proceed to)\s+" + STAGE_NAME +
    r"|" + STAGE_NAME + r"\s+(?:را\s+|رو\s+|هم\s+)?(?:اجرا\s+|شروع\s+)?کن\b", re.I)


def read_object():
    value = json.load(sys.stdin)
    require(isinstance(value, dict), "Expected a JSON object")
    return value


def configure(run, options):
    require(set(options) <= {"through", "models", "dependencies"} and options,
            "Expected through, models or dependencies")
    before = stages(run) if "through" in run else ()
    run.update(options)
    require("through" in run and "models" in run, "Choose the last stage and models for this run")
    order = stages(run)
    require(order[:len(before)] == before, "Cannot skip, shorten or change the workflow")
    models = run["models"]
    require(isinstance(models, dict) and models.keys() <= {"default", "correction", *(CORE if order[0] == CORE[0] else BUG)},
            "Use default and individual stage names for models")
    for pair in models.values():
        require(isinstance(pair, dict) and set(pair) == {"model", "thinking"}
                and isinstance(pair["model"], str) and re.fullmatch(r"[A-Za-z0-9][\w.-]*", pair["model"])
                and pair["thinking"] in EFFORTS, "Expected an exact model ID and supported thinking level")
    missing = [s for s in order if s not in models and "default" not in models]
    require(not missing, f"Choose models and thinking for {missing}")


def pending(flow, repo):
    for step in flow.order:
        item = flow.item(repo, step)
        if item.get("status") == "pending":
            return step, item
    raise ValueError("No pending assignment")


def prepare(flow, setup, repo, step, selected, data):
    run, root = flow.run, flow.roots[repo]
    state = flow.progress(repo)
    require(step == state["stage"] and state["ready"], f"Stage unavailable for {repo}. Check status.")
    target = setup["targets"][repo]
    thread = data["thread"]
    verify_host(target, thread)
    require(thread["status"]["type"] == "idle", "Check the active turn before dispatch")
    last = data["lastTurnId"]
    require(last is None or last.strip(), "Use the current host turn boundary")
    path = active_path(setup, repo)
    if path.exists():
        require(json.loads(path.read_text()).get("status") != "pending", "Reconcile current worktree assignment")
    tasks = selected or state.get("readyTasks", [])
    require(set(tasks) <= set(state.get("readyTasks", [])), "Tasks are blocked, unknown or already complete")
    inputs = flow.check_assignment(repo, step, tasks)
    results = run["results"].setdefault(step, {})
    prior = results.get(repo, {})
    kind = prior.get("kind", "stage") if prior.get("status") == "question" else "stage"
    if prior.get("status") == "correction":
        kind = "correction"
    text = data.get("text", "").strip()
    require(not EXTRA_COMMAND.search(text), "Never include follow-up commands")
    answer = prior.get("status") == "question"
    if answer or kind == "correction":
        require(text and (answer or len(text) <= 300), "Provide only the answer or a short correction")
        prompt = text
    elif step == "specify" or step in BUG:
        require(text, "Provide project-specific context")
        prompt = "$speckit-" + step + "\n\n" + text
    else:
        require(not text, "Ordinary stages take no added prompt")
        prompt = "$speckit-" + step
    models = run["models"]
    pair = models.get(step, models.get("default"))
    if kind == "correction":
        pair = models.get("correction", pair)
    feature = run.get("features", {}).get(repo)
    if step in CORE and step != "specify":
        feature = feature_path(flow, repo)
    if tasks and answer:
        require(tasks == prior["tasks"], "Keep the original task selection when answering")
    item = {"status": "pending", "assignment": secrets.token_hex(12), "kind": kind, "pair": pair,
            "before": last, "promptHash": digest(prompt), "started": time.time(), "answer": answer}
    if prior:
        item["prior"] = prior
    if step == "specify":
        item["previousFeature"] = prior.get("previousFeature") if answer else marker(root)
    if feature and step in CORE:
        item["baseline"] = snapshot(root, feature)
    if kind == "correction":
        files = data.get("files", prior.get("files"))
        require(files and set(files) <= item["baseline"]["local"].keys(), "Locate the findings in this feature")
        item["files"] = files
    elif step in PASS:
        body = file_data(root, flow.files[repo]["path"])
        item["reviewInput"] = {"size": len(body), "hash": hashlib.sha256(body).hexdigest()}
    if tasks or kind == "correction":
        item.update(tasks=tasks, previouslyChecked=sorted(flow.checked[repo]))
    results[repo] = item
    run.setdefault("roots", {})[repo] = root
    scope = {"tasks": tasks, "inputs": inputs, "outputs": sorted(flow.outputs.get((repo, step), set())),
             "files": item.get("files", []), "checks": state["checks"]}
    if kind == "correction":
        scope["findings"] = state["lastReviews"]["analyze"]["evidence"]
    active = {"project": repo, "worktree": root, "feature": Path(feature).name if feature else run["id"],
              "featurePath": feature, "stage": step, "kind": kind, "scope": scope,
              "assignment": item["assignment"], "status": "pending"}
    return {"threadId": target["thread"], **pair, "prompt": prompt}, active


def attach(flow, setup, repo, data):
    step, item = pending(flow, repo)
    verify_host(setup["targets"][repo], data["thread"])
    turn = data["turnId"]
    require(turn.strip() and turn not in flow.run["turns"] and turn != item.get("before")
            and data["previousTurnId"] == item.get("before")
            and data["stage"] == step and turn == item.get("sent", turn), "Wrong or stale turn")
    if "promptHash" in item:
        require(data.get("receiptTurnId") == turn or digest(data.get("prompt", "")) == item["promptHash"],
                "Unexpected sent request")
    else:
        require(data.get("legacyEvidence", "").strip(), "Reconcile the exact legacy message")
    item["sent"] = turn
    if data.get("cursor"):
        item["cursor"] = data["cursor"]


def record(flow, setup, repo, reply):
    run = flow.run
    step, item = pending(flow, repo)
    if "ticket" in item and "sent" not in item:
        raise ValueError("Pending pre-upgrade turn. Read references/chats.md, reconcile with sent, "
                         "then record the same result. Do not resend.")
    verify_host(setup["targets"][repo], reply["thread"])
    turn = reply["turnId"]
    require(turn == item.get("sent") and turn not in run["turns"] and reply["stage"] == step
            and reply.get("threadId", reply["thread"]["id"]) == reply["thread"]["id"]
            and reply["turnStatus"] in ("completed", "failed", "interrupted"),
            "Expected the matching terminal host turn")
    status = reply["status"]
    require(status in ("done", "question", "blocked") and reply["evidence"].strip(), "Review the result first")
    pair = item.get("pair", run["models"].get(step, run["models"].get("default")))
    if status != "blocked":
        require(reply["turnStatus"] == "completed" and
                (reply["model"], reply["reasoningEffort"]) == (pair["model"], pair["thinking"]),
                "Model, reasoning or completion unverified. Reconcile before advancing.")
        verify_scope(flow, repo, step, item, reply)
        if status == "done":
            status = flow.accept(repo, step, item, reply)
    save_checks(run, repo, reply.get("checks", []))
    run["turns"].append(turn)
    history = run.setdefault("messages", [])
    history.append({"project": repo, "stage": step, "kind": item.get("kind", "stage"),
                    "answer": item.get("answer", False), "result": status, "turnId": turn,
                    "seconds": round(time.time() - item["started"], 2) if "started" in item else None,
                    "evidence": reply["evidence"]})
    for key in ("prior", "baseline", "reviewInput", "previouslyChecked", "promptHash", "before", "cursor"):
        item.pop(key, None)
    item.update(status=status, turnId=turn, evidence=reply["evidence"])
    deferred = run.get("deferred", {}).pop(repo, {})
    if deferred:
        flow.invalidate({(repo, s) for s in deferred}, " / ".join(set(deferred.values())))


def wait_args(flow, setup):
    targets = []
    for repo in flow.roots:
        for step in flow.order:
            item = flow.item(repo, step)
            if item.get("status") == "pending" and item.get("sent"):
                target = {"threadId": setup["targets"][repo]["thread"]}
                if item.get("cursor"):
                    target["afterCursor"] = item["cursor"]
                targets.append(target)
    return {"targets": targets, "timeoutMs": 120000}


def report(flow):
    run = flow.run
    progress = {repo: flow.progress(repo) for repo in flow.roots}
    step = next((s for s in flow.order if any(p["stage"] == s for p in progress.values())), None)
    blockers = {repo: [c for c in state["checks"] if c["result"] != "passed"]
                for repo, state in progress.items()}
    gates = {c["gate"] for checks in blockers.values() for c in checks}
    scope_complete = step is None and not flow.stale and not flow.changed and not run.get("uncertain")
    converged = scope_complete and run["through"] == "converge"
    messages = run.get("messages", [])
    stats = {"messages": len(messages), "corrections": sum(m["kind"] == "correction" for m in messages)}
    for repo, state in progress.items():
        recorded = [m for m in messages if m["project"] == repo]
        state["attempts"] = dict(Counter(m["stage"] for m in recorded))
        state["seconds"] = {s: round(sum(m["seconds"] or 0 for m in recorded if m["stage"] == s), 2)
                            for s in state["attempts"]}
        state["reopened"] = {h["step"]: h["reason"] for h in run.get("history", []) if h["project"] == repo}
        state["dependencySeconds"] = round(run.get("waiting", {}).get(repo, {}).get("seconds", 0))
        since = run.get("waiting", {}).get(repo, {}).get("since")
        if since:
            state["dependencySeconds"] += round(time.time() - since)
        seen = set()
        repeated = 0
        for message in recorded:
            key = (message["stage"], message["kind"])
            if not message["answer"] and key in seen:
                repeated += message["seconds"] or 0
            seen.add(key)
        state["repeatSeconds"] = round(repeated, 2)
    return {"id": run["id"], "projects": run["projects"], "through": run["through"], "models": run["models"],
            "stage": step, "next": progress, "scopeComplete": scope_complete, "converged": converged,
            "complete": (converged if run["through"] in CORE else scope_complete)
                        and not gates.intersection({"development", "acceptance"}),
            "blockers": blockers, "ciBlocked": "ci" in gates, "releaseBlocked": bool(gates),
            "dependencies": run["dependencies"], "invalidated": flow.invalidated, "stats": stats,
            "changed": [{**v, "source": label(n), "artifact": k} for (n, k), v in flow.changed.items()],
            "stale": {label(k): v for k, v in flow.stale.items()}}


def run_command(args, setup, folder):
    action, repo = args.action, getattr(args, "repo", None)
    require(re.fullmatch(r"[\w.-]{1,100}", args.run), "Use a short request ID without spaces")
    seed = setup.get("sessionKey", setup["targets"][PRODUCT]["challenge"])
    key = digest(json.dumps([setup["controller"], setup["map"], seed, args.run]))
    path = folder / f"delivery-{key}.json"
    require(not path.is_symlink(), "Linked delivery record")
    if action == "start":
        require(not path.exists(), "Request ID already used. Inspect status before resuming.")
        options = read_object()
        projects = options.pop("projects", None)
        require(isinstance(projects, list) and projects and len(set(projects)) == len(projects)
                and set(projects) <= setup["targets"].keys() - {PRODUCT}, "Choose initialized code projects")
        require(len(projects) == 1 or "dependencies" in options,
                "Review cross-project dependencies. Use an empty list for independent projects.")
        run = {"id": args.run, "projects": projects, "results": {}, "turns": [],
               "dependencies": [], "completed": {}, "features": {}}
        configure(run, options)
    else:
        require(path.is_file(), "No such run in this initialized chat")
        run = json.loads(path.read_text(encoding="utf-8"))
    if repo:
        require(repo in run["projects"], "Project outside this run")
    flow = Flow(run, setup)
    if action == "worker":
        # Read-only compatibility for messages already sent by 0.4.x.
        target = setup["targets"][repo]
        step, item = pending(flow, repo)
        require("assignment" not in item and item.get("ticket") == args.ticket
                and identity() == digest(target["thread"]) and str(Path.cwd().resolve()) == target["path"],
                "No matching pre-upgrade assignment in this chat and checkout")
        tasks = item.get("tasks", [])
        return {"project": repo, "language": setup["language"], "only": "speckit-" + step,
                "tasks": tasks, "inputs": flow.check_assignment(repo, step, tasks), "stopAfterStage": True}
    for project, root in flow.roots.items():
        if run.get("roots", {}).get(project, root) != root:
            run.setdefault("uncertain", {})[project] = "Changed worktree. Reconcile this project's evidence."
        if flow.order[0] == "specify" and flow.item(project, "specify").get("status") == "done":
            if not run.get("features", {}).get(project):
                run.setdefault("uncertain", {})[project] = "Confirm the existing feature with resume"
    if action == "status":
        return report(flow)
    if action == "wait":
        return wait_args(flow, setup)
    if action == "prepare":
        call, active = prepare(flow, setup, repo, args.stage, args.tasks, read_object())
        save(path, run)
        save(active_path(setup, repo), active)
        return call
    if action == "sent":
        attach(flow, setup, repo, read_object())
    if action == "cursor":
        _, item = pending(flow, repo)
        data = read_object()
        require(data["turnId"] == item.get("sent") and data["threadId"] == setup["targets"][repo]["thread"]
                and data.get("afterCursor") == item.get("cursor") and data["cursor"].strip(),
                "Wrong cursor or turn")
        item["cursor"] = data["cursor"]
    if action in ("sent", "cursor"):
        save(path, run)
        return wait_args(flow, setup)
    if action in ("unsent", "record"):
        step, item = pending(flow, repo)
        local = active_path(setup, repo)
        active = json.loads(local.read_text()) if local.exists() else {}
        data = read_object()
        if item.get("assignment") and not (action == "unsent" and not active):
            require(active.get("assignment") == item["assignment"] and active["stage"] == step
                    and active["worktree"] == flow.roots[repo] and active["project"] == repo
                    and active.get("featurePath") == run.get("features", {}).get(repo)
                    and active["kind"] == item["kind"] and active["scope"]["tasks"] == item.get("tasks", []),
                    "Assignment changed. Reconcile this turn.")
        if action == "unsent":
            verify_host(setup["targets"][repo], data["thread"])
            require(not item.get("sent") and data["lastTurnId"] == item.get("before")
                    and data["evidence"].strip(), "Confirm non-delivery first")
            if "prior" in item:
                run["results"][step][repo] = item["prior"]
            else:
                del run["results"][step][repo]
        else:
            record(flow, setup, repo, data)
    if action == "resume":
        recover(flow, setup, repo, read_object())
    if action == "impact":
        flow.impact(repo, read_object())
    if action == "checks":
        save_checks(run, repo, read_object()["checks"])
    if action == "update":
        old = run["dependencies"]
        configure(run, read_object())
        new = run["dependencies"]
        require(isinstance(new, list), "Expected a dependency list")
        for rule in old + new:
            if rule not in old or rule not in new:
                source, target = endpoints(rule)
                require(not flow.completed(target)
                        and not (target[1] == "implement" and run["completed"].get(target[0])),
                        f"Review the impact on {label(target)} before changing its dependencies")
                if "artifact" in rule and rule not in old and flow.completed(source):
                    require(rule["artifact"] in flow.item(*source).get("artifacts", {}),
                            f"Review {label(source)} to add this artifact")
                if rule not in old:
                    flow.invalidate({target}, "New prerequisite")
    if action == "reopen":
        seeds = {(repo, args.stage)}
        require(flow.item(repo, args.stage) or flow.completed((repo, args.stage)),
                "Revisit an issued stage or task only")
        require(flow.item(repo, args.stage).get("status") != "pending", "Reconcile this assignment first")
        require(args.stage != "implement" or not flow.completed((repo, args.stage)),
                "Name the affected task instead of reopening all verified work")
        require(args.reason.strip(), "Give a review reason")
        flow.invalidate(seeds, args.reason, propagate=bool(TASK.fullmatch(args.stage)))
    current = Flow(run, setup)
    current.invalidated = flow.invalidated
    for project in current.roots:
        state = current.progress(project)
        timing = run.setdefault("waiting", {}).setdefault(project, {"seconds": 0})
        if state.get("waiting") or state.get("blockedTasks"):
            timing.setdefault("since", time.time())
        elif "since" in timing:
            timing["seconds"] += time.time() - timing.pop("since")
    save(path, run)
    if action in ("unsent", "record") and item.get("assignment") and active:
        active.update(status="idle", featurePath=run.get("features", {}).get(repo))
        if active["featurePath"]:
            active["feature"] = Path(active["featurePath"]).name
        save(local, active)
    return report(current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("start", "status", "prepare", "sent", "wait", "cursor", "record", "unsent",
                 "resume", "impact", "checks", "reopen", "update"):
        command = commands.add_parser(name)
        command.add_argument("run")
        if name in ("prepare", "reopen"):
            command.add_argument("stage")
        if name not in ("start", "status", "wait", "update"):
            command.add_argument("repo")
        if name == "prepare":
            command.add_argument("--tasks", nargs="+")
        if name == "reopen":
            command.add_argument("--reason", required=True)
    legacy = commands.add_parser("worker", help="Read an outstanding 0.4.x assignment only")
    legacy.add_argument("run")
    legacy.add_argument("product", type=Path)
    legacy.add_argument("controller")
    legacy.add_argument("repo")
    legacy.add_argument("ticket")
    args = parser.parse_args()
    setup = (session(args.product.resolve(strict=True), controller=args.controller)
             if args.action == "worker" else session(Path.cwd().resolve()))
    folder = Path(setup["targets"][PRODUCT]["common"]) / "speckit-manager"
    # Short local transactions only. Never hold a lock during a Codex call or a wait.
    binding = folder / (setup["controller"] + ".json")
    with binding.open("rb") as lock:
        if sys.platform != "win32":
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        result = run_command(args, setup, folder)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Coordinator delivery — {exc}")
