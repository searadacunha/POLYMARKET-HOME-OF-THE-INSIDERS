#!/usr/bin/env python3
"""Regression test (2026-11-18): the external disk failed (I/O errors, fsck stopped). Declared in quarantine, it must
receive nothing even while mounted, and the copies that do not need it must go on: files and the weekly image of a
live database reach GitHub through the outbox and restore byte for byte. Lifting the quarantine flushes the outbox.
Run: python3 scripts/backup/test_disk_quarantine.py
"""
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
os.environ["PHI_DISK_QUARANTINE"] = str(tmp / "DISK_QUARANTINE")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_backup as core  # noqa: E402

AGE = shutil.which("age") or "/opt/homebrew/bin/age"
identity = tmp / "id.txt"
recipient = subprocess.run([AGE + "-keygen", "-o", str(identity)], capture_output=True, text=True).stderr.split("Public key: ")[1].strip()

src = tmp / "src"
src.mkdir()
(src / "notes.md").write_text("collected while the disk is away\n")
live = sqlite3.connect(str(src / "tapes.sqlite"))
live.execute("PRAGMA journal_mode=WAL")
live.execute("CREATE TABLE t(x)")
live.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(5000)])
live.commit()  # left open: a writer is still there, as with the collector
old = time.time() - 4000
os.utime(src / "notes.md", (old, old))

disk = tmp / "disk"
cfg = {"disk_test_root": str(disk), "age_bin": AGE, "recipient": recipient, "identity": str(identity),
       "github_test_dir": str(tmp / "gh"), "repo": "x/y", "roots": [{"name": "src", "path": str(src)}],
       "debounce_s": 300, "pack_min_bytes": 1, "pack_max_wait_s": 0, "internal_floor_bytes": 0,
       "db_github_hours": 168, "db_snapshot_hours": 0}
Path(os.environ["PHI_CONFIG"]).write_text(json.dumps(cfg))
(tmp / "DISK_QUARANTINE").write_text("I/O errors on 2026-11-18, image it before any repair\n")

assert core.disk_root(cfg) is None
core.pass_backup(cfg)
core.pass_upload(cfg)
assert not disk.exists(), f"something was written to the quarantined disk: {list(disk.rglob('*'))}"
db = core.open_db()
rows = db.execute("""SELECT f.rel, p.kind, p.gh_state, p.disk_enc, p.enc_dir FROM files f JOIN blobs b ON b.sha=f.sha
                     JOIN packs p ON p.name=b.pack WHERE f.root='src' AND f.gone_at IS NULL""").fetchall()
got = {r["rel"]: dict(r) for r in rows}
assert set(got) == {"notes.md", "tapes.sqlite"}, got
assert all(r["gh_state"] == "verified" and r["disk_enc"] == -1 for r in got.values()), got
assert got["tapes.sqlite"]["kind"] == "db" and got["tapes.sqlite"]["enc_dir"] == str(tmp / "state" / "outbox"), got
assert "QUARANTINED" in (tmp / "state" / "BACKUP_STATUS.md").read_text()
events = [json.loads(l) for l in open(tmp / "state" / "events.jsonl")]
assert not [e for e in events if e["event"] in ("pass_failed", "db_snapshot_failed", "github_error")], events

core.write_index(cfg, db, None)
out = tmp / "restored"
args = type("A", (), {"source": "github", "dest": str(out), "root": "src", "identity": str(identity),
                      "disk": None, "manifests": str(tmp / "state")})()
assert core.restore(args, cfg) == 0
assert (out / "src" / "notes.md").read_bytes() == (src / "notes.md").read_bytes()
copy = sqlite3.connect(f"file:{out / 'src' / 'tapes.sqlite'}?mode=ro", uri=True)
assert copy.execute("PRAGMA quick_check").fetchone()[0] == "ok"
assert copy.execute("SELECT COUNT(*), SUM(x) FROM t").fetchone() == (5000, sum(range(5000)))
copy.close()

def db_packs():
    return db.execute("SELECT COUNT(*) FROM packs WHERE kind='db'").fetchone()[0]


# A week later, a database that has not changed and whose image is on GitHub gets no new image.
week_ago = time.time() - 8 * 86400
core.kv_set(db, "dbgh:src:tapes.sqlite", week_ago)
packs = db_packs()
core.pass_backup(cfg)
assert db_packs() == packs, "unchanged database copied again"
# The same unchanged database whose last image went to the disk only (as on 2026-11-16) gets one for GitHub.
core.kv_set(db, "dbghpack:src:tapes.sqlite", "20261116-000000-db-src-on-the-disk-only")
core.pass_backup(cfg)
assert db_packs() == packs + 1, "a database whose only image is on the disk got no GitHub image"
core.pass_upload(cfg)

# A second pass inside the week makes no new image: the outbox does not fill up with copies of the same database.
packs = db_packs()
live.execute("INSERT INTO t VALUES(-1)")
live.commit()
db.execute("UPDATE files SET last_hashed=0 WHERE rel='tapes.sqlite'")
core.pass_backup(cfg)
assert db.execute("SELECT COUNT(*) FROM packs WHERE kind='db'").fetchone()[0] == packs

# The disk is repaired or replaced and the file removed by hand: what waited in the outbox goes to the disk.
(tmp / "DISK_QUARANTINE").unlink()
core.pass_backup(cfg)
assert core.disk_root(cfg) == disk
left = db.execute("SELECT COUNT(*) FROM packs WHERE disk_enc=-1 AND enc_volumes!='[]'").fetchone()[0]
assert left == 0, f"{left} pack(s) still only in the outbox"
assert not list((tmp / "state" / "outbox").iterdir())
live.close()
print("ok disk quarantine")
