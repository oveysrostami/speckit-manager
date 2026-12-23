"""Per-Codex-thread setup. The Coordinator skill owns all native Codex operations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "product-interview/scripts"))
from workspace import git_paths, read_config, require, validate_workspace

PRODUCT = "@product"
INIT = "Run $coordinator init in this chat."
CORE = ("specify", "clarify", "plan", "tasks", "analyze", "implement", "converge")
EXTENSIONS = {"assess": ("intake", "research", "define", "shape", "decide"),
              "bug": ("assess", "fix", "test")}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def identity():
    thread = os.environ.get("CODEX_THREAD_ID", "").strip()
    require(thread, "No Codex thread identity. Open a supported Codex chat. " + INIT)
    return digest(thread)


def git(root, *args, optional=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(["git", *args], cwd=root, env=env, text=True, capture_output=True,
                            timeout=30, stdin=subprocess.DEVNULL)
    if result.returncode:
        require(optional, f"Could not run git {args[0]} in {root}")
        return ""
    return result.stdout.rstrip("\n")


def branches(root):
    """Show local branches and the live heads of each named remote, without fetching."""
    local = git(root, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/")
    refs = dict(line.split(" ", 1) for line in local.splitlines())
    failed = []
    for remote in git(root, "remote").splitlines():
        try:
            heads = git(root, "ls-remote", "--heads", "--", remote)
        except (ValueError, subprocess.TimeoutExpired):
            failed.append(remote)
            continue
        for line in heads.splitlines():
            oid, ref = line.split("\t", 1)
            refs[f"refs/remotes/{remote}/{ref.removeprefix('refs/heads/')}"] = oid
    return {"branches": refs, "unavailable_remotes": failed}


def active_branch(root):
    if not root.is_dir():
        return {"unavailable": True}
    return {"branch": git(root, "symbolic-ref", "-q", "--short", "HEAD", optional=True) or None,
            "head": git(root, "rev-parse", "--verify", "HEAD", optional=True) or None}


def worktrees(root):
    return [str(Path(part[9:]).resolve())
            for part in git(root, "worktree", "list", "--porcelain", "-z").split("\0")
            if part.startswith("worktree ")]


def probe(root, challenge):
    require(root.is_dir() and os.access(root, os.R_OK | os.W_OK | os.X_OK),
            f"Checkout not accessible: {root}")
    top, common = git_paths(root)
    return {"challenge": challenge, "chat": identity(), "path": str(root),
            "common": str(common) if common else None,
            "head": git(root, "rev-parse", "--verify", "HEAD", optional=True) if top else None}


def context(product, controller):
    require(re.fullmatch("[0-9a-f]{64}", controller), "Invalid chat key")
    config = read_config(product)
    projects = validate_workspace(product, config)
    roots = {PRODUCT: product, **projects}
    _, common = git_paths(product)
    folder = common / "speckit-manager"
    path = folder / (controller + ".json")
    require(not folder.is_symlink() and not path.is_symlink(), "Linked session storage")
    key = digest(json.dumps([config, {k: str(v) for k, v in roots.items()}], sort_keys=True))
    return roots, key, path


def save(path, data):
    path.parent.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        pending = Path(tmp) / path.name
        pending.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        pending.chmod(0o600)
        os.replace(pending, path)


def load(path, key, ready):
    require(path.is_file(), INIT)
    data = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(data, dict) and data.get("controller") == path.stem
            and data.get("map") == key and data.get("language")
            and isinstance(data.get("targets"), dict) and data.get("ready") is ready,
            "Setup incomplete or changed. " + INIT)
    return data


def checkout(source, entry, starting):
    root = Path(entry["path"]).resolve(strict=True)
    require(str(root) == entry["path"], "Checkout moved. " + INIT)
    top, common = git_paths(source)
    require(entry["common"] == (str(common) if common else None),
            "Wrong Git repository. " + INIT)
    if entry["mode"] == "current":
        require(root == source, "Expected the existing checkout")
        if starting and "active" in entry:
            require(active_branch(root)["branch"] == entry["active"]["branch"],
                    "Active branch changed. Ask again before binding.")
    else:
        target_top, target_common = git_paths(root)
        require(entry["mode"] == "worktree" and common == target_common and top and target_top
                and top != target_top and str(target_top) in worktrees(source)
                and str(target_top) not in entry["previous"]
                and root.relative_to(target_top) == source.relative_to(top),
                "Expected a new worktree of the selected repository")
        if starting:
            require(git(root, "rev-parse", "HEAD") == entry["commit"], "Wrong starting commit")
    require(root.is_dir() and os.access(root, os.R_OK | os.W_OK | os.X_OK),
            f"Lost access to {root}. " + INIT)
    return root


def installed(root, product):
    ext = "assess" if product else "bug"
    names = [*CORE, *(f"{ext}-{step}" for step in EXTENSIONS[ext])]
    for directory in (root / ".specify", root / ".agents", root / ".agents/skills"):
        require(directory.is_dir() and not directory.is_symlink(),
                f"Missing or linked {directory}. Check --setup-session before finishing init.")
    if product:
        require(not (root / ".specify/assessments").is_symlink(), "Linked assessments directory")
    for name in names:
        skill = root / ".agents/skills" / ("speckit-" + name) / "SKILL.md"
        require(skill.is_file() and not skill.is_symlink() and not skill.parent.is_symlink(),
                f"Missing or linked {skill}. Check --setup-session before finishing init.")


def validated(roots, data, controller, *, setup=False):
    targets = data["targets"]
    require(set(targets) == set(roots), "Select every repository. " + INIT)
    seen = set()
    for name, source in roots.items():
        entry = targets[name]
        require(entry.get("thread") and entry.get("path"), f"Missing chat check for {name}. " + INIT)
        thread = entry["thread"]
        chat = controller if thread == "@self" else digest(thread)
        require(chat not in seen and (chat != controller or
                (name == PRODUCT and entry["mode"] == "current" and thread == "@self")),
                "Use one distinct manager chat per repository")
        seen.add(chat)
        root = checkout(source, entry, starting=not data["ready"] and
                        data.get("repairing", name) == name and not entry.get("retained"))
        if not setup:
            installed(root, name == PRODUCT)
    if any(item["mode"] == "worktree" for item in targets.values()):
        validate_workspace(Path(targets[PRODUCT]["path"]), {"projects": {
            k: {"path": v["path"]} for k, v in targets.items() if k != PRODUCT}})
    return data


def session(product, *, setup=False, controller=None):
    controller = controller or identity()
    roots, key, path = context(product, controller)
    return validated(roots, load(path, key, ready=not setup), controller, setup=setup)


def verify_host(entry, thread):
    """Compare observed Codex metadata with the binding, without messaging the manager."""
    require(thread["id"] == entry["thread"] and thread["hostId"] == "local"
            and Path(thread["cwd"]).is_absolute() and str(Path(thread["cwd"]).resolve()) == entry["path"],
            "Wrong chat, host or worktree. Check this binding.")
    require(not any(thread.get(k) for k in ("archived", "isArchived", "deleted", "isDeleted"))
            and thread.get("status", {}).get("type") not in ("archived", "deleted", "unavailable"),
            "Manager unavailable. Repair only this binding.")


def active_roots(product):
    targets = session(product)["targets"]
    return (Path(targets[PRODUCT]["path"]),
            {k: Path(v["path"]) for k, v in targets.items() if k != PRODUCT})


def select(source, args):
    if args.current:
        require(not args.commit, "A current checkout has no starting revision")
        require(source.is_dir(), f"Missing checkout: {source}")
        return {"mode": "current", "active": active_branch(source)}
    refs = branches(source)["branches"]
    require(args.commit and refs.get(args.branch) == args.commit, "Unknown or moved branch. List again.")
    return {"mode": "worktree", "branch": args.branch, "commit": args.commit}


def next_step(roots, targets):
    if set(targets) != set(roots):
        return "select"
    if any("action" not in entry for entry in targets.values()):
        return "plan"
    return "bind" if any("thread" not in entry for entry in targets.values()) else "finish"


def ensure_commit(root, entry):
    """Make a live remote revision available without moving any local refs."""
    base, ref = entry["commit"], entry["branch"]
    if git(root, "rev-parse", "--verify", base + "^{commit}", optional=True):
        return
    require(ref.startswith("refs/remotes/"), "Selected commit is unavailable")
    remote, branch = ref.removeprefix("refs/remotes/").split("/", 1)
    git(root, "fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
        "--refmap=", "--", remote, "refs/heads/" + branch)
    require(git(root, "rev-parse", "--verify", base + "^{commit}", optional=True) == base,
            "Selected commit is unavailable. List branches again.")


def plan_managers(roots, targets, choices):
    """Only issue probes and native call parameters once every selection is explicit."""
    require(next_step(roots, targets) == "plan", "Select every checkout before planning chats")
    missing = {k for k, v in targets.items() if "action" not in v}
    require(isinstance(choices, dict) and set(choices) == missing,
            f"Choose create or existing for each unplanned repository: {sorted(missing)}")
    used = {v.get("source") for v in targets.values()} | {v.get("thread") for v in targets.values()}
    for name in sorted(missing):
        root, entry, choice = roots[name], targets[name], choices[name]
        new = entry["mode"] == "worktree" and not entry.get("retained")
        if entry.get("retained"):
            root = Path(entry["path"])
        require(isinstance(choice, dict), f"Missing chat choice for {name}")
        if new:
            require(branches(root)["branches"].get(entry["branch"]) == entry["commit"],
                    f"Branch moved for {name}. Ask for its base again.")
            entry["previous"] = worktrees(root)
        elif not entry.get("retained"):
            require(active_branch(root)["branch"] == entry["active"]["branch"],
                    f"Active branch changed for {name}. Ask again.")
        if set(choice) == {"create"}:
            project = choice["create"]
            require(isinstance(project, str) and project.strip(), "Expected a verified Codex project ID")
            environment = {"type": "local"}
            if new:
                branch = entry["branch"].split("/", 2)[2]
                # Live remote heads can be missing or out of date in this clone.
                if git(root, "rev-parse", "--verify", "--end-of-options",
                       branch + "^{commit}", optional=True) != entry["commit"]:
                    ensure_commit(root, entry)
                    branch = entry["commit"]
                environment = {"type": "worktree", "startingState": {
                    "type": "branch", "branchName": branch, "onMissing": "error"}}
            entry.update(action="create_thread", target={
                "type": "project", "projectId": project, "environment": environment})
        else:
            source = choice.get("existing")
            require(isinstance(source, str) and source.strip() and source not in used,
                    "Supply a distinct existing chat for each repository")
            used.add(source)
            if source == "@self":
                require(name == PRODUCT and not new and set(choice) == {"existing"},
                        "Only the current product checkout can use @self")
            else:
                require(set(choice) == {"existing", "cwd"}
                        and (digest(source) != identity() or (new and name == PRODUCT)),
                        "Supply the source chat ID and its verified directory")
                cwd = Path(choice["cwd"])
                require(cwd.is_absolute(), "Expected an absolute source chat directory")
                cwd = cwd.resolve(strict=True)
                if new:
                    top, common = git_paths(root)
                    parent_top, parent_common = git_paths(cwd)
                    require(top and parent_top and common == parent_common
                            and cwd.relative_to(parent_top) == root.relative_to(top),
                            f"Wrong source chat repository for {name}")
                    entry["source_head"] = active_branch(cwd)["head"]
                else:
                    require(cwd == root, f"Wrong source chat directory for {name}")
            entry.update(action="fork_thread" if new else "reuse", source=source)
        entry["challenge"] = secrets.token_hex(16)


def prepare_fork(source, entry, args):
    """Check the native child. Only its clean detached checkout may change base."""
    require(entry["action"] == "fork_thread" and "thread" not in entry, "Expected an unbound fork")
    require(args.thread.strip() and args.thread not in (entry["source"], "@self")
            and digest(args.thread) != identity(), "Expected the new child chat")
    require(args.cwd.is_absolute(), "Expected the fork's absolute directory")
    root = args.cwd.resolve(strict=True)
    _, common = git_paths(source)
    checkout(source, {**entry, "path": str(root), "common": str(common)}, starting=False)
    require(entry.get("child", args.thread) == args.thread and entry.get("child_path", str(root)) == str(root),
            "A different fork is already pending")
    base, ref = entry["commit"], entry["branch"]
    head = git(root, "rev-parse", "HEAD")
    if head != base:
        require(head == entry["source_head"] and not git(root, "branch", "--show-current"),
                "Unexpected fork revision or attached branch. Leave it untouched.")
        require(not git(root, "status", "--porcelain", "--untracked-files=all"),
                "Fork contains changes. Leave it untouched.")
        require(branches(source)["branches"].get(ref) == base, "Selected branch changed. List again.")
        ensure_commit(root, entry)
        git(root, "switch", "--detach", "--no-overwrite-ignore", base)
    require(git(root, "rev-parse", "HEAD") == base, "Fork does not match the selected base")
    entry.update(child=args.thread, child_path=str(root))


def bind(source, entry, args):
    require("thread" not in entry, "Already bound. Select again before changing a manager.")
    if entry["action"] == "reuse":
        require(args.thread == entry["source"], "Expected the supplied manager chat")
    if entry["action"] == "fork_thread":
        require(args.thread == entry.get("child"), "Verify the forked chat first")
    if args.thread == "@self":
        require(args.name == PRODUCT and entry["mode"] == "current" and entry["action"] == "reuse",
                "Only an explicitly selected current product manager can use @self")
        reply = probe(Path.cwd(), entry["challenge"])
    else:
        require(args.thread.strip() and digest(args.thread) != identity(), "Choose a separate manager chat")
        reply = json.load(sys.stdin)
        require(isinstance(reply, dict) and reply.get("chat") == digest(args.thread), "Wrong chat reply")
    require(reply.get("challenge") == entry["challenge"], "Stale chat reply")
    require(isinstance(reply.get("path"), str) and Path(reply["path"]).is_absolute(),
            "Expected the manager chat's absolute checkout path")
    require(reply["path"] == entry.get("child_path", reply["path"]), "Wrong fork checkout")
    require(reply == {**probe(Path(reply["path"]), entry["challenge"]), "chat": reply["chat"]},
            "Chat access or checkout changed. Probe again.")
    entry.update(thread=args.thread, path=reply["path"], common=reply["common"])
    if entry.get("retained"):
        require(entry["path"] == entry["retained"], "Keep the verified worktree")
    checkout(source, entry, starting=not entry.get("retained"))


def run(args):
    product = Path.cwd().resolve()
    if args.action == "probe":
        return probe(product, args.challenge)
    if args.action == "worker":
        data = session(args.product.resolve(strict=True), controller=args.controller)
        for name, entry in data["targets"].items():
            if (entry["challenge"] == args.challenge and digest(entry["thread"]) == identity()
                    and entry["path"] == str(product)):
                return {"name": name, "language": data["language"], "path": str(product)}
        raise ValueError("This worker chat is not initialized for this checkout. " + INIT)
    controller = identity()
    if args.action == "check":
        data = session(product)
        return {"language": data["language"], "targets": {
            name: {k: entry[k] for k in ("thread", "path", "role", "mode") if k in entry}
            for name, entry in data["targets"].items()}}
    roots, key, path = context(product, controller)
    if args.action == "begin":
        require(args.language.strip(), "Ask for the conversation language")
        data = {"controller": controller, "map": key, "ready": False,
                "language": args.language.strip(), "targets": {}}
        save(path, data)
        return {"controller": controller, "next": "select",
                "repositories": {k: {"path": str(v), **active_branch(v)} for k, v in roots.items()}}
    if args.action == "repair":
        data = load(path, key, ready=True)
        require(args.name in roots, "Unknown repository")
        data.setdefault("sessionKey", data["targets"][PRODUCT]["challenge"])
        data.update(ready=False, repairing=args.name)
        entry = data["targets"][args.name]
        if args.reselect:
            del data["targets"][args.name]
        else:
            checkout(roots[args.name], entry, starting=False)
            entry["retained"] = entry["path"]
            for field in ("action", "thread", "source", "child", "child_path", "challenge", "target"):
                entry.pop(field, None)
        save(path, data)
        return {"next": next_step(roots, data["targets"]), "repairing": args.name}
    data = load(path, key, ready=False)
    targets = data["targets"]
    if args.action == "pending":
        return {**data, "next": next_step(roots, targets)}
    if args.action == "plan":
        plan_managers(roots, targets, json.load(sys.stdin))
        save(path, data)
        return data
    if args.action == "finish":
        require(next_step(roots, targets) == "finish", "Complete checkout and chat selection first")
        validated(roots, data, controller)
        data.pop("repairing", None)
        config = read_config(product)
        for name, entry in targets.items():
            entry["role"] = ("product" if name == PRODUCT else
                             config["projects"][name].get("role", name))
        data["ready"] = True
    else:
        require(args.name in roots, "Choose a configured repository")
        require(data.get("repairing", args.name) == args.name, "Repair only the selected binding")
        source = roots[args.name]
        if args.action == "branches":
            return branches(source)
        if args.action == "select":
            data["targets"][args.name] = select(source, args)
        else:
            require(next_step(roots, targets) == "bind", "Select all checkouts and plan the managers first")
            if args.action == "prepare-fork":
                prepare_fork(source, targets[args.name], args)
            else:
                bind(source, targets[args.name], args)
    save(path, data)
    return data if data["ready"] else data["targets"][args.name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("begin").add_argument("--language", required=True)
    repair = commands.add_parser("repair")
    repair.add_argument("name")
    repair.add_argument("--reselect", action="store_true")
    for name in ("pending", "plan", "finish", "check"):
        commands.add_parser(name)
    commands.add_parser("probe").add_argument("challenge")
    worker = commands.add_parser("worker")
    worker.add_argument("product", type=Path)
    worker.add_argument("controller")
    worker.add_argument("challenge")
    commands.add_parser("branches").add_argument("name")
    choice = commands.add_parser("select")
    choice.add_argument("name")
    mode = choice.add_mutually_exclusive_group(required=True)
    mode.add_argument("--current", action="store_true")
    mode.add_argument("--branch")
    choice.add_argument("--commit")
    fork = commands.add_parser("prepare-fork")
    fork.add_argument("name")
    fork.add_argument("--thread", required=True)
    fork.add_argument("--cwd", type=Path, required=True)
    manager = commands.add_parser("bind")
    manager.add_argument("name")
    manager.add_argument("--thread", required=True)
    result = run(parser.parse_args())
    # Worktree inventories are only needed for internal validation.
    if "targets" in result:
        for entry in result["targets"].values():
            entry.pop("previous", None)
    result.pop("previous", None)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Coordinator — {exc}")
