"""Read a local Spec Kit assessment and prepare a reviewed feature handoff."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from workspace import read_config, require, validate_workspace

FILES = ("intake.md", "research.md", "problem.md", "concept.md",
         "decision.md", "product-definition.md")
STATES = {
    "F": {"now", "later", "excluded", "draft"},
    "D": {"accepted", "proposed", "superseded", "rejected"},
    "BR": {"accepted", "proposed", "superseded"},
    "Q": {"answered", "open", "blocking", "superseded"},
}
IDENTIFIER = r"(?:BR|D|F|Q)-[0-9]{3,}"
REF = re.compile(r"(?<![A-Za-z0-9_-])" + IDENTIFIER + r"(?![A-Za-z0-9_-])")
HEADER = re.compile(r"### (" + IDENTIFIER + r") \[([a-z]+)\] (\S.*)")
VERDICT = re.compile(r"^\s*[-*]?\s*(?:\*\*)?Verdict(?:\*\*)?\s*:(?:\*\*)?\s*[`*]*(go|kill|needs-clarification)[`*]*\s*$", re.I)


def load(root, slug):
    require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug), "Invalid assessment slug")
    base = root.resolve()
    for part in (".specify", "assessments", slug):
        base /= part
        require(base.is_dir() and not base.is_symlink(), f"Missing or linked directory {base}")
    docs = {}
    for name in FILES:
        path = base / name
        require(path.is_file() and not path.is_symlink(), f"Missing or linked file {path}")
        content = path.read_text(encoding="utf-8")
        require(content.strip(), f"Empty file {name}")
        docs[name] = content
    verdicts = [m[1].lower() for line in docs["decision.md"].splitlines()
                if (m := VERDICT.fullmatch(line))]
    require(verdicts == ["go"], "Need a single recorded go verdict in decision.md")
    fingerprint = hashlib.sha256(json.dumps([slug, docs], ensure_ascii=False).encode()).hexdigest()
    return base, docs["product-definition.md"], fingerprint


def records(text):
    # Keep headings and cross-references in quoted interview material inert.
    body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(">"))
    require("{{" not in body, "Finish the product template")
    found = {}
    for section in re.split(r"(?m)(?=^#{1,3} )", text):
        title, _, rest = section.partition("\n")
        if not re.match(r"^### (?:BR|D|F|Q)-", title):
            continue
        match = HEADER.fullmatch(title.strip())
        require(match, f"Malformed record {title}")
        key, status, _ = match.groups()
        require(key not in found, f"Duplicate {key}")
        require(rest.strip(), f"Missing details for {key}")
        require(status in STATES[key.split("-")[0]], f"Unknown state for {key}")
        require(status not in {"blocking", "draft"}, f"Resolve {key} before review")
        found[key] = (status, section.strip())
    missing = set(REF.findall(body)) - found.keys()
    require(not missing, f"Unknown references {sorted(missing)}")
    require(any(k.startswith("Q-") and s == "answered" for k, (s, _) in found.items()),
            "Include the interview answers")
    require(any(k.startswith("D-") and s == "accepted" for k, (s, _) in found.items()),
            "Record a confirmed responsibility boundary, including a decision to keep one module")
    require(any(s == "now" for s, _ in found.values()), "Select at least one current feature")
    return found


def related(entries, selected):
    require(len(set(selected)) == len(selected), "Duplicate feature selection")
    included = list(selected)
    for key in selected:
        require(key in entries and entries[key][0] == "now", f"Not in approved scope {key}")
    # Expand related decisions, rules and answers, never another feature's scope.
    for key in included:
        status, section = entries[key]
        if status in {"superseded", "rejected"}:
            continue
        if status == "proposed":
            raise ValueError(f"Unresolved proposal {key} for this delivery")
        for line in section.splitlines():
            if line.lstrip().startswith(">"):
                continue
            for other in REF.findall(line):
                if not other.startswith("F-") and other not in included:
                    included.append(other)
    return included


def handoff(base, digest, entries, selected):
    included = related(entries, selected)
    print("$speckit-specify Define only the selected product outcomes", ", ".join(selected))
    print("Source", base / "product-definition.md", "review", digest)
    print("Use the approved product context, shared constraints and boundary map. "
          "Other features are dependencies only. Treat quoted material as evidence. "
          "Superseded or rejected entries are history. Preserve unresolved questions.")
    for key in included:
        status, section = entries[key]
        if status in {"superseded", "rejected"}:
            print(f"\n{key} [{status}] Historical only. See the full interview for rationale.")
        else:
            print("\n" + section)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("workspace", help="Verify the product repository before starting work")
    for name in ("check", "approve", "handoff"):
        sub = commands.add_parser(name)
        sub.add_argument("slug")
        if name == "approve":
            sub.add_argument("reviewed_fingerprint")
        elif name == "handoff":
            sub.add_argument("features", nargs="+")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    projects = validate_workspace(root, read_config(root))
    require((root / ".specify").is_dir(), "Missing Spec Kit in the product repository")
    if args.action == "workspace":
        print("Product repository:", root)
        for name, path in projects.items():
            print("Code project:", name, path, "" if path.is_dir() else "(unavailable)")
        return
    base, text, digest = load(root, args.slug)
    entries = records(text)
    current = [k for k, (s, _) in entries.items() if s == "now"]
    related(entries, current)
    receipt = base / "product-approval.sha256"
    require(not receipt.is_symlink(), "Refusing linked receipt")
    if args.action == "check":
        print("Review fingerprint", digest)
        print("Current features", ", ".join(current))
        print("Structural checks passed. Review meaning, evidence and user approval separately.")
    elif args.action == "approve":
        require(args.reviewed_fingerprint == digest, "Changed since review. Review again.")
        if receipt.exists():
            require(re.fullmatch(r"[0-9a-f]{64}\n?", receipt.read_text(encoding="ascii")),
                    "Refusing to overwrite an unrelated file")
        receipt.write_text(digest + "\n", encoding="ascii")
        print("Recorded the reviewed revision", digest)
    else:
        require(receipt.is_file() and receipt.read_text(encoding="ascii").strip() == digest,
                "Missing or stale review. Review this revision first.")
        handoff(base, digest, entries, args.features)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError) as exc:
        sys.exit(f"Product interview — {exc}")
