"""Inspect code projects and bind a Spec Kit constitution edit to its exact review."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "product-interview/scripts"))
from workspace import read_config, require, validate_workspace

DOCUMENT = Path(".specify/memory/constitution.md")
SKILL = Path(".agents/skills/speckit-constitution/SKILL.md")
TEMPLATE = Path(".specify/templates/constitution-template.md")
HOOKS = Path(".specify/extensions.yml")
HINTS = ("readme", "agents.md", "contributing", "docs", "_doc", ".github", ".gitlab-ci.",
         "makefile", "justfile", "package.json", "composer.json", "pyproject.toml",
         "cargo.toml", "go.mod", "build.gradle", "pom.xml")


def local(root, rel):
    require(rel.parts and not rel.is_absolute() and ".." not in rel.parts,
            f"Expected a repository-relative path: {rel}")
    path = root
    for part in rel.parts:
        path /= part
        require(not path.is_symlink(), f"Refusing a linked path: {path}")
    return path


def read(path):
    return path.read_bytes() if path.exists() else None


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def inspect(root):
    require(root.is_dir(), "Checkout unavailable")
    require(local(root, Path(".specify")).is_dir(), "Spec Kit missing")
    doc = read(local(root, DOCUMENT))
    state = "missing" if doc is None else "existing"
    if doc is not None:
        marker = read(local(root, DOCUMENT.with_name(".constitution-template.json")))
        metadata = json.loads(marker) if marker else {}
        require(isinstance(metadata, dict), "Invalid constitution template metadata")
        if metadata.get("sha256") == digest(doc):
            state = "scaffold"
    hints = sorted(p.name for p in root.iterdir()
                   if not p.is_symlink() and p.name.lower().startswith(HINTS))
    return {"constitution": state, "skill_available": local(root, SKILL).is_file(),
            "evidence_hints": hints}


def review(product, name, root, evidence, draft):
    require(root.is_dir() and local(root, Path(".specify")).is_dir(), f"Missing Spec Kit in {root}")
    require(local(root, SKILL).is_file(), f"Missing {SKILL} in {root}")
    before = read(local(root, DOCUMENT))
    files = {str(path): digest(read(local(root, path))) for path in (SKILL, TEMPLATE, HOOKS)}
    for rel in evidence:
        files[str(rel)] = digest(local(root, rel).read_bytes())
    binding = [str(product), name, str(root), digest(before), digest(draft), files]
    return before, digest(json.dumps(binding, sort_keys=True).encode())


def replace(root, before, draft, verify):
    target = local(root, DOCUMENT)
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        temp = Path(directory) / DOCUMENT.name
        temp.write_bytes(draft)
        temp.chmod(target.stat().st_mode & 0o777 if before is not None else 0o644)
        verify()
        os.replace(temp, target)
    require(target.read_bytes() == draft, "Could not verify the written constitution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    for action in ("preview", "apply"):
        command = commands.add_parser(action, help="Read the complete proposed Markdown from stdin")
        command.add_argument("project")
        command.add_argument("--evidence", type=Path, action="append", default=[])
        if action == "apply":
            command.add_argument("--approved", required=True, help="Exact fingerprint approved in chat")
    args = parser.parse_args()
    product = Path.cwd().resolve()
    projects = validate_workspace(product, read_config(product))
    if args.action == "inspect":
        results = {}
        for name, root in projects.items():
            try:
                status = inspect(root)
            except (OSError, ValueError) as exc:
                status = {"blocked": str(exc)}
            results[name] = {"root": str(root), **status}
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    require(args.project in projects, "Choose a configured code project")
    root = projects[args.project]
    draft = sys.stdin.buffer.read()
    text = draft.decode("utf-8")
    require(re.search(r"(?m)^# \S", text) and not re.search(
        r"\[(?:PROJECT_NAME|CONSTITUTION_VERSION|GOVERNANCE_RULES|PRINCIPLE_\d+_NAME)\]", text),
        "Expected a completed constitution, not a template")
    before, fingerprint = review(product, args.project, root, args.evidence, draft)
    if before == draft:
        print("Unchanged", root / DOCUMENT)
        return
    if args.action == "preview":
        print("Review fingerprint", fingerprint)
        print("Target", root / DOCUMENT)
        print("\n".join(difflib.unified_diff(
            (before or b"").decode("utf-8").splitlines(), text.splitlines(),
            fromfile="current", tofile="proposed", lineterm="")))
        return

    def verify():
        current = validate_workspace(product, read_config(product))
        require(current.get(args.project) == root and
                review(product, args.project, root, args.evidence, draft)[1] == args.approved,
                "Project or review inputs changed. Review again.")

    require(fingerprint == args.approved, "Review mismatch. Review again.")
    replace(root, before, draft, verify)
    print("Verified", root / DOCUMENT, digest(draft))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"Constitution — {exc}")
