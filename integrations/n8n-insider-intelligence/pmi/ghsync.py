"""GitHub sync job (separate launchd agent). Pushes staged result files to ONE dedicated branch and ONE path prefix via `gh api`
(Contents API: no clone, no force push, never main). Deletes a local staged file only after the remote copy's SHA-256 is verified."""
import json, base64, hashlib, subprocess, sys, time, os, pathlib
from .config import CFG, GH_OUTBOX, TMP, exp
G = CFG['github']; GH = str(exp(G['gh_bin']))
def gh(args, input_obj=None):
    inp = None
    if input_obj is not None:
        f = TMP / f'gh_{os.getpid()}_{time.time_ns()}.json'; f.write_text(json.dumps(input_obj)); args = args + ['--input', str(f)]; inp = f
    try:
        r = subprocess.run([GH, 'api'] + args, capture_output=True, text=True, timeout=120)
    finally:
        if inp and inp.exists(): inp.unlink()
    if r.returncode != 0: raise RuntimeError((r.stderr or r.stdout)[:400])
    return json.loads(r.stdout) if r.stdout.strip() else {}
def sync(max_files=30):
    if G['branch'] in ('main', 'master') or not G['path_prefix'].startswith('integrations/n8n-insider-intelligence/'):
        raise SystemExit('refusing: protected branch or path')
    repo, br = G['repo'], G['branch']
    gh([f'repos/{repo}/git/ref/heads/{br}'])  # must already exist (created at install); never created here
    files = sorted(p for p in GH_OUTBOX.rglob('*') if p.is_file() and not any(part.startswith('.') for part in p.relative_to(GH_OUTBOX).parts))[:max_files]
    done = []
    for p in files:
        rel = str(p.relative_to(GH_OUTBOX)); path = G['path_prefix'] + rel
        data = p.read_bytes(); local_sha = hashlib.sha256(data).hexdigest()
        try: cur = gh([f'repos/{repo}/contents/{path}?ref={br}'])
        except RuntimeError: cur = None
        if cur and base64.b64decode(cur.get('content', '')) == data:
            p.unlink(); done.append({'path': path, 'status': 'ALREADY_IDENTICAL'}); continue
        body = {'message': f'n8n-insider-intelligence: {rel} (automated, GPT-driven research log)', 'branch': br,
                'content': base64.b64encode(data).decode()}
        if cur and cur.get('sha'): body['sha'] = cur['sha']
        res = gh(['-X', 'PUT', f'repos/{repo}/contents/{path}'], body)
        chk = gh([f'repos/{repo}/contents/{path}?ref={br}'])
        if hashlib.sha256(base64.b64decode(chk.get('content', ''))).hexdigest() == local_sha:
            p.unlink(); done.append({'path': path, 'status': 'PUSHED_VERIFIED', 'commit': res.get('commit', {}).get('sha'), 'sha256': local_sha})
        else: done.append({'path': path, 'status': 'VERIFY_FAILED_KEPT_LOCAL'})
    st = {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'branch': br, 'results': done}
    (GH_OUTBOX / '.sync_state.json').write_text(json.dumps(st, indent=1))
    rq = GH_OUTBOX / '.sync_request'
    if rq.exists(): rq.unlink()
    return st
if __name__ == '__main__':
    print(json.dumps(sync(), indent=1))
