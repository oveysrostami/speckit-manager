"""Simulated chat invocations in isolated test directories."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / ".agents/skills/coordinator/scripts/chat_setup.py"
COORD = "fixture-controller"


def env(thread=COORD):
    return {**os.environ, "CODEX_THREAD_ID": thread}


def call(root, *args, thread=COORD, reply=None, ok=True, script=SETUP):
    result = subprocess.run([sys.executable, "-B", script, *args], cwd=root,
                            env=env(thread), capture_output=True, text=True,
                            input=json.dumps(reply) if reply is not None else "")
    if (result.returncode == 0) != ok or "Traceback" in result.stderr:
        raise AssertionError((args, result.stderr, result.stdout))
    return json.loads(result.stdout) if ok else result.stderr


def scaffold(root, product=False):
    (root / ".specify").mkdir(exist_ok=True, parents=True)
    extra = ("assess-intake", "assess-research", "assess-define", "assess-shape", "assess-decide")
    if not product:
        extra = ("bug-assess", "bug-fix", "bug-test")
    for step in ("specify", "clarify", "plan", "tasks", "analyze", "implement", "converge", *extra):
        f = root / ".agents/skills" / ("speckit-" + step) / "SKILL.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(step)


def initialize(product, projects, thread=COORD, script=SETUP):
    def command(*args, **kwargs):
        return call(product, *args, thread=thread, script=script, **kwargs)

    command("begin", "--language", "فارسی")
    command("select", "@product", "--current")
    choices = {"@product": {"existing": "@self"}}
    for name, root in projects.items():
        command("select", name, "--current")
        choices[name] = {"existing": "manager-" + name, "cwd": str(root)}
    targets = command("plan", reply=choices)["targets"]
    command("bind", "@product", "--thread", "@self")
    for name, root in projects.items():
        manager = "manager-" + name
        reply = call(root, "probe", targets[name]["challenge"], thread=manager, script=script)
        command("bind", name, "--thread", manager, reply=reply)
    return command("finish")
