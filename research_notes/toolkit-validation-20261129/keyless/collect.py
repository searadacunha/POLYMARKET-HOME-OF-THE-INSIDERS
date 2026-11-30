#!/usr/bin/env python3
"""Ask the live public sources for the exact ledger of one account, through an installed phi-forensics, with an empty
environment, and archive the answer as the command line printed it.

    python3 -B collect.py /path/to/venv/bin/phi-forensics OUT_DIR

Writes OUT_DIR/answer.json (the answer, byte for byte) and OUT_DIR/run.json (the command, the clock before and after,
the exit code and the SHA-256 of the answer). The child gets env={}: no variable at all, so no key can reach it.
"""
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ACCOUNT = "0x00af67cf261dffb1941eff04d099a05ba8a941f3"


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(executable, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    command = [executable, "reconstruct_positions", "--wallet", ACCOUNT, "--exact", "--limit", "500"]
    started, clock = utc(), time.monotonic()
    done = subprocess.run(command, env={}, cwd=out, capture_output=True, timeout=900)
    (out / "answer.json").write_bytes(done.stdout)
    run = {"command": ["phi-forensics", *command[1:]], "environment": {}, "started_utc": started, "finished_utc": utc(),
           "seconds": round(time.monotonic() - clock, 1), "exit_code": done.returncode, "stderr": done.stderr.decode()[-2000:],
           "answer_sha256": hashlib.sha256(done.stdout).hexdigest(), "answer_bytes": len(done.stdout)}
    (out / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    print(json.dumps(run, indent=1))
    return done.returncode


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
