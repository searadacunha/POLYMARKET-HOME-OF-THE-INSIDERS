#!/bin/bash
# Installation locale du système POLYMARKET-N8N (aucune IA, aucun abonnement).
# Usage : scripts/install_mac.sh runtime | n8n-import | publish | verify-solana
# Ne redémarre JAMAIS n8n (le workflow Solana tourne sur la même instance). Ne lit aucun secret existant.
set -euo pipefail
R="$HOME/Projects/polymarket-insider-runtime"
N8N_STATE="$HOME/.local/state/triagent-n8n"
N8N_BIN="$HOME/.local/lib/triagent-n8n/node_modules/.bin/n8n"
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
WF_IDS="PMIHealthCheck01 PMIMasterOrch001 PMIMarketDisc001 PMILiveMonitor01 PMIExtResearch01 PMIReplication01 PMIWalletForen01 PMIFeatureEng001 PMIBacktestEng01 PMIProspValid001 PMIGmailBridge01 PMIGithubSync001 PMIStorageCln001"
cd "$R"
free_gib() { df -k /System/Volumes/Data | awk 'NR==2{printf "%.1f", $4/1048576}'; }
n8n_cli() { ( set +u; . "$N8N_STATE/env.sh"; "$N8N_BIN" "$@" ); }   # env.sh est chargé dans un sous-shell, jamais affiché

case "${1:-}" in
runtime)
  [ "$(free_gib | cut -d. -f1)" -ge 7 ] || { echo "ABANDON: moins de 7 Gio libres"; exit 2; }
  [ -x venv/bin/python ] || "$PY" -m venv venv
  PIP_NO_CACHE_DIR=1 venv/bin/pip install --disable-pip-version-check -q --no-cache-dir duckdb==2.0.1 jsonschema==4.26.0
  mkdir -p state/logs state/tmp
  PYTHONDONTWRITEBYTECODE=1 venv/bin/python -m pmi.cli init
  PYTHONDONTWRITEBYTECODE=1 PMI_STATE="$R/state/tmp/test_state" venv/bin/python tests/test_pmi.py && rm -rf state/tmp/test_state
  cp launchd/com.benjamin.polymarket-insider-runtime.plist launchd/com.benjamin.polymarket-insider-ghsync.plist ~/Library/LaunchAgents/
  launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/com.benjamin.polymarket-insider-runtime.plist 2>/dev/null || launchctl kickstart -k "gui/$(id -u)/com.benjamin.polymarket-insider-runtime"
  launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/com.benjamin.polymarket-insider-ghsync.plist 2>/dev/null || true
  sleep 3; curl -fsS http://127.0.0.1:8798/health; echo ;;
n8n-import)
  mkdir -p state/n8n_backup
  sqlite3 "$N8N_STATE/.n8n/database.sqlite" ".backup '$R/state/n8n_backup/database.before-polymarket-import.sqlite'"
  umask 077; T="$R/state/tmp/cred_$$.json"
  venv/bin/python - "$T" <<'PY'
import json, sys, pathlib
tok = pathlib.Path('config/runtime_token').read_text().strip()
c = json.load(open('n8n/credential_template.json'))
for x in (c if isinstance(c, list) else [c]): x['data']['value'] = tok
pathlib.Path(sys.argv[1]).write_text(json.dumps(c if isinstance(c, list) else [c]))
PY
  n8n_cli import:credentials --input="$T"; rm -f "$T"
  n8n_cli import:workflow --input="$R/n8n/ALL_POLYMARKET_WORKFLOWS.json" ;;
publish)
  for id in ${2:-$WF_IDS}; do n8n_cli publish:workflow --id="$id"; done ;;
verify-solana)
  sqlite3 -readonly "$N8N_STATE/.n8n/database.sqlite" "select id,name,active,updatedAt from workflow_entity order by id;"
  sqlite3 -readonly "$N8N_STATE/.n8n/database.sqlite" "select workflowId,status,max(startedAt) from execution_entity where workflowId in ('SolanaAuditGmail1','TriAgentV2Wake01') group by workflowId;"
  curl -s -o /dev/null -w "solana runtime 8797: HTTP %{http_code}\n" http://127.0.0.1:8797/health || true ;;
*) echo "usage: $0 runtime|n8n-import|publish [ids]|verify-solana"; exit 1 ;;
esac
