"""The 13 modules as scheduled jobs. n8n calls POST /module/<NAME>; each module runs at most once at a time (anti-overlap)."""
import json, time, threading, secrets, traceback, datetime
from . import db, analysis, collect, features, runner, protocol, net, experiments
from .config import CFG, PAUSE_FLAG, GH_OUTBOX
_LOCKS = {}; _SEM = threading.BoundedSemaphore(int(CFG['worker_threads']))
HEAVY = {'MARKET_DISCOVERY', 'LIVE_MONITOR', 'EXTERNAL_RESEARCH', 'WALLET_FORENSICS', 'BACKTEST_ENGINE', 'REPLICATION_ENGINE'}
def _lisbon_now():
    try:
        from zoneinfo import ZoneInfo; return datetime.datetime.now(ZoneInfo('Europe/Lisbon'))
    except Exception: return datetime.datetime.utcnow()
def orchestrate():
    out = {'missions': []}
    for _ in range(3):
        r = runner.process_next()
        if r.get('idle'): break
        out['missions'].append(r)
    if out['missions']: out['cleanup_after_mission'] = analysis.storage_cleanup(dry_run=False)['tmp_files_deleted']
    out['local_experiments'] = experiments.tick()
    now = _lisbon_now(); day = now.strftime('%Y-%m-%d'); week = now.strftime('%G-W%V')
    if now.hour >= 7 and db.get_cp('report.daily') != day:
        rep = analysis.daily_report()
        protocol.outbox_put('DAILY_REPORT', protocol.subject('DAILY_REPORT', date=day), rep, dedupe_key='daily:' + day); db.set_cp('report.daily', day); out['daily'] = True
    if now.weekday() == 0 and now.hour >= 8 and db.get_cp('report.weekly') != week:
        rep = analysis.weekly_report()
        protocol.outbox_put('WEEKLY_REPORT', protocol.subject('WEEKLY_REPORT', week=week), rep, dedupe_key='weekly:' + week)
        protocol.outbox_put('STORAGE_REPORT', protocol.subject('STORAGE_REPORT', week=week), analysis.storage_report(), dedupe_key='storage:' + week)
        db.set_cp('report.weekly', week); out['weekly'] = True
    return out
def forensics_job():
    rows = db.qd("""SELECT a.alert_id, a.wallet, a.first_ts FROM alerts a WHERE a.alert_id NOT IN (SELECT substr(name, 10) FROM checkpoints WHERE name LIKE 'funding.%') ORDER BY a.first_ts DESC LIMIT 3""")
    out = []
    for r in rows:
        try:
            f = collect.funding(r['wallet'], r['first_ts'], window_hours=72)
            db.set_cp('funding.' + r['alert_id'], json.dumps({'n_in': len(f['transfers_in']), 'last_in_ts': f['transfers_in'][-1]['ts'] if f['transfers_in'] else None,
                                                             'funders': sorted({x['from'] for x in f['transfers_in']})[:10], 'complete': f['complete_window']}))
            out.append({'alert_id': r['alert_id'], 'n_in': len(f['transfers_in']), 'rpc_calls': f['rpc_calls']})
        except Exception as e: out.append({'alert_id': r['alert_id'], 'error': str(e)[:200]})
    return {'funding_checked': out}
def replication_job():
    rows = db.qd("SELECT alert_id, wallet, condition_id FROM alerts WHERE created_utc >= ? ORDER BY created_utc DESC LIMIT 5",
                 [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - 7 * 86400))])
    out = []
    for r in rows:
        try:
            p = analysis.reconstruct_position(r['wallet'], r['condition_id'], max_pages=2)
            out.append({'alert_id': r['alert_id'], 'positions': {k: {kk: v[kk] for kk in ('bought_usd', 'avg_entry_price', 'shares_held_est', 'net_pnl_est_usd')} for k, v in p['positions'].items()}})
        except Exception as e: out.append({'alert_id': r['alert_id'], 'error': str(e)[:200]})
    return {'alert_positions': out}
def health_job():
    issues = []
    free = analysis.disk_free_gib()
    if free < CFG['min_free_gib_all']: issues.append(('DISK_LOW', f'free {free} GiB < {CFG["min_free_gib_all"]}'))
    for name, url in (('data_api', CFG['apis']['data'] + '/v2/status'), ('gamma', CFG['apis']['gamma'] + '/markets?limit=1')):
        try: net.get(url)
        except Exception as e: issues.append(('API_DOWN', f'{name}: {str(e)[:150]}'))
    stuck = db.q("SELECT count(*) FROM outbox WHERE status='PENDING' AND created_utc < ?", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - 3600))])[0][0]
    if stuck: issues.append(('OUTBOX_STUCK', f'{stuck} messages pending > 1h (Gmail send node?)'))
    errs = db.q("SELECT count(*) FROM errors WHERE ts >= ?", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - 3600))])[0][0]
    if errs >= 10: issues.append(('ERROR_RATE', f'{errs} errors in the last hour'))
    rep = analysis.storage_report()
    if rep['over_permanent_limit'] or rep['over_tmp_limit']: issues.append(('STORAGE_LIMIT', json.dumps({k: rep[k] for k in ('state_total_mb', 'tmp_mb')})))
    day = time.strftime('%Y-%m-%d', time.gmtime())
    for code, msg in issues:
        protocol.outbox_put('ERROR', protocol.subject('ERROR', code=code, status='SUSPENDED' if code == 'DISK_LOW' else 'BLOCKED'),
                            {'protocol': protocol.PROTOCOL, 'type': 'ERROR', 'error_code': code, 'message': msg, 'generated_utc': db.now_utc(),
                             'decision_needed': 'Lire et décider (pause, réduction de fréquence, nettoyage).', 'options': ['resume', 'reduce_scope', 'pause']},
                            dedupe_key=f'err:{code}:{day}')
    return {'ok': not issues, 'issues': issues, 'disk_free_gib': free}
def validation_job():
    return {'resolution': analysis.resolve_markets(), 'paper': analysis.paper_report()}
def feature_job():
    return {'leak_audit': features.leak_audit()}
def github_job():
    flag = GH_OUTBOX / '.sync_request'; flag.write_text(db.now_utc())
    from . import docs_pack
    out = analysis.github_status()
    try: out['docs'] = docs_pack.github_watch()
    except Exception as e: out['docs_error'] = str(e)[:200]
    return out
MODULES = {
    'MASTER_ORCHESTRATOR': orchestrate,
    'MARKET_DISCOVERY': lambda: collect.discover(),
    'LIVE_MONITOR': lambda: analysis.monitor_run(),
    'EXTERNAL_RESEARCH': lambda: analysis.research_collect(),
    'REPLICATION_ENGINE': replication_job,
    'WALLET_FORENSICS': forensics_job,
    'FEATURE_ENGINE': feature_job,
    'BACKTEST_ENGINE': lambda: analysis.backtest(),
    'PROSPECTIVE_VALIDATION': validation_job,
    'GMAIL_BRIDGE': lambda: {'outbox': db.qd("SELECT status, count(*) n FROM outbox GROUP BY 1")},
    'GITHUB_SYNC': github_job,
    'STORAGE_CLEANUP': lambda: analysis.storage_cleanup(dry_run=False),
    'HEALTHCHECK': health_job,
}
def run(name, wait=False):
    if name not in MODULES: return 404, {'error': 'unknown module'}
    if PAUSE_FLAG.exists() and name not in ('HEALTHCHECK', 'GMAIL_BRIDGE', 'STORAGE_CLEANUP'): return 200, {'module': name, 'status': 'PAUSED'}
    if name in HEAVY and analysis.disk_free_gib() < CFG['min_free_gib_heavy']:
        return 200, {'module': name, 'status': 'SKIPPED_DISK_LOW', 'disk_free_gib': analysis.disk_free_gib()}
    lk = _LOCKS.setdefault(name, threading.Lock())
    if not lk.acquire(blocking=False): return 200, {'module': name, 'status': 'ALREADY_RUNNING'}
    rid = 'J-' + secrets.token_hex(6)
    def job():
        st, summ = 'OK', None
        with _SEM:
            db.q("INSERT INTO module_runs VALUES (?,?,?,?,?,?)", [rid, name, db.now_utc(), None, 'RUNNING', None])
            try: summ = MODULES[name]()
            except Exception as e:
                st = 'ERROR'; summ = {'error': f'{type(e).__name__}: {str(e)[:500]}'}; db.log_error(name, 'MODULE', traceback.format_exc()[-1500:])
            finally:
                db.q("UPDATE module_runs SET finished_utc=?, status=?, summary=? WHERE run_id=?", [db.now_utc(), st, json.dumps(summ, default=str)[:20000], rid])
                lk.release()
        return st, summ
    if wait:
        st, summ = job(); return 200, {'module': name, 'run_id': rid, 'status': st, 'summary': summ}
    threading.Thread(target=job, daemon=True).start()
    return 202, {'module': name, 'run_id': rid, 'status': 'STARTED'}
