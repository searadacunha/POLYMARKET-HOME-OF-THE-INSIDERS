"""Mission intake (validation chain) and execution with per-step checkpoints (resume after interruption)."""
import json, time, hmac, hashlib, threading, traceback
import jsonschema
from . import db, protocol, analysis, features, collect, net, VERSION, MODEL_VERSION
from .config import CFG, PAUSE_FLAG, ROOT
from .ops import OPS
_SCHEMA = None; _VALIDATOR = None
def validator():
    global _SCHEMA, _VALIDATOR
    if _VALIDATOR is None:
        _SCHEMA = protocol.mission_schema(); _VALIDATOR = jsonschema.Draft202012Validator(_SCHEMA)
    return _VALIDATOR
def _reject(mkey, code, msg, mission=None, notify=True, details=None):
    db.q("INSERT INTO seen_messages VALUES (?,?,?,?) ON CONFLICT DO NOTHING", [mkey, db.now_utc(), 'REJECTED:' + code, msg[:500]])
    if notify:
        obj = {'protocol': protocol.PROTOCOL, 'type': 'VALIDATION', 'status': 'REJECTED', 'error_code': code, 'message': msg[:1500],
               'mission_id': (mission or {}).get('mission_id'), 'cycle_id': (mission or {}).get('cycle_id'), 'details': details, 'generated_utc': db.now_utc(),
               'decision_needed': 'Corriger la MISSION et la renvoyer (même mission_id/cycle_id si rejet avant acceptation).'}
        protocol.outbox_put('VALIDATION', protocol.subject('VALIDATION', mission=obj['mission_id'], cycle=obj['cycle_id'], status='REJECTED', code=code), obj,
                            dedupe_key=f'val:{mkey}')
    return {'accepted': False, 'code': code, 'message': msg}
def ingest(item):
    r = _ingest(item)
    # label/archive only authentic owner messages (provenance passed); never spam, never delete
    r['label'] = r.get('code') not in ('ALREADY_SEEN', 'IGNORED_NOT_MISSION', 'SENDER_NOT_ALLOWED', 'REPLY_TO_MISMATCH', 'AUTH_RESULTS_FAIL', 'PROVENANCE_INSUFFICIENT')
    r['gmail_id'] = item.get('id')
    return r
def _ingest(item):
    """item = n8n Gmail Trigger JSON (simple=false). Order: type → provenance → block → forbidden → schema → hmac → dedupe → chain → refs."""
    mkey = str(item.get('id') or item.get('messageId') or hashlib.sha256(json.dumps(item, sort_keys=True, default=str).encode()).hexdigest())
    if db.q("SELECT 1 FROM seen_messages WHERE message_key=?", [mkey]): return {'accepted': False, 'code': 'ALREADY_SEEN'}
    subj = item.get('subject') or ''
    ps = protocol.parse_subject(subj)
    if not ps or ps['type'] != 'MISSION':
        db.q("INSERT INTO seen_messages VALUES (?,?,?,?) ON CONFLICT DO NOTHING", [mkey, db.now_utc(), 'IGNORED_NOT_MISSION', subj[:200]])
        return {'accepted': False, 'code': 'IGNORED_NOT_MISSION'}
    ok, code, sender = protocol.provenance(item)
    if not ok:
        # Unknown sender: silent. Owner address without SENT proof: notify owner only (at most once per message).
        return _reject(mkey, code, f'provenance refused ({code})', notify=(code in ('PROVENANCE_INSUFFICIENT', 'REPLY_TO_MISMATCH', 'AUTH_RESULTS_FAIL') and sender in [a.lower() for a in CFG['allowed_senders']]))
    text = protocol.text_of(item)
    obj, err = protocol.extract_block(text)
    if err: return _reject(mkey, 'SCHEMA_INVALID', err)
    raw = text[text.find(protocol.BEGIN) + len(protocol.BEGIN):text.find(protocol.END)]
    bad = protocol.forbidden(raw)
    if bad: return _reject(mkey, 'FORBIDDEN_CONTENT', f'forbidden pattern: {bad}', obj)
    errs = sorted(validator().iter_errors(obj), key=lambda e: list(e.path))
    if errs:
        unknown = [s.get('operation') for s in (obj.get('steps') or []) if isinstance(s, dict) and s.get('operation') not in OPS]
        if unknown: return _reject(mkey, 'UNKNOWN_OPERATION', f'operations not in allowlist: {unknown}', obj)
        return _reject(mkey, 'SCHEMA_INVALID', '; '.join(f"{'/'.join(map(str, e.path))}: {e.message}"[:300] for e in errs[:5]), obj)
    if obj.get('status') == 'NEW' and not obj['steps']: return _reject(mkey, 'SCHEMA_INVALID', 'NEW mission without steps', obj)
    if CFG.get('require_hmac'):
        key = (ROOT / 'config' / 'mission_hmac_key').read_text().strip().encode()
        body = dict(obj); sig = (body.pop('auth', None) or {}).get('hmac_sha256', '')
        if not hmac.compare_digest(hmac.new(key, protocol.canonical(body).encode(), hashlib.sha256).hexdigest(), sig):
            return _reject(mkey, 'HMAC_INVALID', 'mission signature invalid', obj)
    mid, cyc = obj['mission_id'], obj['cycle_id']
    tsha = protocol.sha256(protocol.canonical(obj))
    prev = db.qd("SELECT * FROM missions WHERE mission_id=? ORDER BY cycle_id DESC LIMIT 1", [mid])
    same = db.qd("SELECT task_sha256 FROM missions WHERE mission_id=? AND cycle_id=?", [mid, cyc])
    if same:
        if same[0]['task_sha256'] == tsha:
            db.q("INSERT INTO seen_messages VALUES (?,?,?,?) ON CONFLICT DO NOTHING", [mkey, db.now_utc(), 'DUPLICATE_SILENT', mid])
            return {'accepted': False, 'code': 'DUPLICATE_SILENT'}
        return _reject(mkey, 'DUPLICATE_MISSION', f'{mid} cycle {cyc} already received with different content', obj)
    if not prev:
        if cyc != 1: return _reject(mkey, 'CYCLE_GAP', 'unknown mission must start at cycle 1', obj)
        if obj.get('in_reply_to'): return _reject(mkey, 'RESULT_REF_MISMATCH', 'cycle 1 must not carry in_reply_to', obj)
        pm = obj.get('previous_mission_id')
        if pm and not db.q("SELECT 1 FROM missions WHERE mission_id=?", [pm]): return _reject(mkey, 'PREVIOUS_MISSION_UNKNOWN', f'{pm} unknown', obj)
    else:
        last = prev[0]
        if last['status'] == 'CANCELLED': return _reject(mkey, 'MISSION_CANCELLED', 'mission is cancelled', obj)
        if cyc <= last['cycle_id']: return _reject(mkey, 'STALE_CYCLE', f"last cycle is {last['cycle_id']}", obj)
        if cyc > last['cycle_id'] + 1: return _reject(mkey, 'CYCLE_GAP', f"expected cycle {last['cycle_id'] + 1}", obj)
        if not last['result_id']: return _reject(mkey, 'RESULT_PENDING', 'previous cycle has no RESULTS yet', obj)
        ir = obj.get('in_reply_to') or {}
        if not ir: return _reject(mkey, 'MISSING_RESULT_REF', 'cycle >= 2 requires in_reply_to', obj)
        if ir.get('mission_id') != mid or ir.get('cycle_id') != last['cycle_id'] or ir.get('result_id') != last['result_id']:
            return _reject(mkey, 'RESULT_REF_MISMATCH', 'in_reply_to does not match the last RESULTS', obj)
    status = 'QUEUED' if obj['status'] == 'NEW' else 'CANCELLED'
    db.q("INSERT INTO missions VALUES (?,?,?,?,?,?,?,?,?,?,?)", [mid, cyc, status, tsha, mkey, db.now_utc(), None, obj.get('previous_mission_id'), json.dumps(obj), None, None])
    db.q("INSERT INTO seen_messages VALUES (?,?,?,?) ON CONFLICT DO NOTHING", [mkey, db.now_utc(), 'ACCEPTED', f'{mid}/{cyc}'])
    val = {'protocol': protocol.PROTOCOL, 'type': 'VALIDATION', 'status': 'ACCEPTED', 'mission_id': mid, 'cycle_id': cyc, 'task_sha256': tsha,
           'steps': [s['operation'] for s in obj['steps']], 'generated_utc': db.now_utc()}
    protocol.outbox_put('VALIDATION', protocol.subject('VALIDATION', mission=mid, cycle=cyc, status='ACCEPTED'), val, dedupe_key=f'val:{mkey}')
    if status == 'CANCELLED': finish(mid, cyc, obj, [], 'CANCELLED', 'mission cancelled by GPT')
    return {'accepted': True, 'mission_id': mid, 'cycle_id': cyc, 'status': status}
def _trunc(x, n=6000):
    s = json.dumps(x, default=str, ensure_ascii=False)
    return (json.loads(s), False) if len(s) <= n else (s[:n], True)
def finish(mid, cyc, obj, steps, status, summary):
    rid = protocol.new_result_id()
    res = {'protocol': protocol.PROTOCOL, 'type': 'RESULTS', 'mission_id': mid, 'cycle_id': cyc, 'next_cycle_id': cyc + 1, 'status': status,
           'result_id': rid, 'previous_mission_id': obj.get('previous_mission_id'), 'generated_utc': db.now_utc(),
           'task_sha256': protocol.sha256(protocol.canonical(obj)), 'objective': obj.get('objective'), 'dataset': obj.get('dataset'),
           'method': obj.get('method'), 'parameters': obj.get('parameters'), 'success_criteria': obj.get('success_criteria'),
           'summary': summary, 'steps': steps, 'hypotheses_received': obj.get('hypotheses', []), 'github_ref': obj.get('github_ref'),
           'allowed_verdicts': protocol.VERDICTS, 'case_verdicts': protocol.CASE_VERDICTS,
           'resources': {'disk_free_gib': analysis.disk_free_gib(), 'http': dict(net.STATS), 'paused': PAUSE_FLAG.exists()},
           'runtime_version': VERSION, 'model_version': MODEL_VERSION}
    full = json.dumps(res, default=str, ensure_ascii=False)
    from .config import EXPORTS
    (EXPORTS / 'missions').mkdir(exist_ok=True)
    fn = EXPORTS / 'missions' / f'{mid}_c{cyc}_{rid}.json'; fn.write_text(full)
    res['full_result_file'] = {'path': f'state/exports/missions/{fn.name}', 'sha256': hashlib.sha256(full.encode()).hexdigest(), 'bytes': len(full.encode())}
    try:
        res['github_staged'] = analysis.github_stage(f'missions/{mid}_cycle{cyc}.json', json.dumps(res, default=str, ensure_ascii=False, indent=1))
    except Exception as e: res['github_staged'] = {'error': str(e)[:200]}
    db.q("UPDATE missions SET status=?, result_id=?, result=?, finished_utc=? WHERE mission_id=? AND cycle_id=?", [status, rid, full[:200000], db.now_utc(), mid, cyc])
    protocol.outbox_put('RESULTS', protocol.subject('RESULTS', mission=mid, cycle=cyc, status=status), res, dedupe_key=f'res:{mid}:{cyc}')
    return res
_RUN_LOCK = threading.Lock()
def process_next():
    if PAUSE_FLAG.exists(): return {'idle': True, 'paused': True}
    if not _RUN_LOCK.acquire(blocking=False): return {'idle': True, 'busy': True}
    try:
        m = db.qd("SELECT * FROM missions WHERE status IN ('QUEUED','RUNNING') ORDER BY received_utc LIMIT 1")
        if not m: return {'idle': True}
        m = m[0]; obj = json.loads(m['payload']); mid, cyc = m['mission_id'], m['cycle_id']
        db.q("UPDATE missions SET status='RUNNING' WHERE mission_id=? AND cycle_id=?", [mid, cyc])
        steps_out = []
        for st in obj['steps']:
            done = db.qd("SELECT * FROM mission_steps WHERE mission_id=? AND cycle_id=? AND step_id=?", [mid, cyc, st['step_id']])
            if done:
                r = done[0]; steps_out.append({'step_id': st['step_id'], 'operation': st['operation'], 'status': r['status'], 'resumed': True,
                                               'result': json.loads(r['result']), 'elapsed_s': r['elapsed_s']}); continue
            heavy = st['operation'] in ('market.discover', 'trades.fetch', 'monitor.run', 'wallet.funding', 'replication.case', 'research.collect', 'backtest.run')
            if heavy and analysis.disk_free_gib() < CFG['min_free_gib_heavy']:
                status, result = 'SKIPPED_DISK_LOW', {'disk_free_gib': analysis.disk_free_gib()}; el = 0
            else:
                t0 = time.time()
                try: result = OPS[st['operation']]['fn'](st.get('params') or {}); status = 'OK'
                except Exception as e: result = {'error': f'{type(e).__name__}: {str(e)[:500]}'}; status = 'ERROR'
                el = round(time.time() - t0, 2)
            res_t, trunc = _trunc(result)
            db.q("INSERT INTO mission_steps VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING", [mid, cyc, st['step_id'], status, json.dumps(res_t, default=str), el, db.now_utc()])
            steps_out.append({'step_id': st['step_id'], 'operation': st['operation'], 'status': status, 'result': res_t, 'result_truncated': trunc,
                              'elapsed_s': el, 'purpose': st.get('purpose'), 'hypothesis_id': st.get('hypothesis_id')})
        ok = sum(1 for s in steps_out if s['status'] == 'OK')
        status = 'COMPLETED' if ok == len(steps_out) else ('PARTIAL' if ok else 'FAILED')
        finish(mid, cyc, obj, steps_out, status, f'{ok}/{len(steps_out)} steps OK')
        return {'idle': False, 'mission_id': mid, 'cycle_id': cyc, 'status': status}
    finally:
        _RUN_LOCK.release()
def status():
    return {'runtime_version': VERSION, 'model_version': MODEL_VERSION, 'paused': PAUSE_FLAG.exists(), 'disk_free_gib': analysis.disk_free_gib(),
            'missions': db.qd("SELECT status, count(*) n FROM missions GROUP BY 1"), 'outbox': db.qd("SELECT status, count(*) n FROM outbox GROUP BY 1"),
            'markets': db.q("SELECT count(*) FROM markets")[0][0], 'watch': db.q("SELECT count(*) FROM markets WHERE watch")[0][0],
            'trades': db.q("SELECT count(*) FROM trades")[0][0], 'entries': db.q("SELECT count(*) FROM entries")[0][0],
            'alerts': db.q("SELECT count(*) FROM alerts")[0][0], 'publications': db.q("SELECT count(*) FROM publications")[0][0],
            'last_errors': db.qd("SELECT * FROM errors ORDER BY ts DESC LIMIT 5"),
            'module_last_runs': db.qd("SELECT module, max(finished_utc) last, arg_max(status, finished_utc) status FROM module_runs GROUP BY 1")}
