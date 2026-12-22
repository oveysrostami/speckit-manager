#!/usr/bin/env python3
"""Install Spec Kit for a dedicated product repository and its code projects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parent
SKILLS = Path(".agents/skills")
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / SKILLS / "product-interview/scripts"))
from workspace import CONFIG, read_config, require as check, validate_workspace

__version__ = "0.1.0"
LOCAL = ("product-interview", "coordinator")
CORE = ("specify", "clarify", "plan", "tasks", "analyze", "implement", "converge")
EXTENSIONS = {"assess": ("intake", "research", "define", "shape", "decide"),
              "bug": ("assess", "fix", "test")}
METADATA = {Path(".specify/extensions.yml"), Path(".specify/extensions/.registry")}
# Only upgrade unedited copies distributed before constitution review was introduced.
PREVIOUS = {
    SKILLS / "coordinator/SKILL.md": "cdcf4c6ecf136888aaf5b43f18bed785a6e9645ee929e99e59ebe93af039c722",
    SKILLS / "coordinator/references/delivery.md": "9c035027c15d4ee370b13f6a24e803535345778533a112ee2e1bd06fdad9e49f",
}


def safe(root, rel):
    path = root
    for part in rel.parts:
        path /= part
        check(not path.is_symlink(), f"Refusing a linked install path {path}")
    return path


def files(root):
    for path in root.rglob("*"):
        check(not path.is_symlink(), f"Refusing a linked install path {path}")
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
            yield path


def specify(cwd, *args):
    # uv tool install exposes only the manager executable on PATH. The pinned
    # Specify dependency lives alongside the environment's Python interpreter.
    sibling = Path(sys.executable).with_name("specify.exe" if os.name == "nt" else "specify")
    executable = str(sibling) if sibling.is_file() else shutil.which("specify")
    check(executable, "Specify CLI is missing. Install the packaged manager or run "
          "'uv tool install specify-cli==1.4.8' and add its bin directory to PATH.")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPECIFY_")}
    result = subprocess.run([executable, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    check(result.returncode == 0, f"Specify failed in staging. {result.stdout[-1400:]}")


def has_skill(root, name):
    return safe(root, SKILLS / f"speckit-{name}/SKILL.md").is_file()


def prepare(root, staging, is_product):
    """Run Specify only in isolation. Never re-initialize an existing installation."""
    ext = "assess" if is_product else "bug"
    skills = [f"{ext}-{x}" for x in EXTENSIONS[ext]]
    existing = safe(root, Path(".specify")).exists()
    if not existing:
        check(not any((root / SKILLS).glob("speckit-*")), f"Partial Spec Kit install at {root}")
        specify(staging, "init", "--here", "--integration", "codex",
                "--extension", ext, "--non-interactive")
    else:
        check(all(has_skill(root, x) for x in CORE),
              f"Missing Codex skills in {root}. Restore the project's Spec Kit integration first.")
        present = [has_skill(root, name) for name in skills]
        if not all(present):
            check(not any(present) and not safe(root, Path(".specify/extensions") / ext).exists(),
                  f"Partial {ext} extension in {root}. Repair it before installing.")
            # Stage installer configuration only. No specs, interviews, code or secrets.
            for rel in (".specify/init-options.json", ".specify/integration.json",
                        ".specify/integrations/codex.manifest.json",
                        ".specify/integrations/speckit.manifest.json",
                        ".specify/extensions/.registry", ".specify/extensions.yml"):
                src = safe(root, Path(rel))
                if src.is_file():
                    (staging / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, staging / rel)
            check((staging / ".specify/integration.json").is_file(),
                  f"No Spec Kit integration metadata in {root}")
            specify(staging, "extension", "add", ext)
    for name in (*CORE, *skills):
        check(has_skill(staging, name) or has_skill(root, name), f"Missing speckit-{name}")
    for path in files(staging):
        rel = path.relative_to(staging)
        if existing and rel not in METADATA and not (
            rel.as_posix().startswith((".specify/extensions/", ".agents/skills/speckit-"))):
            continue
        yield rel, path.read_bytes(), path.stat().st_mode & 0o777
    if is_product:
        for skill in LOCAL:
            for path in files(SOURCE / SKILLS / skill):
                yield path.relative_to(SOURCE), path.read_bytes(), 0o644


def plan_config(product, projects):
    target = safe(product, CONFIG)
    old = target.read_bytes() if target.exists() else None
    config = read_config(product) if old is not None else {"product": {"path": "."}, "projects": {}}
    bound = validate_workspace(product, config)
    for root in projects:
        if root in bound.values():
            continue
        check(root.name not in config["projects"], f"Project name already bound. Review {target}")
        config["projects"][root.name] = {"path": os.path.relpath(root, product), "role": root.name}
    if old is not None and len(bound) == len(config["projects"]):
        return []
    validate_workspace(product, config)
    data = (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()
    return [(target, old, data, 0o644)]


def plan(product, projects, tmp):
    changes = plan_config(product, projects)
    for root in projects:
        for skill in LOCAL:
            path = safe(root, SKILLS / skill / "SKILL.md")
            check(not path.exists(), f"Manager skills belong in the product repo. Review {path} before migration.")
    for index, root in enumerate((product, *projects)):
        stage = tmp / str(index)
        stage.mkdir()
        for rel, data, mode in prepare(root, stage, is_product=root == product):
            target = safe(root, rel)
            old = target.read_bytes() if target.exists() else None
            if old == data:
                continue
            if old is not None:
                check(rel in METADATA or PREVIOUS.get(rel) == hashlib.sha256(old).hexdigest(),
                      f"Conflict at {target}. Existing files preserved.")
                mode = target.stat().st_mode & 0o777
            changes.append((target, old, data, mode))
    return changes


def write(changes):
    # Preflight all repos first. Restore changed files if a local write fails.
    saved = []
    try:
        for path, old, data, mode in changes:
            path.parent.mkdir(parents=True, exist_ok=True)
            if old is not None:
                check(not path.is_symlink() and path.read_bytes() == old, f"Changed during install {path}")
                saved.append((path, old))
                path.write_bytes(data)
            else:
                with path.open("xb") as stream:
                    saved.append((path, None))
                    stream.write(data)
                path.chmod(mode)
    except (OSError, ValueError, KeyboardInterrupt):
        for path, previous in reversed(saved):
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(previous)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--version", action="version", version=f"speckit-manager {__version__}")
    parser.add_argument("--product", required=True, action="append", metavar="REPO",
                        help="Root of one dedicated Git repository for product documents")
    parser.add_argument("projects", nargs="*", type=Path,
                        help="Separate code project directories. Omit for product discovery only.")
    parser.add_argument("--apply", action="store_true", help="Write changes after checking every project")
    args = parser.parse_args()
    check(len(args.product) == 1 and args.product[0].strip(), "Specify exactly one --product repository")
    product = Path(args.product[0]).resolve(strict=True)
    check(product.is_dir() and product.name, "Use an existing product repository")
    projects = [p.resolve(strict=True) for p in args.projects]
    check(all(p.is_dir() and p.name for p in projects), "Use existing project directories")
    check(len({p.name for p in projects}) == len(projects), "Give project directories distinct names")
    with tempfile.TemporaryDirectory(prefix="skm-") as tmp:
        changes = plan(product, projects, Path(tmp))
    print(f"Product repository: {product}")
    for path, old, _, _ in changes:
        print("+" if old is None else "~", path)
    if args.apply:
        write(changes)
        print(f"Applied {len(changes)} file changes.")
        print("Next: open the product repo in Codex and run $coordinator init to review constitutions.")
    else:
        print(f"Preview only. {len(changes)} file changes. Add --apply to install.")


def cli():
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as exc:
        sys.exit(f"Install stopped — {exc}")


if __name__ == "__main__":
    cli()
