"""Mission-chain diagnostic: distinguishes 'waiting for GPT' (normal) from a technical fault, with evidence."""
import json, time
from . import db, protocol, VERSION, MODEL_VERSION
from .config import CFG
def _ts(utc):
    import calendar
    try: return calendar.timegm(time.strptime(utc[:19], '%Y-%m-%dT%H:%M:%S'))
    except Exception: return None
def state():
    now = time.time()
    ms = db.qd("SELECT mission_id, cycle_id, status, received_utc, finished_utc, result_id FROM missions ORDER BY received_utc")
    pending = [m for m in ms if m['status'] in ('QUEUED', 'RUNNING')]
    last = {}
    for m in ms: last[m['mission_id']] = m
    awaiting = [{'mission_id': k, 'last_cycle': v['cycle_id'], 'last_status': v['status'], 'next_cycle_id': v['cycle_id'] + 1,
                 'in_reply_to': {'mission_id': k, 'cycle_id': v['cycle_id'], 'result_id': v['result_id']}} for k, v in last.items()
                if v['result_id'] and v['status'] not in ('QUEUED', 'RUNNING', 'CANCELLED')]
    last_rx = max([m['received_utc'] for m in ms] or [None], key=lambda x: x or '')
    sent = db.qd("SELECT type, max(sent_utc) last FROM outbox WHERE status='SENT' GROUP BY 1")
    last_results = next((r['last'] for r in sent if r['type'] == 'RESULTS'), None)
    poll = db.get_cp('bridge.last_outbox_poll'); ingest = db.get_cp('bridge.last_ingest')
    stuck = db.q("SELECT count(*) FROM outbox WHERE status IN ('PENDING','LEASED') AND created_utc < ?", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now - 1800))])[0][0]
    errs = db.qd("SELECT module, code, count(*) n, max(ts) last FROM errors WHERE ts >= ? GROUP BY 1,2", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now - 86400))])
    rejected = db.qd("SELECT first_seen_utc, disposition, detail FROM seen_messages WHERE disposition LIKE 'REJECTED:%' AND first_seen_utc >= ? ORDER BY 1 DESC LIMIT 10",
                     [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now - 7 * 86400))])
    poll_age = (now - _ts(poll)) / 60 if poll and _ts(poll) else None
    faults = []
    if poll_age is None or poll_age > 15: faults.append('N8N_BRIDGE_NOT_POLLING_OUTBOX')
    if stuck: faults.append('OUTBOX_STUCK')
    if pending and any(_ts(m['received_utc']) and now - _ts(m['received_utc']) > 3600 for m in pending): faults.append('MISSION_RUNNING_TOO_LONG')
    if faults: verdict = 'TECHNICAL_FAULT'
    elif pending: verdict = 'MISSION_IN_PROGRESS'
    elif last_results and (not last_rx or last_rx < last_results): verdict = 'WAITING_FOR_GPT_MISSION'
    else: verdict = 'IDLE_NO_MISSION_YET'
    return {'verdict': verdict, 'faults': faults,
            'explanation': {'WAITING_FOR_GPT_MISSION': "Les derniers RESULTS sont partis. La chaîne attend une décision de GPT. Les expériences locales suivent leur propre file.",
                            'MISSION_IN_PROGRESS': 'Une mission est en cours d\'exécution.', 'IDLE_NO_MISSION_YET': 'Aucune mission reçue.',
                            'TECHNICAL_FAULT': 'Panne technique : voir faults.'}[verdict],
            'missions_completed': [m for m in ms if m['status'] in ('COMPLETED', 'PARTIAL', 'FAILED', 'CANCELLED')],
            'missions_pending': pending, 'awaiting_gpt_next_cycle': awaiting,
            'last_mission_received_utc': last_rx, 'last_results_sent_utc': last_results,
            'n8n_bridge_last_outbox_poll_utc': poll, 'n8n_bridge_last_ingest_utc': ingest,
            'gmail_mission_query': 'subject:"[POLYMARKET-N8N] MISSION" from:' + CFG['allowed_senders'][0] + ' in:sent newer_than:7d (pas de in:inbox : les mails archivés ou libellés POLYMARKET-N8N sont lus)',
            'outbox_stuck': stuck, 'errors_24h': errs, 'rejections_7d': rejected}
def diagnostic(queue=True):
    from .ops import OPS
    from . import docs_pack, experiments
    st = state()
    chk = db.get_cp('docs.github_check')
    rep = {'protocol': protocol.PROTOCOL, 'type': 'DAILY_REPORT', 'kind': 'DIAGNOSTIC', 'generated_utc': db.now_utc(), 'runtime_version': VERSION, 'model_version': MODEL_VERSION,
           'chain': st, 'local_science': experiments.report(),
           'results_available': [{'mission_id': m['mission_id'], 'cycle_id': m['cycle_id'], 'status': m['status'], 'result_id': m['result_id'],
                                  'github': f"https://github.com/{CFG['github']['repo']}/blob/{CFG['github']['branch']}/{CFG['github']['path_prefix']}missions/{m['mission_id']}_cycle{m['cycle_id']}.json"}
                                 for m in st['missions_completed'] if m['result_id']],
           'allowed_operations': {k: sorted((v['params'].get('properties') or {}).keys()) for k, v in OPS.items()},
           'protocol_documents': docs_pack.urls(), 'last_github_docs_check': json.loads(chk) if chk else None,
           'how_to_continue': "Envoyer de searadacunha@gmail.com à searadacunha@gmail.com un mail d'objet « [POLYMARKET-N8N] MISSION mission=<id> cycle=<n> » contenant uniquement le bloc JSON. Nouvelle chaîne : nouveau mission_id, cycle 1, in_reply_to null. Suite d'une chaîne : voir awaiting_gpt_next_cycle."}
    if queue:
        rep['queued'] = protocol.outbox_put('DAILY_REPORT', protocol.subject('DAILY_REPORT', kind='DIAGNOSTIC', verdict=st['verdict']), rep)
    return rep
