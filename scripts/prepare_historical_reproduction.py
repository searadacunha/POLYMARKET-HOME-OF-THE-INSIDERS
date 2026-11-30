#!/usr/bin/env python3
"""Copy the local candidate and verified historical inputs to a NEW external tree.

The inventory contains protocol/path/expected_sha256/matching_copies. Every entry
is checked against its PROTOCOL.lock, not trusted on its own. Sources, archives,
locks and registries are never written. No analysis or network request is run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

REPO = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def confined(root, path):
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"path escapes reproduction root: {path}")
    return resolved


def prepare(inventory, dest):
    dest = dest.resolve()
    if dest.is_relative_to(REPO) or REPO.is_relative_to(dest) or dest.exists():
        raise ValueError("destination must be new and outside the source repository")
    entries = json.loads(inventory.read_text())
    plan = []
    for entry in entries:
        lock = confined(REPO, entry["protocol"])
        expected = json.loads(lock.read_text())["fichiers"][entry["path"]]
        if expected != entry["expected_sha256"]:
            raise ValueError(f"inventory disagrees with protocol: {lock} {entry['path']}")
        target = confined(REPO, lock.parent / entry["path"]).relative_to(REPO)
        candidates = [Path(p).expanduser() for p in entry["matching_copies"]]
        source = next((p for p in candidates if p.is_file() and digest(p) == expected), None)
        if source is None:
            raise FileNotFoundError(f"no hash-matching source for {target}")
        if (REPO / target).exists() and digest(REPO / target) != expected:
            raise ValueError(f"existing archive conflicts with its lock: {target}")
        plan.append((entry, source, target, expected))
    paths = sorted(set(filter(None, subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=REPO).decode().split("\0"))))
    before = {p: digest(REPO / p) for p in paths if (REPO / p).is_file()}
    dest.mkdir(parents=True)
    tree = dest / "repo"
    for p in before:
        target = confined(tree.resolve(), p)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / p, target)
    receipts = []
    for entry, source, relative, expected in plan:
        target = confined(tree.resolve(), relative)
        if target.exists() and digest(target) != expected:
            raise ValueError(f"conflicting restored input: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
        if digest(target) != expected:
            raise ValueError(f"copy hash mismatch: {target}")
        receipts.append({"protocol": entry["protocol"], "path": entry["path"], "source": str(source),
                         "destination": str(target), "sha256": expected, "bytes": target.stat().st_size})
    # Two published exports are stored in the note, while its descriptive
    # checker expects their original study paths. Their expected bytes come
    # from the existing checker output, not from a newly invented manifest.
    note = Path("research_notes/realtime-intelligence-2026-11-14")
    aliases = []
    expected_inputs = json.loads((REPO / note / "data/recompute_gaps.json").read_text())["inputs_sha256"]
    for rel in ("export/alerts.jsonl", "export/class_cells.jsonl"):
        source = REPO / note / "data/study_export" / Path(rel).name
        expected = expected_inputs[rel]
        target = tree / note / "study/derived" / rel
        if digest(source) != expected or (target.exists() and digest(target) != expected):
            raise ValueError(f"published export hash mismatch: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
        if digest(target) != expected:
            raise ValueError(f"published export copy mismatch: {rel}")
        aliases.append({"source": str(source), "destination": str(target), "sha256": expected})
    locks = []
    for lock in sorted(tree.rglob("PROTOCOL.lock")):
        for rel, expected in json.loads(lock.read_text())["fichiers"].items():
            p = confined(tree.resolve(), lock.parent / rel)
            actual = digest(p) if p.is_file() else None
            locks.append({"protocol": str(lock.relative_to(tree)), "path": rel, "expected": expected,
                          "actual": actual, "ok": actual == expected})
    changed = [p for p, h in before.items() if not (REPO / p).is_file() or digest(REPO / p) != h]
    report = {"inventory_sha256": digest(inventory), "references_restored": len(receipts),
              "unique_restored_paths": len({r["destination"] for r in receipts}),
              "restoration": receipts, "published_export_aliases": aliases,
              "locked_references": locks, "source_changed": changed,
              "all_locks_accessible_and_matching": all(r["ok"] for r in locks)}
    (dest / "restoration.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("restoration", "locked_references")}, indent=2))
    return int(bool(changed or not report["all_locks_accessible_and_matching"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(prepare(args.inventory, args.dest))
