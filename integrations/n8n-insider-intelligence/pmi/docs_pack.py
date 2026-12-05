"""GPT-facing protocol documents: GitHub availability check + Gmail fallback pack (last verified version, SHA-256).
Mission validation never depends on GitHub: the runtime validates against its local schema (protocol.mission_schema)."""
import json, time, hashlib
from . import db, net, protocol
from .config import CFG, ROOT
G = CFG['github']
ROOT_PREFIX = 'integrations/n8n-insider-intelligence/'
DOCS = {'INSTRUCTIONS_CHATGPT.md': 'chatgpt/INSTRUCTIONS_CHATGPT.md', 'CATALOGUE.md': 'CATALOGUE.md', 'PROTOCOL.md': 'PROTOCOL.md',
        'polymarket_n8n_mission.schema.json': 'protocol/polymarket_n8n_mission.schema.json',
        'mission_parallel.json': 'protocol/examples/mission_parallel.json'}
def raw_url(rel, ref=None):
    return f"https://raw.githubusercontent.com/{G['repo']}/{ref or 'refs/heads/' + G['branch']}/{ROOT_PREFIX}{rel}"
def blob_url(rel): return f"https://github.com/{G['repo']}/blob/{G['branch']}/{ROOT_PREFIX}{rel}"
def _local(rel):
    b = (ROOT / rel).read_bytes(); return b, hashlib.sha256(b).hexdigest()
def urls():
    return {n: {'raw': raw_url(r), 'web': blob_url(r), 'sha256_local': _local(r)[1]} for n, r in DOCS.items()}
def check():
    """Fetch each document from GitHub (raw) and compare with the local copy. Records the last verified state."""
    res, ok = {}, True
    head, berr = None, None
    try: head = net.get(f"https://api.github.com/repos/{G['repo']}/branches/{G['branch']}")['commit']['sha']
    except Exception as e: berr = str(e)[:200]   # raw branch URLs are still tried below
    for name, rel in DOCS.items():
        _, lsha = _local(rel); r = {'raw_url': raw_url(rel), 'sha256_local': lsha}
        # verify against the branch head commit (immutable URL, immune to the ~5 min raw CDN cache of branch URLs)
        if head: r['verified_url'] = raw_url(rel, ref=head)
        try:
            rb = net.get(r.get('verified_url') or raw_url(rel), accept='*/*', raw=True); r['sha256_github'] = hashlib.sha256(rb).hexdigest(); r['http'] = 200
        except Exception as e:
            r['http'] = getattr(e, 'code', None); r['error'] = str(e)[:160]
        r['match'] = r.get('sha256_github') == lsha; ok = ok and r['match']; res[name] = r
    state = {'utc': db.now_utc(), 'ok': ok, 'branch_head': head, 'branch_api_error': berr, 'files': res}
    db.set_cp('docs.github_check', json.dumps(state))
    if ok:
        db.set_cp('docs.verified', json.dumps({'utc': state['utc'], 'commit': head, 'sha256': {n: res[n]['sha256_local'] for n in DOCS}}))
    return state
def last_verified():
    v = db.get_cp('docs.verified'); return json.loads(v) if v else None
def send_pack(reason='on_demand', force=False):
    """Queue the documents by Gmail (2 messages, bodies under the size cap). Dedupe per content+reason+day unless force."""
    ver = last_verified() or {}
    files = {n: _local(r) for n, r in DOCS.items()}
    combo = hashlib.sha256(''.join(files[n][1] for n in DOCS).encode()).hexdigest()[:12]
    day = time.strftime('%Y-%m-%d', time.gmtime())
    groups = [['INSTRUCTIONS_CHATGPT.md', 'CATALOGUE.md', 'PROTOCOL.md', 'mission_parallel.json'], ['polymarket_n8n_mission.schema.json']]
    out = []
    for i, grp in enumerate(groups, 1):
        head = [f"Pack de secours du protocole POLYMARKET-N8N ({i}/{len(groups)}) — raison : {reason}.",
                "Contenu intégral des documents ci-dessous ; vérifier l'empreinte SHA-256 de chaque bloc (texte entre les lignes BEGIN et END, sans ces lignes, fins de ligne LF, encodage UTF-8 ; un client mail peut convertir en CRLF : normaliser avant de calculer).",
                f"Dernière vérification GitHub réussie : {ver.get('utc') or 'aucune'} (commit {ver.get('commit') or '—'}).",
                "Les missions restent validées localement par le runtime contre son schéma : aucune mission non conforme n'est exécutée, GitHub ou non.", '']
        for n in DOCS:
            vsha = (ver.get('sha256') or {}).get(n)
            head.append(f"- {n} : sha256 {files[n][1]} ; identique à la dernière version vérifiée sur GitHub : {'oui' if vsha == files[n][1] else 'NON VÉRIFIÉE'} ; URL brute : {raw_url(DOCS[n])}")
        body = '\n'.join(head) + '\n'
        for n in grp:
            body += f"\n===== BEGIN {n} sha256={files[n][1]} =====\n" + files[n][0].decode('utf-8') + f"===== END {n} =====\n"
        subj = protocol.subject('BOOTSTRAP', kind='PROTOCOL_PACK', part=f'{i}/{len(groups)}', sha=combo)
        key = None if force else f'pack:{combo}:{reason}:{day}:{i}'
        out.append(protocol.outbox_put('BOOTSTRAP', subj, text=body, dedupe_key=key))
    return {'queued': out, 'pack_sha12': combo, 'files': {n: files[n][1] for n in DOCS}, 'last_verified': ver or None}
def github_watch():
    """Called by GITHUB_SYNC: if GitHub cannot serve the verified documents, send the pack (once a day) and an ERROR."""
    st = check()
    fails = 0 if st['ok'] else int(db.get_cp('docs.fail_count', '0')) + 1
    db.set_cp('docs.fail_count', fails)
    if fails >= 2:   # two consecutive failed checks (30 min apart): avoids false alarms from raw.githubusercontent cache right after a push
        day = time.strftime('%Y-%m-%d', time.gmtime())
        bad = {k: (v.get('http'), v.get('match')) for k, v in st['files'].items()}
        protocol.outbox_put('ERROR', protocol.subject('ERROR', code='GITHUB_DOCS_UNAVAILABLE', status='FALLBACK_SENT'),
                            {'protocol': protocol.PROTOCOL, 'type': 'ERROR', 'error_code': 'GITHUB_DOCS_UNAVAILABLE', 'files': bad, 'generated_utc': db.now_utc(),
                             'message': 'Documents GitHub indisponibles ou différents : le pack de secours (BOOTSTRAP kind=PROTOCOL_PACK) est envoyé par Gmail.',
                             'decision_needed': 'Utiliser le pack Gmail tant que GitHub est indisponible.'}, dedupe_key=f'err:GITHUB_DOCS_UNAVAILABLE:{day}')
        st['pack'] = send_pack('github_unavailable')
    return {'ok': st['ok'], 'branch_head': st['branch_head'], 'mismatch': [k for k, v in st['files'].items() if not v.get('match')]}
