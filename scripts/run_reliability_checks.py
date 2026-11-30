#!/usr/bin/env python3
"""Test the current local candidate in a fresh clone and venv, without committing it.

python3 -B scripts/run_reliability_checks.py --out /tmp/phi-clean-new
All logs, hashes, restored fixtures and results stay under the new output directory.
Publication gates require a committed candidate and are explicitly not claimed here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time
import venv

REPO = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root, paths):
    return {p: digest(root / p) if (root / p).is_file() else None for p in paths}


def workflow_commands(root):
    """Extract this workflow's run blocks; fail rather than silently dropping a new step."""
    text = (root / ".github/workflows/repository-integrity.yml").read_text()
    commands, omitted = [], []
    for block in re.split(r"(?m)^      - name: ", text)[1:]:
        name = block.splitlines()[0]
        match = re.search(r"(?m)^        run: (.*)$", block)
        if not match:
            continue
        if name == "Preserve accepted README and archived Relay evidence":
            omitted.append({"step": name, "reason": "requires a committed publication candidate and destination refs"}); continue
        if name == "Ensure verification leaves tracked artifacts unchanged":
            omitted.append({"step": name, "reason": "candidate is uncommitted; before/after file hashes are compared instead"}); continue
        if match[1] == "|":
            rows = re.findall(r"(?m)^          (.+)$", block[match.end():])
        else:
            rows = [match[1]]
        for row in rows:
            if row.startswith("#"):
                continue
            if "\\" in row or not row.startswith(("python3 ", "(cd ")):
                raise ValueError(f"unsupported workflow command in {name}: {row}")
            commands.append({"step": name, "command": row})
    return commands, omitted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(REPO):
        raise SystemExit("output must be outside the source repository")
    out.mkdir(exist_ok=False); (out / "logs").mkdir()
    paths = sorted(set(filter(None, subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=REPO).decode().split("\0"))))
    before = inventory(REPO, paths)
    (out / "source-before.json").write_text(json.dumps(before, indent=2))
    clone = out / "repo"
    subprocess.run(["git", "clone", "--no-hardlinks", "--no-checkout", str(REPO), str(clone)], check=True)
    # --no-checkout also leaves the index empty. Populate it without changing any
    # working file, so checks using git ls-files inspect the actual tracked tree.
    subprocess.run(["git", "read-tree", "HEAD"], cwd=clone, check=True)
    for rel in paths:
        source, dest = REPO / rel, clone / rel
        if source.is_file():
            dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, dest)
    # Tracked paths deleted in the local candidate must remain deleted in the copy.
    assert inventory(clone, paths) == before
    venv.EnvBuilder(with_pip=True).create(out / "venv")
    python = out / "venv/bin/python"
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("PYTHON", "PHI_")) or key in ("VIRTUAL_ENV", "XLEADS_RAW"):
            del env[key]
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", XLEADS_RAW=str(out / "absent-x-raw"))
    # Isolate test configuration and caches from the operator's real home.
    (out / "home").mkdir()
    env["HOME"] = str(out / "home")
    # -I ignores PYTHONDONTWRITEBYTECODE. The wrapper supplies -B explicitly,
    # including to isolated-mode workflow commands, keeping source archives clean.
    (out / "bin").mkdir()
    wrapper = out / "bin/python3"
    wrapper.write_text("#!/bin/sh\nexec " + shlex.quote(str(python)) + " -B \"$@\"\n")
    wrapper.chmod(0o755)
    env["PATH"] = str(out / "bin") + os.pathsep + str(out / "venv/bin") + os.pathsep + os.environ["PATH"]
    records = []

    def run(label, command, cwd=clone, extra=None):
        log = out / "logs" / (label + ".log")
        started = time.time()
        with log.open("w") as stream:
            result = subprocess.run(command, shell=isinstance(command, str), cwd=cwd,
                                    env=dict(env, **(extra or {})), stdout=stream, stderr=subprocess.STDOUT)
        row = {"label": label, "command": command, "cwd": str(cwd), "extra_env": extra or {},
               "exit_code": result.returncode, "seconds": round(time.time() - started, 3),
               "log": str(log), "log_sha256": digest(log)}
        records.append(row)
        (out / "results.json").write_text(json.dumps(records, indent=2))
        print(f"{label}: exit={result.returncode} {row['seconds']}s", flush=True)
        return result.returncode

    lock = clone / "investigations/polysentinel/sources/requirements.lock"
    if run("dependencies", [str(python), "-B", "-m", "pip", "install", "--require-hashes", "--no-compile", "-r", str(lock)]):
        raise SystemExit("locked dependencies failed; see dependencies.log")
    run("environment", [str(python), "-B", "-m", "pip", "freeze", "--all"])
    restored = out / "harness"
    if run("restore-harness", [str(python), "-B", "scripts/restore_duplicates.py", "--id", "polysentinel-harness", "--dest", str(restored)]):
        raise SystemExit("restoration failed")
    manifest = json.loads((clone / "investigations/polysentinel-harness/data_manifest.json").read_text())
    receipts = []
    for item in manifest["files"]:
        if item["status"] in ("imported", "duplicate"):
            actual = digest(restored / item["path"])
            if actual != item["sha256"]:
                raise SystemExit("restored file hash mismatch: " + item["path"])
            receipts.append({"path": item["path"], "source": item["repo_path"], "status": item["status"], "sha256": actual})
    (out / "restoration.json").write_text(json.dumps(receipts, indent=2))
    run("harness", [str(python), "-B", "-m", "unittest", "discover", "-s", "tests", "-v"], restored,
        {"PYTHONPATH": str(clone / "investigations/polysentinel/sources")})
    run("polysentinel", [str(python), "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
        clone / "investigations/polysentinel/sources")
    commands, omitted = workflow_commands(clone)
    (out / "workflow-commands.json").write_text(json.dumps(commands, indent=2))
    for i, row in enumerate(commands):
        run(f"workflow-{i:02d}", row["command"])
    after = inventory(clone, paths)
    source_after = inventory(REPO, paths)
    unmanifested = [str(p.relative_to(clone)) for p in (clone / "investigations").rglob("*.pyc")]
    report = {"workflow_commands": len(commands), "omitted_gates": omitted,
              "candidate_changed_by_checks": [p for p in paths if before[p] != after[p]],
              "source_changed_during_run": [p for p in paths if before[p] != source_after[p]],
              "unexpected_bytecode": unmanifested, "failures": [r["label"] for r in records if r["exit_code"]],
              "requirements_sha256": digest(lock), "python": subprocess.check_output([str(python), "--version"], text=True).strip()}
    (out / "summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return int(bool(report["failures"] or report["candidate_changed_by_checks"] or report["source_changed_during_run"] or unmanifested))


if __name__ == "__main__":
    sys.exit(main())
