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
        root = checkout(source, entry, starting=not data["ready"])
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


def active_roots(product):
    targets = session(product)["targets"]
    return (Path(targets[PRODUCT]["path"]),
            {k: Path(v["path"]) for k, v in targets.items() if k != PRODUCT})


def select(source, args):
    entry = {"mode": "current", "challenge": secrets.token_hex(16)}
    if args.current:
        require(not args.commit, "A current checkout has no starting revision")
        return entry
    refs = branches(source)["branches"]
    require(args.commit and refs.get(args.branch) == args.commit, "Unknown or moved branch. List again.")
    entry.update(mode="worktree", branch=args.branch, commit=args.commit, previous=worktrees(source))
    return entry


def bind(source, entry, args):
    require("thread" not in entry, "Already bound. Select again before changing a manager.")
    if args.thread == "@self":
        require(args.name == PRODUCT and entry["mode"] == "current", "Only the current product can use @self")
        reply = probe(Path.cwd(), entry["challenge"])
    else:
        require(args.thread.strip() and digest(args.thread) != identity(), "Choose a separate manager chat")
        reply = json.load(sys.stdin)
        require(isinstance(reply, dict) and reply.get("chat") == digest(args.thread), "Wrong chat reply")
    require(reply.get("challenge") == entry["challenge"], "Stale chat reply")
    require(isinstance(reply.get("path"), str) and Path(reply["path"]).is_absolute(),
            "Expected the manager chat's absolute checkout path")
    require(reply == {**probe(Path(reply["path"]), entry["challenge"]), "chat": reply["chat"]},
            "Chat access or checkout changed. Probe again.")
    entry.update(thread=args.thread, path=reply["path"], common=reply["common"])
    checkout(source, entry, starting=True)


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
        return session(product)
    roots, key, path = context(product, controller)
    if args.action == "begin":
        require(args.language.strip(), "Ask for the conversation language")
        data = {"controller": controller, "map": key, "ready": False,
                "language": args.language.strip(), "targets": {}}
        save(path, data)
        return {"controller": controller, "repositories": {k: str(v) for k, v in roots.items()}}
    data = load(path, key, ready=False)
    if args.action == "pending":
        return data
    if args.action == "finish":
        validated(roots, data, controller)
        data["ready"] = True
    else:
        require(args.name in roots, "Choose a configured repository")
        source = roots[args.name]
        if args.action == "branches":
            return branches(source)
        if args.action == "select":
            data["targets"][args.name] = select(source, args)
        elif args.action == "bind":
            require(args.name in data["targets"], "Select the checkout first")
            bind(source, data["targets"][args.name], args)
    save(path, data)
    return data if data["ready"] else data["targets"][args.name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("begin").add_argument("--language", required=True)
    for name in ("pending", "finish", "check"):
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
