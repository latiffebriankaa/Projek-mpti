import argparse
import difflib
import json
import re
import shutil
from pathlib import Path


parser = argparse.ArgumentParser()
parser.add_argument("action", choices=("snapshot", "package"))
parser.add_argument("--root", required=True, type=Path)
parser.add_argument("--plan", required=True, type=Path)
parser.add_argument("--task", required=True, type=int)
parser.add_argument("--workspace", required=True, type=Path)
args = parser.parse_args()

plan = args.plan.read_text(encoding="utf-8")
heading = re.search(
    rf"^### Task {args.task}:.*$(.*?)(?=^### Task \d+:|\Z)",
    plan,
    re.MULTILINE | re.DOTALL,
)
if not heading:
    raise SystemExit(f"Task {args.task} not found in {args.plan}")

paths = sorted(set(re.findall(r"^- (?:Create|Modify|Test): `([^`]+)`$", heading.group(0), re.MULTILINE)))
if not paths:
    raise SystemExit(f"Task {args.task} has no file list")

task_dir = args.workspace / f"task-{args.task}"
manifest_path = task_dir / "manifest.json"
if args.action == "snapshot":
    task_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for relative in paths:
        source = args.root / relative
        existed = source.is_file()
        if existed:
            target = task_dir / "before" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        entries.append({"path": relative, "existed": existed})
    manifest_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    print(f"Snapshotted {len(entries)} planned files in {task_dir}")
else:
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    output = [f"# Task {args.task} snapshot diff (no Git repository)\n"]
    for entry in entries:
        relative = entry["path"]
        current = args.root / relative
        before = task_dir / "before" / relative
        old = before.read_text(encoding="utf-8", errors="replace").splitlines(True) if entry["existed"] else []
        new = current.read_text(encoding="utf-8", errors="replace").splitlines(True) if current.is_file() else []
        if old != new:
            output.extend(
                difflib.unified_diff(
                    old,
                    new,
                    fromfile=relative if entry["existed"] else "/dev/null",
                    tofile=relative if current.is_file() else "/dev/null",
                )
            )
    review_path = task_dir / "review.diff"
    review_path.write_text("".join(output), encoding="utf-8")
    print(review_path)
