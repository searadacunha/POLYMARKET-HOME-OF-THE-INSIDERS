#!/usr/bin/env python3
"""Regression test (2026-11-18): the repo pass skipped 3,016 times because the central clone had uncommitted work on
another branch. In watch mode (repo_publish false) it must run anyway, leave that branch, index and files exactly as
they were, publish nothing, and still report a file that a manifest lists but its source no longer has.
Run: python3 scripts/backup/test_repo_watch.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["PHI_STATE"] = str(tmp / "state")
os.environ["PHI_CONFIG"] = str(tmp / "config.json")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_backup as core  # noqa: E402
import phi_repo  # noqa: E402


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env).stdout


origin_repo = tmp / "origin.git"
subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin_repo)], check=True)
seed = tmp / "seed"
subprocess.run(["git", "clone", "-q", str(origin_repo), str(seed)], check=True, capture_output=True)
inv = seed / "investigations" / "study"
inv.mkdir(parents=True)
(inv / "STATUS.md").write_text("state: IN_PROGRESS\nupdated_utc: x\n")
(inv / "data_manifest.json").write_text(json.dumps({"files": [{"path": "kept.md", "size": 1, "status": "imported"},
                                                              {"path": "lost.md", "size": 1, "status": "imported"}]}))
git(seed, "add", "-A")
git(seed, "commit", "-q", "-m", "seed")
git(seed, "push", "-q", "origin", "main")

clone = tmp / "clone"
subprocess.run(["git", "clone", "-q", str(origin_repo), str(clone)], check=True, capture_output=True)
git(clone, "switch", "-q", "-c", "investigation/work-in-progress")
(clone / "investigations" / "study" / "STATUS.md").write_text("state: IN_PROGRESS\nlocal edit, not committed\n")
(clone / "new_file.md").write_text("staged, not committed\n")
git(clone, "add", "new_file.md")
before = (git(clone, "rev-parse", "HEAD"), git(clone, "branch", "--show-current"), git(clone, "status", "--porcelain"),
          (clone / "investigations" / "study" / "STATUS.md").read_bytes())

source = tmp / "source"
source.mkdir()
(source / "kept.md").write_text("k")  # lost.md is gone from the source
cfg = {"clone": str(clone), "repo": "x/y", "gh_bin": "/nonexistent/gh", "repo_publish": False, "disk_mount": str(tmp / "absent"),
       "roots": [], "investigations": {"study": {"root": "study", "origin": str(source), "auto": True}}}
Path(os.environ["PHI_CONFIG"]).write_text(json.dumps(cfg))
phi_repo.pass_repo(cfg)

after = (git(clone, "rev-parse", "HEAD"), git(clone, "branch", "--show-current"), git(clone, "status", "--porcelain"),
         (clone / "investigations" / "study" / "STATUS.md").read_bytes())
assert before == after, (before, after)
db = core.open_db()
missing = core.kv_get(db, "missing")
assert missing["count"] == 1 and missing["samples"] == ["study/lost.md"], missing
assert [r["id"] for r in core.kv_get(db, "pending_registry")] == ["study"]
events = [json.loads(line)["event"] for line in open(tmp / "state" / "events.jsonl")]
assert "repo_watch" in events and "repo_skip" not in events, events
assert git(origin_repo, "rev-parse", "main") == git(seed, "rev-parse", "HEAD"), "something was pushed"

# Publication mode keeps its old guard: a clone with uncommitted work is still skipped, never reset.
cfg["repo_publish"] = True
phi_repo.pass_repo(cfg)
assert (git(clone, "rev-parse", "HEAD"), git(clone, "branch", "--show-current"), git(clone, "status", "--porcelain")) == before[:3]
assert "repo_skip" in [json.loads(line)["event"] for line in open(tmp / "state" / "events.jsonl")]
print("ok repo watch")
