"""Local HTTP bridge for n8n (127.0.0.1 only, X-PMI-Token header). Owns the DuckDB file."""
import json, hmac, threading, sys, signal, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from .config import CFG, TOKEN_FILE
from . import runner, modules, db, protocol
from .secrets_guard import scrub
TOKEN = TOKEN_FILE.read_text().strip()
class H(BaseHTTPRequestHandler):
    server_version = 'pmi/1'
    def log_message(self, *a): pass
    def _send(self, code, obj):
        b = scrub(json.dumps(obj, default=str, ensure_ascii=False)).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def _auth(self):
        return self.client_address[0] in ('127.0.0.1', '::1') and hmac.compare_digest(self.headers.get('X-PMI-Token', ''), TOKEN)
    def _body(self):
        n = int(self.headers.get('Content-Length', '0'))
        if n > 400_000: raise ValueError('body too large')
        return json.loads(self.rfile.read(n) or b'{}')
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); qs = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/health': return self._send(200, {'ok': True, 'service': 'polymarket-insider-runtime'})
        if not self._auth(): return self._send(401, {'error': 'unauthorized'})
        try:
            if u.path == '/status': return self._send(200, runner.status())
            if u.path == '/outbox':
                db.set_cp('bridge.last_outbox_poll', db.now_utc())
                lim = min(int(qs.get('limit', 10)), 20)
                with db.LOCK:
                    db.q("UPDATE outbox SET status='PENDING' WHERE status='LEASED' AND sent_utc < ?", [db.ts_utc(db.now_ts() - 900)])
                    msgs = db.qd("SELECT msg_id, type, subject, body, to_addr AS \"to\" FROM outbox WHERE status='PENDING' ORDER BY created_utc LIMIT ?", [lim])
                    for m in msgs: db.q("UPDATE outbox SET status='LEASED', sent_utc=? WHERE msg_id=?", [db.now_utc(), m['msg_id']])
                return self._send(200, {'messages': msgs})
            if u.path.startswith('/module/') and u.path.endswith('/last'):
                name = u.path.split('/')[2]
                return self._send(200, {'runs': db.qd("SELECT * FROM module_runs WHERE module=? ORDER BY started_utc DESC LIMIT 3", [name])})
            return self._send(404, {'error': 'not found'})
        except Exception as e: return self._send(500, {'error': f'{type(e).__name__}: {e}'})
    def do_POST(self):
        u = urllib.parse.urlparse(self.path); qs = dict(urllib.parse.parse_qsl(u.query))
        if not self._auth(): return self._send(401, {'error': 'unauthorized'})
        try:
            body = self._body()
            if u.path == '/ingest':
                items = body if isinstance(body, list) else [body]
                db.set_cp('bridge.last_ingest', db.now_utc())
                res = [runner.ingest(it) for it in items]
                if any(r.get('accepted') for r in res): threading.Thread(target=lambda: modules.run('MASTER_ORCHESTRATOR'), daemon=True).start()
                out = {'results': res}
                if len(res) == 1: out.update(label=bool(res[0].get('label')), gmail_id=res[0].get('gmail_id'), code=res[0].get('code'), accepted=res[0].get('accepted'))
                return self._send(200, out)
            if u.path == '/outbox/ack':
                mid = body.get('msg_id')
                if body.get('error'):
                    db.q("UPDATE outbox SET attempts=attempts+1, error=?, status=CASE WHEN attempts+1>=3 THEN 'ERROR' ELSE 'PENDING' END WHERE msg_id=? AND status<>'SENT'", [str(body['error'])[:500], mid])
                else:
                    db.q("UPDATE outbox SET status='SENT', sent_utc=?, gmail_id=? WHERE msg_id=?", [db.now_utc(), body.get('gmail_id'), mid])
                return self._send(200, {'ok': True, 'msg_id': mid})
            if u.path.startswith('/action/'):
                from . import chain, docs_pack
                act = u.path.split('/')[2]
                if act == 'diagnostic': r = chain.diagnostic(queue=qs.get('send') == '1'); return self._send(200, r)
                if act == 'docs_check': return self._send(200, docs_pack.check())
                if act == 'protocol_pack': return self._send(200, docs_pack.send_pack(qs.get('reason', 'on_demand')))
                return self._send(404, {'error': 'unknown action'})
            if u.path.startswith('/module/'):
                name = u.path.split('/')[2].upper().replace('POLYMARKET_', '')
                code, obj = modules.run(name, wait=qs.get('wait') == '1')
                return self._send(code, obj)
            return self._send(404, {'error': 'not found'})
        except Exception as e:
            db.log_error('SERVER', 'INTERNAL', f'{type(e).__name__}: {e}')
            return self._send(500, {'error': f'{type(e).__name__}: {e}'})
def main():
    db.con()
    # runs cut by a restart: mark them, missions resume from their per-step checkpoints
    db.q("UPDATE module_runs SET status='INTERRUPTED', finished_utc=? WHERE status='RUNNING'", [db.now_utc()])
    srv = ThreadingHTTPServer((CFG['listen']['host'], int(CFG['listen']['port'])), H)
    def stop(*a):
        threading.Thread(target=srv.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    print(f"pmi listening on {CFG['listen']['host']}:{CFG['listen']['port']}", flush=True)
    srv.serve_forever(); db.close()
if __name__ == '__main__': main()
