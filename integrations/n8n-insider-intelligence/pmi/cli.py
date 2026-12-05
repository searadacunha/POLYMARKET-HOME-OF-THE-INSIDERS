"""pmictl: local operator commands (no email path reaches these)."""
import sys, json, secrets, os, urllib.request
from .config import CFG, TOKEN_FILE, PAUSE_FLAG, STATE, ROOT
def _call(method, path, body=None):
    tok = TOKEN_FILE.read_text().strip()
    req = urllib.request.Request(f"http://127.0.0.1:{CFG['listen']['port']}{path}", data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={'X-PMI-Token': tok, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=600) as r: return json.loads(r.read())
def main(argv):
    cmd = argv[0] if argv else 'status'
    if cmd == 'init':
        if not TOKEN_FILE.exists():
            TOKEN_FILE.write_text(secrets.token_urlsafe(32)); os.chmod(TOKEN_FILE, 0o600)
        print(json.dumps({'token_file': str(TOKEN_FILE), 'state': str(STATE)})); return
    if cmd == 'pause': PAUSE_FLAG.write_text('paused by operator'); print('paused'); return
    if cmd == 'resume':
        if PAUSE_FLAG.exists(): PAUSE_FLAG.unlink()
        print('resumed'); return
    if cmd == 'status': print(json.dumps(_call('GET', '/status'), indent=1, default=str)); return
    if cmd == 'run': print(json.dumps(_call('POST', f'/module/{argv[1]}?wait=1', {}), indent=1, default=str)[:20000]); return
    if cmd == 'outbox':
        from . import db; print(json.dumps(db.qd("SELECT msg_id,type,subject,status,created_utc,sent_utc FROM outbox ORDER BY created_utc DESC LIMIT 30"), indent=1)); return
    if cmd == 'journal-verify':
        from . import journal; print(json.dumps(journal.verify())); return
    if cmd == 'catalogue':
        from .ops import catalogue; print(json.dumps(catalogue(), indent=1)); return
    if cmd == 'schema':
        from .protocol import mission_schema; print(json.dumps(mission_schema(), indent=1)); return
    print('usage: pmictl init|status|run MODULE|pause|resume|outbox|journal-verify|catalogue|schema'); sys.exit(2)
if __name__ == '__main__': main(sys.argv[1:])
