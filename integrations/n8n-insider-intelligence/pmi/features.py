"""Point-in-time features and the unweighted anomaly level (v0). Every input is dated <= the entry's event time.
The anomaly level is NOT a probability of insider trading. Weights are equal by construction until GPT-led experiments justify others."""
import json, statistics, hashlib
from . import db, collect, MODEL_VERSION
from .config import CFG
COMPONENTS = ['wallet_novelty', 'fresh_account', 'capital_concentration', 'size_vs_liquidity', 'price_aggressiveness',
              'lonely_buying', 'longshot_conviction', 'funding_recency']
def _wallet_history(wallet, t):
    cached = db.q("SELECT payload FROM wallet_cache WHERE wallet=? AND at_ts=? AND kind='hist'", [wallet, t])
    if cached: return json.loads(cached[0][0])
    rows, more = collect.activity(wallet, end_ts=t - 1, limit=500, max_pages=1)
    trades = [r for r in rows if r.get('type') == 'TRADE']
    h = {'prior_rows': len(rows), 'history_truncated': more, 'prior_trades': len(trades),
         'prior_markets': len({r.get('condition_id') for r in trades}),
         'prior_volume_usd': round(sum(float(r.get('usdc_size') or 0) for r in trades), 2),
         'first_activity_ts': min([int(r['timestamp']) for r in rows], default=None),
         'max_source_ts': max([int(r['timestamp']) for r in rows], default=None)}
    db.q("INSERT INTO wallet_cache VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING", [wallet, t, 'hist', json.dumps(h), db.now_ts()])
    return h
def _liquidity_at(cid, t):
    r = db.q("SELECT liquidity, ts FROM market_snapshots WHERE condition_id=? AND ts<=? ORDER BY ts DESC LIMIT 1", [cid, t])
    return (r[0][0], r[0][1]) if r else (None, None)
def _market_context(cid, token_id, wallet, t):
    six = db.q("SELECT price FROM trades WHERE condition_id=? AND token_id=? AND event_ts BETWEEN ? AND ?", [cid, token_id, t - 6 * 3600, t - 1])
    med = statistics.median([p for (p,) in six]) if six else None
    win = db.q("SELECT wallet, sum(usd) FROM trades WHERE condition_id=? AND side='BUY' AND event_ts BETWEEN ? AND ? GROUP BY wallet", [cid, t - 900, t])
    tot = sum(u for _, u in win) or 0
    mine = sum(u for w, u in win if w == wallet)
    return {'median_price_6h': med, 'n_trades_6h': len(six), 'buy_usd_15m': round(tot, 2), 'wallet_share_15m': (mine / tot) if tot else None}
def compute_entry(tr, with_funding=False):
    """tr: trades row dict. Returns entry dict with components and anomaly level."""
    t = int(tr['event_ts']); w = tr['wallet']; cid = tr['condition_id']
    hist = _wallet_history(w, t)
    ctx = _market_context(cid, tr['token_id'], w, t)
    liq, liq_ts = _liquidity_at(cid, t)
    fund = None; missing = []
    if with_funding:
        try: fund = collect.funding(w, t, window_hours=72)
        except Exception as e: missing.append(f'funding:{type(e).__name__}')
    else: missing.append('funding:not_requested')
    comp = {}
    comp['wallet_novelty'] = max(0.0, 1 - hist['prior_markets'] / 10) if not hist['history_truncated'] else 0.0
    if hist['first_activity_ts']:
        age_days = (t - hist['first_activity_ts']) / 86400; comp['fresh_account'] = max(0.0, 1 - age_days / 30)
    else: comp['fresh_account'] = 1.0
    comp['capital_concentration'] = min(1.0, tr['usd'] / (hist['prior_volume_usd'] + tr['usd'])) if tr['usd'] else 0.0
    if liq: comp['size_vs_liquidity'] = min(1.0, 5 * tr['usd'] / max(liq, 1.0))
    else: missing.append('liquidity_at_t')
    if ctx['median_price_6h'] and tr['side'] == 'BUY':
        comp['price_aggressiveness'] = min(1.0, max(0.0, (tr['price'] - ctx['median_price_6h']) / max(ctx['median_price_6h'], 0.01)) / 2)
    else: missing.append('median_price_6h')
    if ctx['wallet_share_15m'] is not None: comp['lonely_buying'] = ctx['wallet_share_15m']
    comp['longshot_conviction'] = max(0.0, 1 - tr['price'] / 0.5) if tr['side'] == 'BUY' else 0.0
    if fund and fund['transfers_in']:
        delay_h = (t - fund['transfers_in'][-1]['ts']) / 3600; comp['funding_recency'] = max(0.0, 1 - delay_h / 24)
    elif fund: comp['funding_recency'] = 0.0
    vals = [v for v in comp.values() if v is not None]
    level = round(100 * sum(vals) / len(vals), 1) if vals else None
    sources = [x for x in [hist['max_source_ts'], liq_ts] if x]
    feat_avail = max(sources) if sources else t
    feats = {'history': hist, 'market': ctx, 'liquidity_at_t': liq, 'liquidity_snapshot_ts': liq_ts,
             'funding': ({k: fund[k] for k in ('window_hours', 'complete_window', 'rpc_calls')} | {'n_in': len(fund['transfers_in']),
                         'last_in_ts': fund['transfers_in'][-1]['ts'] if fund['transfers_in'] else None,
                         'funders': sorted({x['from'] for x in fund['transfers_in']})[:10]}) if fund else None}
    eid = hashlib.sha1(f"{tr['trade_key']}|{MODEL_VERSION}".encode()).hexdigest()
    return {'entry_id': eid, 'trade_key': tr['trade_key'], 'condition_id': cid, 'wallet': w, 'outcome': tr['outcome'], 'side': tr['side'],
            'usd': round(tr['usd'], 2), 'price': tr['price'], 'event_ts': t, 'ingest_ts': tr['ingest_ts'], 'feature_available_ts': feat_avail,
            'prediction_ts': max(t, feat_avail), 'features': feats, 'components': comp, 'anomaly_level': level, 'model_version': MODEL_VERSION,
            'data_missing': missing}
def save_entry(e):
    db.q("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
         [e['entry_id'], e['trade_key'], e['condition_id'], e['wallet'], e['outcome'], e['side'], e['usd'], e['price'], e['event_ts'],
          e['ingest_ts'], e['feature_available_ts'], e['prediction_ts'], None, json.dumps(e['features']), json.dumps(e['components']),
          e['anomaly_level'], e['model_version'], json.dumps(e['data_missing']), None])
def leak_audit(inject_positive_control=True):
    """Automated temporal-leak checks. A synthetic future-dated row is injected in memory as a positive control."""
    rows = db.qd("SELECT entry_id, event_ts, feature_available_ts, prediction_ts, resolution_ts, features FROM entries")
    def check(r):
        v = []
        f = json.loads(r['features']) if isinstance(r['features'], str) else r['features']
        if r['feature_available_ts'] > r['prediction_ts']: v.append('feature_after_prediction')
        if r['event_ts'] > r['prediction_ts']: v.append('event_after_prediction')
        h = f.get('history') or {}
        if h.get('max_source_ts') and h['max_source_ts'] >= r['event_ts']: v.append('history_not_strictly_before_entry')
        if f.get('liquidity_snapshot_ts') and f['liquidity_snapshot_ts'] > r['event_ts']: v.append('liquidity_after_entry')
        fl = f.get('funding') or {}
        if fl.get('last_in_ts') and fl['last_in_ts'] > r['event_ts']: v.append('funding_after_entry')
        if r['resolution_ts'] and r['resolution_ts'] <= r['prediction_ts']: v.append('resolved_before_prediction')
        return v
    viol = {}
    from . import batch
    for i, r in enumerate(rows):
        if i % 256 == 0: batch.check()
        for x in check(r): viol[x] = viol.get(x, 0) + 1
    pc = None
    if inject_positive_control:
        fake = {'entry_id': 'PC', 'event_ts': 1000, 'feature_available_ts': 2000, 'prediction_ts': 1500, 'resolution_ts': None,
                'features': {'history': {'max_source_ts': 1200}, 'liquidity_snapshot_ts': 1100, 'funding': {'last_in_ts': 1300}}}
        pc = check(fake)
    return {'entries_checked': len(rows), 'violations': viol, 'positive_control_detected': pc,
            'verdict': 'DATA_LEAKAGE_DETECTED' if viol else ('NO_LEAK_FOUND' if pc else 'CONTROL_FAILED')}
