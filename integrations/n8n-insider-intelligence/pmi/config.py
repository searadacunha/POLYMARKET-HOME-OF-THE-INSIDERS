import json, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE = pathlib.Path(os.environ.get('PMI_STATE', str(ROOT / 'state'))).resolve()
CFG_FILE = pathlib.Path(os.environ.get('PMI_CONFIG', str(ROOT / 'config' / 'runtime.json')))
CFG = json.loads(CFG_FILE.read_text())
def exp(p): return pathlib.Path(os.path.expanduser(p))
if os.environ.get('PMI_DISK_PATH'): CFG['disk_path'] = os.environ['PMI_DISK_PATH']
if not pathlib.Path(CFG['disk_path']).exists(): CFG['disk_path'] = '/'
DB_PATH = STATE / 'pmi.duckdb'
TOKEN_FILE = ROOT / 'config' / 'runtime_token'
PAUSE_FLAG = STATE / 'PAUSED'
TMP = STATE / 'tmp'
EXPORTS = STATE / 'exports'
JOURNAL = STATE / 'journal'
GH_OUTBOX = STATE / 'github_outbox'
LOGS = STATE / 'logs'
FORBIDDEN = [str(exp(p)) for p in CFG['forbidden_path_prefixes']]
for d in (STATE, TMP, EXPORTS, JOURNAL, GH_OUTBOX, LOGS):
    d.mkdir(parents=True, exist_ok=True)
