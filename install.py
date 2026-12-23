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
sys.path.insert(0, str(SOURCE / SKILLS / "coordinator/scripts"))
from chat_setup import CORE, EXTENSIONS, PRODUCT, session
from workspace import CONFIG, read_config, require as check, validate_workspace

__version__ = "0.5.0"
LOCAL = ("product-interview", "coordinator", "coordinator-constitution", "cordinator-constituation")
METADATA = {Path(".specify/extensions.yml"), Path(".specify/extensions/.registry")}
# Allow upgrades of exact distributed files only, keeping local edits intact.
PREVIOUS = {
    SKILLS / "coordinator/references/dependencies.md": {
        "468058c5c021aa4a0a9b744a87f21cc10ddb1e01a0d80493fcca0deae6a723b5",
    },
    SKILLS / "coordinator/scripts/dependencies.py": {
        "50cdcee992319cb3bb3102f978f514e6235d49efd45ae06d2e6a23b3bb0fcd2b",
        "25a43db8a4186286b9bfc99dac3d663283f31500b9b52c22586ea034714d18c0",
    },
    SKILLS / "coordinator/scripts/dispatch.py": {
        "d063f4e7587f5893cf3ab7fb7ef4b4add2978fde96006f1d6255898ae2850cee",
        "d30d8607391085d0e37b678604c00507d087842ff002c4b470f2dd83ffb0ef35",
    },
    SKILLS / "coordinator/SKILL.md": {
        "68c1fee26c13f8fb980a651dbaab8f6fcc8d88738ca511ea9cd286eefa1db4ea",
        "695a01c50134de3a69bde9bf73868015b61bcb791e287d121081c876a2a79d24",
        "3ec803e91e1444ce9e9b99ff163f65e75613509d75035628a274c6d41c80af46",
        "de70eaca8ebe08a172de344e4874ee92b5ce95b24943827864626733da80f1fa",
        "a4ca71de4c6bdf8dcb45d96f10e3c281046a950e10406d85f58326ec3f7a0716",
        "cdcf4c6ecf136888aaf5b43f18bed785a6e9645ee929e99e59ebe93af039c722",
    },
    SKILLS / "coordinator/references/bug.md": {
        "a89b62a82c33321929cdbbd4afbc2ed139f4cfc9407f27302157ab8b3b1f49f3",
        "caca342f093b5c650d5779c9b9f33b08a55f6bc2fc020a556ef77fd16f929b46",
    },
    SKILLS / "coordinator/references/chats.md": {
        "767444887f9f5b46591b53c5a7b0fe467b1871f1905965bb0a4b83499ad965c2",
        "37e389415c6bc6d29745c47587d8ea7a51e3e67a177b954bfdbd993fee2ebec9",
        "57683d22db47d748c9814267f45e045189c7b5a0eeda2d416338517e8ae46188",
        "e81c54ed9cde8b00313e35504092c13b6334e02d604c082375cf1d14b98ed027",
    },
    SKILLS / "coordinator/references/delivery.md": {
        "85d695c9ce8b5db98539f9c1defe9cf5b2644bf05916371b3ab0c1182cc49eab",
        "d65dab7b620e3d5190fe3344f891497d2228227c1660335fbfd3f06a4bcc6fac",
        "0bd949d35471055b242c98909f9d914c5685dc4a9eb604a07076c6250134afc9",
        "a54aa238bb671a141a12970dda139316e82f8a78b7dd0f0129dd4145b6192e89",
        "9c035027c15d4ee370b13f6a24e803535345778533a112ee2e1bd06fdad9e49f",
    },
    SKILLS / "coordinator/references/init.md": {
        "9dbabdce90281964b0b182fcaa03a30bceffa60c53d02663e73471d060923a69",
        "89800850a6dcd3d6b1f6a70a62d4a7bf82172cd2c5691a6deb3e5c69e229928d",
        "89fa432e5b87632926f1803de4efac0da7bda5567831aa234bfbf4bf31882dbb",
    },
    SKILLS / "coordinator/scripts/chat_setup.py": {
        "11be89235383f80debe060d452f8a6478a49d622e17b3e8aaafbea8d50a95d3c",
        "decd8aa1e4ae9941a33887349ccf3fe3ad87369d1c05cb10c9ebbc1594c354fe",
    },
    SKILLS / "coordinator/scripts/constitution.py": {
        "3f4aeeeac1adec57fc69494e0f229bad6726d08e74a57dc2982dc7f62e9ee80f",
    },
    SKILLS / "product-interview/SKILL.md": {
        "5aae39b0e04d0631878ededfee1256ef17882b1ddb81ae655a87c6509255a5fa",
    },
    SKILLS / "product-interview/references/review.md": {
        "4b679c4e5712729c8696a05f69fe7c17758e52aca79f0c78a492e1ec1b55d8e4",
        "ec362be77a8e77304f878173ed08a79e9a1b8aff5511ab2031875827d8af97ed",
    },
    SKILLS / "product-interview/scripts/product.py": {
        "0abbccb98d4aca3c06014331ceb274b67ce8345fc5092c7fc94ecae7cf36d5e3",
    },
    SKILLS / "product-interview/scripts/workspace.py": {
        "ebc06fd3841e7af39e18dcae086af039fd354c8439f9d59d9ed22b1cf3c7141c",
    },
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


def prepare(root, staging, is_product, include_manager=True):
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
        if rel.parts[0] == ".git":
            continue
        if existing and rel not in METADATA and not (
            rel.as_posix().startswith((".specify/extensions/", ".agents/skills/speckit-"))):
            continue
        yield rel, path.read_bytes(), path.stat().st_mode & 0o777
    if is_product and include_manager:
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


def session_roots(product):
    targets = session(product, setup=True)["targets"]
    return Path(targets[PRODUCT]["path"]), [Path(v["path"]) for k, v in targets.items() if k != PRODUCT]


def plan(product, projects, tmp, *, setup_session=False):
    changes = [] if setup_session else plan_config(product, projects)
    for root in projects:
        for skill in LOCAL:
            path = safe(root, SKILLS / skill / "SKILL.md")
            check(not path.exists(), f"Manager skills belong in the product repo. Review {path} before migration.")
    for index, root in enumerate((product, *projects)):
        stage = tmp / str(index)
        stage.mkdir()
        for rel, data, mode in prepare(root, stage, is_product=root == product,
                                       include_manager=not setup_session):
            target = safe(root, rel)
            old = target.read_bytes() if target.exists() else None
            if old == data:
                continue
            if old is not None:
                check(rel in METADATA or hashlib.sha256(old).hexdigest() in PREVIOUS.get(rel, ()),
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
    parser.add_argument("--setup-session", action="store_true",
                        help="Prepare Spec Kit only in the pending chat's verified checkouts")
    parser.add_argument("--apply", action="store_true", help="Write changes after checking every project")
    args = parser.parse_args()
    check(len(args.product) == 1 and args.product[0].strip(), "Specify exactly one --product repository")
    product = Path(args.product[0]).resolve(strict=True)
    check(product.is_dir() and product.name, "Use an existing product repository")
    projects = [p.resolve(strict=True) for p in args.projects]
    check(all(p.is_dir() and p.name for p in projects), "Use existing project directories")
    check(len({p.name for p in projects}) == len(projects), "Give project directories distinct names")
    owner = product
    if args.setup_session:
        check(not projects, "--setup-session selects paths from init. Omit project arguments.")
        product, projects = session_roots(owner)
    with tempfile.TemporaryDirectory(prefix="skm-") as tmp:
        changes = plan(product, projects, Path(tmp), setup_session=args.setup_session)
    print(f"Product repository: {product}")
    for path, old, _, _ in changes:
        print("+" if old is None else "~", path)
    if args.apply:
        if args.setup_session:
            check(session_roots(owner) == (product, projects), "Session changed during setup")
        write(changes)
        print(f"Applied {len(changes)} file changes.")
        if args.setup_session:
            print("Finish the pending init in this chat.")
        else:
            print("Resume existing deliveries in the same chat. Run $coordinator init in each new chat.")
    else:
        print(f"Preview only. {len(changes)} file changes. Add --apply to install.")


def cli():
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as exc:
        sys.exit(f"Install stopped — {exc}")


if __name__ == "__main__":
    cli()
