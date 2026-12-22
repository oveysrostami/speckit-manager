"""Shared product-repository checks for the installer and both manager skills."""
import json
import os
from pathlib import Path
import subprocess

CONFIG = Path("speckit-manager.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git_paths(root):
    """Linked worktrees share a Git directory, even when their paths are disjoint."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel", "--git-common-dir"],
        cwd=root, env=env, text=True, capture_output=True,
    )
    if result.returncode:
        return None, None
    top, common = result.stdout.splitlines()
    return Path(top).resolve(strict=True), (root / common).resolve(strict=True)


def read_config(root):
    path = root / CONFIG
    require(path.is_file() and not path.is_symlink(),
            f"Missing or linked {path}. Run the manager installer with --product REPO.")
    config = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(config, dict) and config.get("product") == {"path": "."}
            and isinstance(config.get("projects"), dict),
            f"Expected a dedicated product repository in {path}. Migrate any legacy map first.")
    return config


def validate_workspace(product, config):
    top, common = git_paths(product)
    require(top is not None and product.samefile(top),
            f"--product must be the root of a Git repository: {product}")
    for path in (product / ".specify", product / ".specify/assessments"):
        require(not path.is_symlink(), f"Refusing a linked product path {path}")
        require(not path.exists() or path.is_dir(), f"Expected product directory {path}")
    projects = {}
    for name, entry in config["projects"].items():
        require(name != "@product" and name.strip() and isinstance(entry, dict)
                and isinstance(entry.get("path"), str) and entry["path"].strip(),
                f"Invalid project in {CONFIG}: {name}")
        path = (product / entry["path"]).resolve()
        require(path != product and product not in path.parents and path not in product.parents,
                f"Product and code projects must have separate, non-overlapping paths: {path}")
        require(path not in projects.values(), f"Duplicate project path: {path}")
        # A product editor can work without checking out all code repositories.
        if path.exists():
            require(path.is_dir(), f"Invalid project directory: {path}")
            _, shared = git_paths(path)
            require(shared is None or not common.samefile(shared),
                    f"Product and code projects must use different Git repositories: {path}")
            require(not (path / CONFIG).exists(),
                    f"Code project contains a product or legacy map. Review {path / CONFIG}")
        projects[name] = path
    return projects
