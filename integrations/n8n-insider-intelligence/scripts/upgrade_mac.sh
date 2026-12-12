#!/bin/bash
# Upgrade only the installed Polymarket Python service from this reviewed checkout.
set -euo pipefail
umask 077

source_dir=$(cd "$(dirname "$0")/.." && pwd)
runtime="$HOME/Projects/polymarket-insider-runtime"
service=com.benjamin.polymarket-insider-runtime
domain="gui/$(id -u)"
plist="$HOME/Library/LaunchAgents/$service.plist"
python="$runtime/venv/bin/python"
control="$runtime/bin/pmictl"
release=390d8a765f0655990440ae46dd39005f6f738399
baseline=c168d16e0498f41209575b377f88f50714b1aa99
repo_path=integrations/n8n-insider-intelligence

[ "$(uname -s)" = Darwin ] || { echo "Run on the installed Mac." >&2; exit 1; }
[ -x "$python" ] && [ -x "$control" ] && [ -f "$plist" ] || {
    echo "Expected Polymarket installation not found." >&2
    exit 1
}
[ "$(/usr/libexec/PlistBuddy -c 'Print :WorkingDirectory' "$plist")" = "$runtime" ] || {
    echo "The installed LaunchAgent uses a different runtime path." >&2
    exit 1
}
git -C "$source_dir" merge-base --is-ancestor "$release" HEAD
git -C "$source_dir" diff --quiet HEAD -- .
git -C "$source_dir" diff --quiet "$release" HEAD -- CATALOGUE.md PROTOCOL.md chatgpt/ protocol/
for file in pmi/experiments.py scripts/upgrade_mac.sh tests/test_experiments.py; do
    git -C "$source_dir" ls-files --error-unmatch "$file" >/dev/null
done

scratch=$(mktemp -d "${TMPDIR:-/tmp}/pmi-upgrade.XXXXXX")
backup="$runtime/upgrade-backups/$(date -u +%Y%m%dT%H%M%SZ)-$$"
paused_here=0
stopped=0
copied=0
configured=0
rollback() {
    code=$?
    trap - EXIT
    if [ "$code" -ne 0 ] && [ "$stopped" = 1 ]; then
        launchctl bootout "$domain/$service" 2>/dev/null || true
        if [ "$copied" = 1 ]; then
            for part in pmi protocol chatgpt CATALOGUE.md PROTOCOL.md; do
                mv "$runtime/$part" "$backup/failed-$part" 2>/dev/null || true
                ditto "$backup/$part" "$runtime/$part" || code=2
            done
        fi
        if [ "$configured" = 1 ]; then
            cp -p "$backup/runtime.json" "$runtime/config/runtime.json" || code=2
        fi
        launchctl bootstrap "$domain" "$plist" || code=2
    fi
    if [ "$paused_here" = 1 ]; then "$control" resume || code=2; fi
    if [ "$code" -ne 0 ]; then
        printf 'Upgrade stopped. Diagnostics: %s\nBackup, if created: %s\n' "$scratch" "$backup" >&2
    fi
    exit "$code"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cd "$source_dir"
PYTHONDONTWRITEBYTECODE=1 PMI_STATE="$scratch/test" "$python" tests/test_pmi.py
PYTHONDONTWRITEBYTECODE=1 PMI_STATE="$scratch/test" "$python" tests/test_batch.py
PYTHONDONTWRITEBYTECODE=1 PMI_STATE="$scratch/test" "$python" tests/test_experiments.py
PYTHONDONTWRITEBYTECODE=1 PMI_STATE="$scratch/test" "$python" scripts/gen_protocol_docs.py --check
mkdir "$scratch/baseline"
git -C "$(git -C "$source_dir" rev-parse --show-toplevel)" archive "$baseline" "$repo_path" | tar -xf - -C "$scratch/baseline"
printf 'Benchmarking identical offline responses across 1, 2, 4 and 8 workers.\n'
"$python" tests/benchmark_batch.py --baseline-runtime "$scratch/baseline/$repo_path" \
    > "$scratch/benchmark.jsonl"
tail -1 "$scratch/benchmark.jsonl"

launchctl print "$domain/$service" >/dev/null
"$control" status > "$scratch/status-before.json"
if [ ! -e "$runtime/state/PAUSED" ]; then
    "$control" pause
    paused_here=1
fi
cd "$runtime"
"$python" - <<'PY'
import time
from pmi.cli import _call

def running():
    report = _call("POST", "/action/diagnostic", {})
    if any(row["status"] == "RUNNING" for row in report["chain"]["missions_pending"]):
        return True
    for name in ("MASTER_ORCHESTRATOR", "MARKET_DISCOVERY", "LIVE_MONITOR", "EXTERNAL_RESEARCH",
                 "WALLET_FORENSICS", "REPLICATION_ENGINE", "FEATURE_ENGINE", "BACKTEST_ENGINE",
                 "PROSPECTIVE_VALIDATION", "GITHUB_SYNC", "STORAGE_CLEANUP", "HEALTHCHECK"):
        if any(row["status"] == "RUNNING" for row in _call("GET", f"/module/{name}/last")["runs"]):
            return True
    return False

deadline = time.monotonic() + 180
while running():
    if time.monotonic() >= deadline:
        raise SystemExit("Polymarket tasks have not drained. The runtime has not been replaced.")
    time.sleep(2)
PY

mkdir -p "$backup"
for part in pmi protocol chatgpt CATALOGUE.md PROTOCOL.md; do
    ditto "$runtime/$part" "$backup/$part"
    diff -qr "$runtime/$part" "$backup/$part"
done
cp "$scratch/status-before.json" "$backup/status-before.json"
cp "$scratch/benchmark.jsonl" "$backup/benchmark.jsonl"
cp -p "$runtime/config/runtime.json" "$backup/runtime.json"
launchctl bootout "$domain/$service"
stopped=1
# The database is stopped for a consistent cold copy. Production files stay in place.
for file in pmi.duckdb pmi.duckdb.wal; do
    if [ -f "$runtime/state/$file" ]; then
        cp -p "$runtime/state/$file" "$backup/$file"
        cmp -s "$runtime/state/$file" "$backup/$file"
    fi
done
copied=1
# Move the previous trees out of Python's import path before copying the release.
for part in pmi protocol chatgpt CATALOGUE.md PROTOCOL.md; do
    mv "$runtime/$part" "$backup/installed-$part"
    ditto "$source_dir/$part" "$runtime/$part"
done
for file in CATALOGUE.md PROTOCOL.md chatgpt/INSTRUCTIONS_CHATGPT.md protocol/polymarket_n8n_mission.schema.json; do
    cmp -s "$runtime/$file" "$source_dir/$file"
done
configured=1
"$python" - "$runtime/config/runtime.json" "$backup/benchmark.jsonl" <<'PYCONFIG'
import json
from pathlib import Path
import sys
import tempfile

path, benchmark = map(Path, sys.argv[1:])
configuration = json.loads(path.read_text())
chosen = json.loads(benchmark.read_text().splitlines()[-1])["recommended_workers"]
settings = configuration.setdefault("batch", {})
settings["max_workers"] = min(chosen, settings.get("max_workers", chosen))
with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
    json.dump(configuration, out, indent=2)
    out.write("\n")
temporary = Path(out.name)
temporary.chmod(path.stat().st_mode & 0o777)
temporary.replace(path)
PYCONFIG
launchctl bootstrap "$domain" "$plist"
"$python" - "$backup" <<'PY'
import json
from pathlib import Path
import sys
import time
from urllib.error import URLError
from pmi.cli import _call

backup = Path(sys.argv[1])
deadline = time.monotonic() + 45
while True:
    try:
        status = _call("GET", "/status")
        break
    except (OSError, URLError):
        if time.monotonic() >= deadline:
            raise
        time.sleep(1)
if status.get("runtime_version") != "1.1.0" or status.get("batch_supported") is not True:
    raise SystemExit("Runtime version or batch support did not match the release.")
(backup / "status-after.json").write_text(json.dumps(status, indent=2))
docs = _call("POST", "/action/docs_check", {})
(backup / "protocol-hashes.json").write_text(json.dumps(docs, indent=2))
print(json.dumps({"runtime_version": status["runtime_version"], "batch_supported": True,
                  "github_documents_verified": docs["ok"],
                  "matching_documents": {name: doc["match"] for name, doc in docs["files"].items()}}, indent=2))
if not docs["ok"]:
    raise SystemExit("GitHub protocol fingerprints did not match.")
PY
stopped=0
if [ "$paused_here" = 1 ]; then
    "$control" resume
    paused_here=0
fi
printf 'Deployment evidence and backup: %s\n' "$backup"
if [ -e "$runtime/state/PAUSED" ]; then
    printf 'Runtime was already paused. The scheduled experiment check is pending.\n'
    exit 0
fi
"$python" - "$backup" <<'PY'
import json
from pathlib import Path
import sys
import time
from pmi.cli import _call

backup = Path(sys.argv[1])
first = _call("POST", "/action/diagnostic", {})
deadline = time.monotonic() + 540
expected = {"coverage", "temporal", "ledger", "controls"}
while True:
    diagnostic = _call("POST", "/action/diagnostic", {})
    science = diagnostic["local_science"]
    if time.monotonic() >= deadline or expected.issubset({
        job["name"] for job in science["experiments"]
        if job["status"] in ("COMPLETED", "SKIPPED_UNCHANGED")
    }):
        break
    time.sleep(20)
(backup / "local-science-verification.json").write_text(json.dumps({
    "missions_received_before": first["chain"]["last_mission_received_utc"],
    "missions_received_after": diagnostic["chain"]["last_mission_received_utc"],
    "gpt_chain": diagnostic["chain"]["verdict"], "report": science
}, indent=2))
print(json.dumps(science, indent=2))
if not expected.issubset({job["name"] for job in science["experiments"]
                          if job["status"] in ("COMPLETED", "SKIPPED_UNCHANGED")}):
    raise SystemExit("Upgrade installed. Scheduled scientific validation is incomplete.")
PY
