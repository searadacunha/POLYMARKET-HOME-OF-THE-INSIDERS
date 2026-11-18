#!/usr/bin/env python3
"""Regression test: a root found by a glob that later disappears (folder moved to another volume) must not stop the
backup pass. Reproduces KeyError: 'Polymarket-early-detection-raw-20261113' (2026-11-13 to 2026-11-17): the folder
held a live SQLite database, moved out of ~/Projects, and snapshot_due_dbs looked its root up by name.

Checks: (1) the pass completes and still packs the other roots; (2) the moved root's rows are kept, not marked gone,
and no empty pack is written for it; (3) once the root is declared at its new path under the same name, its files are
packed again from there and restore byte for byte.
Run: python3 scripts/backup/test_moved_root.py
"""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["PHI_STATE"] = str(tmp / "state")
os.environ["PHI_CONFIG"] = str(tmp / "config.json")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_backup as core  # noqa: E402

AGE = shutil.which("age") or "/opt/homebrew/bin/age"
identity = tmp / "id.txt"
recipient = subprocess.run([AGE + "-keygen", "-o", str(identity)], capture_output=True, text=True).stderr.split("Public key: ")[1].strip()

projects = tmp / "Projects"
moved = projects / "Study-raw"
other = projects / "Study-other"
for d in (moved / "work", other):
    d.mkdir(parents=True)
(moved / "work" / "notes.md").write_text("raw notes\n")
live = sqlite3.connect(str(moved / "work" / "tapes.sqlite"))
live.execute("CREATE TABLE t(x)")
live.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(2000)])
live.commit()
live.close()
old = time.time() - 4000
for p in moved.rglob("*"):
    if p.is_file() and p.suffix != ".sqlite":
        os.utime(p, (old, old))

cfg = {"disk_test_root": str(tmp / "disk"), "age_bin": AGE, "recipient": recipient, "identity": str(identity),
       "github_test_dir": str(tmp / "gh"), "repo": "x/y", "roots": [{"glob": str(projects / "Study-*")}],
       "debounce_s": 300, "pack_min_bytes": 1, "pack_max_wait_s": 0, "internal_floor_bytes": 0,
       "db_github_hours": 168, "db_snapshot_hours": 0}
# First pass while the external disk is absent (as on 2026-11-13): the live database is scanned, and since
# 2026-11-18 its weekly encrypted image for GitHub is made through the outbox instead of waiting for the disk.
nodisk = {k: v for k, v in cfg.items() if k != "disk_test_root"} | {"disk_mount": str(tmp / "absent")}
Path(os.environ["PHI_CONFIG"]).write_text(json.dumps(nodisk))
core.pass_backup(nodisk)
Path(os.environ["PHI_CONFIG"]).write_text(json.dumps(cfg))
db = core.open_db()
assert db.execute("SELECT klass FROM files WHERE root='Study-raw' AND rel='work/tapes.sqlite'").fetchone()[0] == "live"
image = db.execute("SELECT * FROM packs WHERE kind='db' AND root='Study-raw'").fetchone()
assert image and image["disk_enc"] == -1 and image["gh_state"] == "pending" and image["enc_dir"] == str(tmp / "state" / "outbox"), dict(image) if image else None

# The folder moves to another volume: the glob no longer finds it. New work appears in the other root.
newvol = tmp / "Volume" / "Projects"
newvol.mkdir(parents=True)
shutil.move(str(moved), str(newvol / "Study-raw"))
(other / "after_move.md").write_text("written after the move\n")
os.utime(other / "after_move.md", (old, old))
packs_before = db.execute("SELECT COUNT(*) FROM packs").fetchone()[0]

core.pass_backup(cfg)  # before the fix: KeyError: 'Study-raw', and nothing after the scans ran

row = db.execute("SELECT f.sha FROM files f JOIN blobs b ON b.sha=f.sha WHERE f.root='Study-other' AND f.rel='after_move.md'").fetchone()
assert row, "the other root was not packed: the pass stopped early"
kept = db.execute("SELECT COUNT(*), SUM(gone_at IS NULL) FROM files WHERE root='Study-raw'").fetchone()
assert kept[0] == kept[1] >= 2, f"rows of the moved root were dropped or marked gone: {kept}"
empty = db.execute("SELECT COUNT(*) FROM packs WHERE root='Study-raw' AND n_files=0").fetchone()[0]
assert empty == 0, f"{empty} empty pack(s) written for an unavailable root"
assert db.execute("SELECT COUNT(*) FROM packs").fetchone()[0] > packs_before
events = [json.loads(l) for l in open(tmp / "state" / "events.jsonl")]
assert not [e for e in events if e["event"] == "pass_failed"], "a pass failed"
assert [e for e in events if e["event"] == "root_unavailable" and e.get("root") == "Study-raw"], "deferral not reported"

# The root is declared at its new path under the same name: its history continues there.
cfg["roots"].insert(0, {"name": "Study-raw", "path": str(newvol / "Study-raw")})
Path(os.environ["PHI_CONFIG"]).write_text(json.dumps(cfg))
(newvol / "Study-raw" / "work" / "notes.md").write_text("raw notes, edited on the new volume\n")
os.utime(newvol / "Study-raw" / "work" / "notes.md", (old + 10, old + 10))
core.pass_backup(cfg)
core.pass_upload(cfg)
dest = tmp / "restored"
for source in ("disk", "github"):
    out = dest / source
    args = type("A", (), {"source": source, "dest": str(out), "root": "Study-raw", "identity": str(identity),
                          "disk": str(tmp / "disk"), "manifests": str(tmp / "disk" / "manifests")})()
    assert core.restore(args, cfg) == 0, f"restore from {source} reported problems"
    got = (out / "Study-raw" / "work" / "notes.md").read_bytes()
    assert got == b"raw notes, edited on the new volume\n", (source, got)
print("ok moved root")

# Second regression (2026-11-17): a WAL database whose writers have all closed leaves no -wal and no -shm. A read-only
# open then fails with "unable to open database file (14)" on every pass, so the database never got a copy.
closed = other / "closed_wal.sqlite"
con = sqlite3.connect(str(closed))
con.execute("PRAGMA journal_mode=WAL")
con.execute("CREATE TABLE t(x)")
con.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(3000)])
con.commit()
con.close()
assert not Path(str(closed) + "-wal").exists(), "the test needs a cleanly closed WAL database"
core.pass_backup(cfg)
row = db.execute("SELECT klass, sha FROM files WHERE root='Study-other' AND rel='closed_wal.sqlite'").fetchone()
assert row and row["klass"] == "live", dict(row) if row else None
assert row["sha"] == hashlib.sha256(closed.read_bytes()).hexdigest(), "closed WAL database not copied, or not byte for byte"
assert not [e for e in map(json.loads, open(tmp / "state" / "events.jsonl")) if e["event"] == "db_snapshot_failed"]
out = tmp / "restored-wal"
args = type("A", (), {"source": "disk", "dest": str(out), "root": "Study-other", "identity": str(identity),
                      "disk": str(tmp / "disk"), "manifests": str(tmp / "disk" / "manifests")})()
assert core.restore(args, cfg) == 0
assert (out / "Study-other" / "closed_wal.sqlite").read_bytes() == closed.read_bytes()
print("ok closed wal database")
