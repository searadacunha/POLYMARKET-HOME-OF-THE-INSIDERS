#!/usr/bin/env python3
"""Regression test (2026-11-18): on 2026-11-17 the external volume went away during a pass, between the check that
its roots were readable and their walk. os.walk listed nothing, without an error, and 76,000 files of 13 roots were
marked gone: the index then told a restore to skip them, although their packs were intact on GitHub.
An incomplete walk (unreadable folder, root gone) must mark nothing as gone; a real deletion still must.
Run: python3 scripts/backup/test_walk_lost_volume.py
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["PHI_STATE"] = str(tmp / "state")
os.environ["PHI_CONFIG"] = str(tmp / "config.json")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_backup as core  # noqa: E402

src = tmp / "volume" / "study"
(src / "sub").mkdir(parents=True)
for rel in ("top.md", "sub/a.md", "sub/b.md"):
    (src / rel).write_text(rel + "\n")
old = time.time() - 4000
for p in src.rglob("*.md"):
    os.utime(p, (old, old))
cfg = {"roots": [{"name": "study", "path": str(src)}], "debounce_s": 300}
Path(os.environ["PHI_CONFIG"]).write_text(json.dumps(cfg))
db = core.open_db()


def scan():
    time.sleep(1.2)  # a row is gone only if unseen for more than a second: scans closer than that prove nothing
    core.scan_root(cfg, db, dict(cfg["roots"][0]))
    return {r["rel"]: r["gone_at"] for r in db.execute("SELECT rel, gone_at FROM files WHERE root='study'")}


assert scan() == {"top.md": None, "sub/a.md": None, "sub/b.md": None}

# A folder that cannot be read during the walk: its files are not gone.
os.chmod(src / "sub", 0)
try:
    state = scan()
finally:
    os.chmod(src / "sub", 0o755)
assert state == {"top.md": None, "sub/a.md": None, "sub/b.md": None}, state

# The whole volume goes away after the pass checked it: nothing is gone either.
shutil.move(str(tmp / "volume"), str(tmp / "unplugged"))
assert scan() == {"top.md": None, "sub/a.md": None, "sub/b.md": None}
shutil.move(str(tmp / "unplugged"), str(tmp / "volume"))
events = [json.loads(line) for line in open(tmp / "state" / "events.jsonl")]
assert [e["event"] for e in events].count("scan_incomplete") == 2, events

# A file really deleted from a readable root is still recorded as gone.
(src / "top.md").unlink()
state = scan()
assert state["top.md"] is not None and state["sub/a.md"] is None and state["sub/b.md"] is None, state
print("ok walk lost volume")
