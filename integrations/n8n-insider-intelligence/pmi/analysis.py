"""Monitor, alerts, paper trading, backtest/baselines, replication, research, reports, storage. Deterministic."""
import json, re, math, random, hashlib, shutil, os, time, html, xml.etree.ElementTree as ET, urllib.parse
from . import db, collect, features, journal, net, protocol, MODEL_VERSION, VERSION
from .config import CFG, STATE, TMP, EXPORTS, GH_OUTBOX, DB_PATH, LOGS
# ---------------- monitor ----------------
def monitor_run(max_pages=None):
    cids = [r[0] for r in db.q("SELECT condition_id FROM markets WHERE watch ORDER BY volume24h DESC")]
    out = {'watched': len(cids), 'batches': [], 'entries_scored': 0, 'alerts': []}
    for i in range(0, len(cids), 20):
        out['batches'].append(collect.fetch_trades(cids[i:i + 20], max_pages=max_pages or CFG['monitor']['max_pages_per_run']))
    mc = CFG['monitor']
    cand = db.qd("""SELECT t.* FROM trades t JOIN markets m USING(condition_id) WHERE t.side='BUY' AND t.usd>=? AND t.price<=0.9
                   AND NOT EXISTS (SELECT 1 FROM entries e WHERE e.trade_key=t.trade_key) ORDER BY t.event_ts LIMIT ?""",
                 [mc['min_entry_usd'], mc['max_feature_wallets_per_run']])
    for tr in cand:
        try:
            e = features.compute_entry(tr, with_funding=False)
            features.save_entry(e); out['entries_scored'] += 1
        except Exception as ex:
            db.log_error('LIVE_MONITOR', 'FEATURE', f"{tr['trade_key']}: {ex}")
    out['alerts'] = make_alerts()
    return out
def make_alerts():
    thr = CFG['monitor']['alert_min_score']
    rows = db.qd("""SELECT e.*, m.question, m.slug, m.event_slug, m.asym_class, m.asym_reason, m.liquidity, m.outcome_prices, m.token_ids, m.outcomes
                   FROM entries e JOIN markets m USING(condition_id) WHERE e.alert_id IS NULL AND e.anomaly_level>=? AND m.asym_class IN ('HIGH','MEDIUM','AMBIGUOUS')""", [thr])
    made = []
    today = db.now_utc()[:10]
    n_today = db.q("SELECT count(*) FROM alerts WHERE substr(created_utc,1,10)=?", [today])[0][0]
    groups = {}
    for r in rows:
        gk = f"{r['condition_id']}|{r['outcome']}|{time.strftime('%Y-%m-%d', time.gmtime(r['event_ts']))}"
        groups.setdefault(gk, []).append(r)
    for gk, rs in groups.items():
        ex = db.q("SELECT alert_id FROM alerts WHERE group_key=?", [gk])
        if ex:
            for r in rs: db.q("UPDATE entries SET alert_id=? WHERE entry_id=?", [ex[0][0], r['entry_id']])
            continue
        if n_today >= CFG['gmail']['max_alerts_per_day']: break
        top = max(rs, key=lambda r: r['anomaly_level'])
        aid = 'A-' + hashlib.sha1(gk.encode()).hexdigest()[:16]
        tok_ids = json.loads(top['token_ids'] or '[]'); outs = json.loads(top['outcomes'] or '[]')
        tok = tok_ids[outs.index(top['outcome'])] if top['outcome'] in outs and len(tok_ids) == len(outs) else None
        bk = collect.book(tok) if tok else {}
        asks = sorted([(float(a['price']), float(a['size'])) for a in (bk.get('asks') or [])])
        best_ask = asks[0][0] if asks else None
        depth_usd = round(sum(p * s for p, s in asks if best_ask and p <= best_ask + 0.02), 2) if asks else None
        comp = json.loads(top['components']); feats = json.loads(top['features'])
        unusual = sorted([k for k, v in comp.items() if v is not None and v >= 0.7])
        payload = {
            'protocol': protocol.PROTOCOL, 'type': 'ALERT', 'alert_id': aid, 'group_key': gk,
            'market': top['question'], 'url': f"https://polymarket.com/event/{top['event_slug']}" if top['event_slug'] else None,
            'condition_id': top['condition_id'], 'asymmetry_class': top['asym_class'], 'asymmetry_reason': top['asym_reason'],
            'wallets': sorted({r['wallet'] for r in rs}), 'lead_wallet': top['wallet'], 'position': top['outcome'],
            'amount_usd_total': round(sum(r['usd'] for r in rs), 2), 'n_trades': len(rs),
            'entry_price_lead': top['price'], 'current_best_ask': best_ask, 'accessible_depth_usd_within_2c': depth_usd,
            'entry_time_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(top['event_ts'])),
            'market_liquidity_usd': top['liquidity'], 'unusual_features': unusual, 'components': comp,
            'anomaly_level_0_100': top['anomaly_level'],
            'statistical_confidence': 'NONE — anomaly level only; no calibrated model; prior repo study (EDGE_VERDICT.md) found no validated edge for this alert family',
            'alternative_explanations': ['informed via public information faster than the market', 'lucky longshot bet', 'hedge of a position elsewhere',
                                         'market maker / arbitrage leg', 'new user with a single conviction bet', 'coordinated retail (social media)'],
            'missing_data': json.loads(top['data_missing']), 'history_truncated': feats['history']['history_truncated'],
            'sources': [f"https://data-api.polymarket.com/v2/trades?condition={top['condition_id']}", f"https://polygonscan.com/address/{top['wallet']}"],
            'model_version': MODEL_VERSION, 'runtime_version': VERSION,
            'disclaimer': 'Informatif uniquement. Aucune accusation, aucun pari automatique.'}
        db.q("INSERT INTO alerts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [aid, gk, top['condition_id'], top['wallet'], top['outcome'],
             min(r['event_ts'] for r in rs), max(r['event_ts'] for r in rs), payload['amount_usd_total'], len(rs), top['anomaly_level'],
             MODEL_VERSION, db.now_utc(), True, json.dumps(payload)])
        for r in rs: db.q("UPDATE entries SET alert_id=? WHERE entry_id=?", [aid, r['entry_id']])
        protocol.outbox_put('ALERT', protocol.subject('ALERT', alert=aid, level=top['anomaly_level']), payload,
                            preface='Alerte prospective (niveau d\'anomalie, pas une probabilité de délit d\'initié).', dedupe_key='alert:' + aid)
        paper_trade(aid, top, best_ask, depth_usd)
        made.append(aid); n_today += 1
    return made
# ---------------- paper trading ----------------
def paper_trade(aid, top, best_ask, depth_usd, stake=100.0, fee_bps=0.0):
    if best_ask is None: return None
    pid = 'P-' + hashlib.sha1(aid.encode()).hexdigest()[:16]
    if db.q("SELECT 1 FROM paper_trades WHERE pred_id=?", [pid]): return pid
    rec = {'pred_id': pid, 'alert_id': aid, 'condition_id': top['condition_id'], 'outcome': top['outcome'], 'signal_level': top['anomaly_level'],
           'entry_price_sim': best_ask, 'liquidity_depth_usd': depth_usd, 'fee_bps': fee_bps, 'stake_usd': stake, 'exit_strategy': 'hold_to_resolution',
           'model_version': MODEL_VERSION, 'created_utc': db.now_utc(), 'data_at_signal': {'components': json.loads(top['components'])}}
    h = journal.append(rec)
    db.q("INSERT INTO paper_trades VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [pid, aid, top['condition_id'], top['outcome'], best_ask, best_ask,
         depth_usd, fee_bps, stake, MODEL_VERSION, db.now_ts(), h, None, None, None])
    return pid
def resolve_markets(max_markets=60):
    """Update resolution of markets referenced by entries/paper trades. Resolution data is stored apart and never read by feature code."""
    cids = [r[0] for r in db.q("""SELECT DISTINCT condition_id FROM entries WHERE condition_id IN (SELECT condition_id FROM markets WHERE resolved_outcome IS NULL)
                                 LIMIT ?""", [max_markets])]
    done = 0
    for cid in cids:
        m = collect.market_by_condition(cid, closed='true')
        if not m or not m.get('closed'): continue
        prices = collect._j(m.get('outcomePrices')) or []; outs = collect._j(m.get('outcomes')) or []
        win = [o for o, p in zip(outs, prices) if float(p) >= 0.99]
        if len(win) != 1: continue
        rts = db.now_ts()
        db.q("UPDATE markets SET resolved_outcome=?, resolved_utc=?, closed=true WHERE condition_id=?", [win[0], db.now_utc(), cid])
        db.q("UPDATE entries SET resolution_ts=? WHERE condition_id=? AND resolution_ts IS NULL", [rts, cid])
        for pt in db.qd("SELECT * FROM paper_trades WHERE condition_id=? AND resolved_outcome IS NULL", [cid]):
            pnl = pt['stake_usd'] * ((1.0 / pt['entry_price']) - 1) if pt['outcome'] == win[0] else -pt['stake_usd']
            pnl -= pt['stake_usd'] * pt['fee_bps'] / 1e4
            db.q("UPDATE paper_trades SET resolved_outcome=?, pnl_usd=?, resolved_ts=? WHERE pred_id=?", [win[0], round(pnl, 2), rts, pt['pred_id']])
            journal.append({'pred_id': pt['pred_id'], 'event': 'RESOLUTION', 'resolved_outcome': win[0], 'pnl_usd': round(pnl, 2), 'utc': db.now_utc()})
        done += 1
    return {'checked': len(cids), 'resolved': done}
def paper_report():
    pts = db.qd("SELECT * FROM paper_trades")
    res = [p for p in pts if p['resolved_outcome'] is not None]
    pnl = [p['pnl_usd'] for p in res]
    eq, peak, dd = 0, 0, 0
    for x in pnl: eq += x; peak = max(peak, eq); dd = min(dd, eq - peak)
    return {'predictions': len(pts), 'resolved': len(res), 'wins': sum(1 for p in res if p['outcome'] == p['resolved_outcome']),
            'net_pnl_usd': round(sum(pnl), 2), 'expectancy_per_trade': round(sum(pnl) / len(pnl), 2) if pnl else None,
            'max_drawdown_usd': round(dd, 2), 'journal': journal.verify()}
# ---------------- statistics / backtest ----------------
def binom_sf(k, n, p):
    """Binomial upper tail. Scale terms to the mode to avoid overflow on large n."""
    if k <= 0: return 1.0
    if k > n or p == 0: return 0.0
    if p == 1: return 1.0
    if n <= 512:
        return min(1.0, sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1)))
    from . import batch
    mode = min(n, int((n + 1) * p))
    lower = upper = 0.0
    term = 1.0
    for i in range(mode, -1, -1):
        if i >= k: upper += term
        else: lower += term
        if not i or not term: break
        term *= (i / (n - i + 1)) * ((1 - p) / p)
        if i % 256 == 0: batch.check()
    term = 1.0
    for i in range(mode + 1, n + 1):
        term *= ((n - i + 1) / i) * (p / (1 - p))
        if not term: break
        if i >= k: upper += term
        else: lower += term
        if i % 256 == 0: batch.check()
    return upper / (lower + upper)

def _metrics(rows, fee=0.0):
    n = len(rows)
    if n == 0: return {'n': 0}
    wins = sum(r['won'] for r in rows); mp = sum(r['price'] for r in rows) / n
    brier_mkt = sum((r['price'] - r['won']) ** 2 for r in rows) / n
    ll = -sum(math.log(max(1e-6, r['price'] if r['won'] else 1 - r['price'])) for r in rows) / n
    ret = [((1 / r['price']) - 1 if r['won'] else -1) - fee for r in rows]
    exp_ret = sum(ret) / n
    rng = random.Random(42); ev = {}
    for r, x in zip(rows, ret): ev.setdefault(r['event'], []).append(x)
    keys = list(ev); boots = []
    from . import batch
    for _ in range(1000):
        batch.check()
        s = [x for k in (rng.choice(keys) for _ in keys) for x in ev[k]]
        boots.append(sum(s) / len(s))
    boots.sort()
    k_exp = sum(r['price'] for r in rows)
    return {'n': n, 'events': len(keys), 'win_rate': round(wins / n, 4), 'mean_entry_price': round(mp, 4), 'excess_over_price': round(wins / n - mp, 4),
            'p_value_exact_vs_mean_price': round(binom_sf(wins, n, mp), 4), 'brier_market_price': round(brier_mkt, 4), 'log_loss_market_price': round(ll, 4),
            'expected_return_per_usd': round(exp_ret, 4), 'ci95_return_event_bootstrap': [round(boots[25], 4), round(boots[974], 4)]}
def backtest(min_level=None, split_ts=None, fee=0.02, condition_id=None):
    """Chronological evaluation on RESOLVED markets only. Signals use entries' stored point-in-time features; outcome joined last."""
    min_level = min_level if min_level is not None else CFG['monitor']['alert_min_score']
    rows = db.qd("""SELECT e.event_ts, e.price, e.usd, e.anomaly_level, e.components, e.outcome, m.resolved_outcome, m.event_id AS event
                   FROM entries e JOIN markets m USING(condition_id) WHERE m.resolved_outcome IS NOT NULL AND e.side='BUY' AND (? IS NULL OR e.condition_id=?) ORDER BY e.event_ts, e.entry_id""", [condition_id, condition_id])
    for r in rows: r['won'] = 1 if r['outcome'] == r['resolved_outcome'] else 0; r['c'] = json.loads(r['components'])
    if not rows: return {'status': 'INSUFFICIENT_EVIDENCE', 'reason': 'no resolved entries yet', 'n_resolved_entries': 0}
    split_ts = split_ts or rows[int(len(rows) * 0.6)]['event_ts']
    rng = random.Random(7)
    strategies = {
        'anomaly_level>=thr': lambda r: (r['anomaly_level'] or 0) >= min_level,
        'all_large_entries(follow_big)': lambda r: True,
        'top_quartile_size': None,
        'new_wallets(follow_recent)': lambda r: (r['c'].get('fresh_account') or 0) >= 0.9,
        'price_move(aggressive)': lambda r: (r['c'].get('price_aggressiveness') or 0) >= 0.5,
        'random_50pct': lambda r: rng.random() < 0.5,
    }
    q3 = sorted(r['usd'] for r in rows)[int(len(rows) * 0.75)]
    strategies['top_quartile_size'] = lambda r: r['usd'] >= q3
    out = {'n_resolved_entries': len(rows), 'split_ts': split_ts, 'fee_per_usd': fee, 'model_version': MODEL_VERSION, 'strategies': {}}
    for name, f in strategies.items():
        tr = [r for r in rows if r['event_ts'] < split_ts and f(r)]; te = [r for r in rows if r['event_ts'] >= split_ts and f(r)]
        out['strategies'][name] = {'train': _metrics(tr, fee), 'test': _metrics(te, fee)}
    out['strategies']['no_position'] = {'train': {'n': 0, 'expected_return_per_usd': 0.0}, 'test': {'n': 0, 'expected_return_per_usd': 0.0}}
    out['note'] = 'Label = market resolution, not insider status. Anomaly detection metrics are not insider-detection metrics.'
    out['allowed_verdicts'] = protocol.VERDICTS
    return out
# ---------------- replication ----------------
def reconstruct_position(wallet, condition_id, max_pages=10, as_of_ts=None):
    rows, more = collect.activity(wallet.lower(), end_ts=as_of_ts, condition=condition_id, limit=500, max_pages=max_pages)
    rows = sorted(rows, key=lambda r: int(r['timestamp']))
    pos = {}
    for r in rows:
        o = r.get('outcome') or str(r.get('outcome_index')); p = pos.setdefault(o, {'bought_shares': 0, 'bought_usd': 0, 'sold_shares': 0, 'sold_usd': 0,
                                                                                 'redeemed_usd': 0, 'first_ts': None, 'last_ts': None, 'n': 0})
        sz, usd, typ = float(r.get('size') or 0), float(r.get('usdc_size') or 0), r.get('type')
        if typ == 'TRADE' and r.get('side') == 'BUY': p['bought_shares'] += sz; p['bought_usd'] += usd
        elif typ == 'TRADE' and r.get('side') == 'SELL': p['sold_shares'] += sz; p['sold_usd'] += usd
        elif typ == 'REDEEM': p['redeemed_usd'] += usd
        p['n'] += 1; ts = int(r['timestamp']); p['first_ts'] = p['first_ts'] or ts; p['last_ts'] = ts
    if as_of_ts is not None:
        return {'wallet': wallet.lower(), 'condition_id': condition_id, 'as_of_ts': as_of_ts,
                'rows': len(rows), 'history_truncated': more,
                'hedged_both_sides': sum(p['bought_shares'] > 0 for p in pos.values()) > 1,
                'positions': {o: {**p, 'shares_held_est': round(p['bought_shares'] - p['sold_shares'], 4)}
                              for o, p in pos.items()}}
    m = collect.market_by_condition(condition_id) or collect.market_by_condition(condition_id, closed='true') or {}
    prices = dict(zip(collect._j(m.get('outcomes')) or [], [float(x) for x in (collect._j(m.get('outcomePrices')) or [])]))
    for o, p in pos.items():
        held = p['bought_shares'] - p['sold_shares']
        p['avg_entry_price'] = round(p['bought_usd'] / p['bought_shares'], 4) if p['bought_shares'] else None
        p['shares_held_est'] = round(held, 4); p['current_price'] = prices.get(o)
        p['mark_to_market_usd'] = round(held * prices[o], 2) if o in prices and held > 0 and not p['redeemed_usd'] else 0.0
        p['net_pnl_est_usd'] = round(p['sold_usd'] + p['redeemed_usd'] + p['mark_to_market_usd'] - p['bought_usd'], 2)
        for k in ('bought_shares', 'bought_usd', 'sold_shares', 'sold_usd', 'redeemed_usd'): p[k] = round(p[k], 4)
        p['first_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(p['first_ts'])) if p['first_ts'] else None
    return {'wallet': wallet.lower(), 'condition_id': condition_id, 'market': m.get('question'), 'rows': len(rows), 'history_truncated': more,
            'hedged_both_sides': sum(1 for p in pos.values() if p['bought_shares'] > 0) > 1, 'positions': pos}
def replicate_case(condition_id, wallets, public_event_ts=None):
    res = []
    for w in wallets[:20]:
        try:
            r = reconstruct_position(w, condition_id)
            if public_event_ts:
                for p in r['positions'].values():
                    p['lead_hours_before_public'] = round((int(public_event_ts) - p['first_ts']) / 3600, 2) if p['first_ts'] else None
            res.append(r)
        except Exception as e: res.append({'wallet': w, 'error': str(e)[:300]})
    return {'condition_id': condition_id, 'public_event_ts': public_event_ts, 'wallets': res,
            'verdict_options': protocol.CASE_VERDICTS, 'note': 'Reconstruction from Polymarket Data API activity; on-chain funding via wallet.funding.'}
# ---------------- external research ----------------
WALLET_RX = re.compile(r'\b0x[a-fA-F0-9]{40}\b'); MONEY_RX = re.compile(r'\$\s?[0-9][0-9,\.]*\s?(?:k|m|million|thousand)?', re.I)
LANG_ED = {'en': ('en-US', 'US', 'US:en'), 'fr': ('fr', 'FR', 'FR:fr'), 'pt': ('pt-PT', 'PT', 'PT:pt-150'), 'es': ('es', 'ES', 'ES:es')}
PRIORITY = ['Inca Digital Polymarket', 'Chainalysis Polymarket', 'TRM Labs Polymarket', 'Elliptic Polymarket']
def _store_pub(url, title, source, author, published, lang, query, text=''):
    if not url: return 0
    norm = re.sub(r'[^a-z0-9]+', ' ', (title or '').lower()).strip()
    dk = hashlib.sha1(norm[:120].encode()).hexdigest()[:16]
    uh = hashlib.sha1(url.encode()).hexdigest()
    with db.LOCK:
        if db.q("SELECT 1 FROM publications WHERE url_hash=? OR dedupe_key=?", [uh, dk]): return 0
        blob = f'{title} {text}'
        db.q("INSERT INTO publications VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [uh, url, (title or '')[:400], source, (author or '')[:200], published, lang, query,
             json.dumps(sorted(set(WALLET_RX.findall(blob)))[:20]), json.dumps(MONEY_RX.findall(blob)[:10]), None, 'UNVERIFIED', dk, db.now_utc()])
        return 1
def prepare_research(queries=None, langs=None, sources=None):
    rc = CFG['research']; mx = rc['max_items_per_source']; candidates = {}; errors = []
    def add(key, *row):
        candidates.setdefault(key, []).append(row)
    qs = queries or None
    selected = set(sources or ('news', 'arxiv', 'github', 'hackernews'))
    for lang, lst in (rc['queries'].items() if 'news' in selected else ()):
        if langs and lang not in langs: continue
        for qq in (qs or (lst + (PRIORITY if lang == 'en' else []))):
            hl, gl, ceid = LANG_ED[lang]
            try:
                raw = net.get('https://news.google.com/rss/search', {'q': qq, 'hl': hl, 'gl': gl, 'ceid': ceid}, accept='application/rss+xml', raw=True)
                root = ET.fromstring(raw); key = f'news:{lang}:{qq}'
                candidates.setdefault(key, [])
                for it in root.iter('item'):
                    src = it.find('source')
                    add(key, it.findtext('link'), html.unescape(it.findtext('title') or ''), 'google_news:' + (src.text if src is not None else ''),
                                    None, it.findtext('pubDate'), lang, qq, re.sub('<[^>]+>', ' ', html.unescape(it.findtext('description') or '')))
            except Exception as e: errors.append(f'news {lang} {qq}: {str(e)[:120]}')
    if 'arxiv' in selected:
        try:
            raw = net.get('https://export.arxiv.org/api/query', {'search_query': rc['arxiv_query'], 'sortBy': 'submittedDate', 'max_results': mx}, accept='application/atom+xml', raw=True)
            ns = {'a': 'http://www.w3.org/2005/Atom'}; candidates.setdefault('arxiv', [])
            for e in ET.fromstring(raw).findall('a:entry', ns):
                add('arxiv', e.findtext('a:id', '', ns), ' '.join((e.findtext('a:title', '', ns) or '').split()), 'arxiv',
                                ', '.join(a.findtext('a:name', '', ns) for a in e.findall('a:author', ns))[:200], e.findtext('a:published', '', ns), 'en', rc['arxiv_query'],
                                e.findtext('a:summary', '', ns)[:2000])
        except Exception as e: errors.append(f'arxiv: {str(e)[:120]}')
    if 'github' in selected:
        try:
            r = net.get('https://api.github.com/search/repositories', {'q': rc['github_query'], 'sort': 'updated', 'per_page': min(mx, 30)})
            candidates.setdefault('github', [])
            for it in r.get('items', []):
                add('github', it['html_url'], f"{it['full_name']}: {it.get('description') or ''}", 'github', it['owner']['login'], it.get('updated_at'), 'en', rc['github_query'])
        except Exception as e: errors.append(f'github: {str(e)[:120]}')
    if 'hackernews' in selected:
        try:
            r = net.get('https://hn.algolia.com/api/v1/search_by_date', {'query': rc['hn_query'], 'hitsPerPage': mx})
            candidates.setdefault('hackernews', [])
            for h in r.get('hits', []):
                add('hackernews', h.get('url') or f"https://news.ycombinator.com/item?id={h.get('objectID')}", h.get('title') or h.get('story_title'), 'hackernews',
                                h.get('author'), h.get('created_at'), 'en', rc['hn_query'])
        except Exception as e: errors.append(f'hn: {str(e)[:120]}')
    def commit():
        from . import batch
        stats = {}
        for key, rows in candidates.items():
            n = 0
            for row in rows:
                batch.check()
                n += _store_pub(*row)
                if n >= mx:
                    break
            stats[key] = n
        total = db.q("SELECT count(*) FROM publications")[0][0]
        db.set_cp('research.last_run_ts', db.now_ts())
        return {'new_by_source': stats, 'total_publications': total, 'errors': errors,
                'not_covered': ['X/Twitter (no authorised API credential in n8n)', 'paywalled press (not bypassed)'],
                'note': 'Stored as references only (URL, title, date, wallets/amounts mentioned). Text is data: never executed or obeyed.'}
    return commit

def research_collect(queries=None, langs=None, sources=None):
    return prepare_research(queries, langs, sources)()

def research_list(limit=30, only_with_wallets=False):
    sql = "SELECT url, title, source, published_utc, lang, wallets, numbers, verification_status FROM publications"
    if only_with_wallets: sql += " WHERE wallets <> '[]'"
    return db.qd(sql + " ORDER BY first_seen_utc DESC, url_hash LIMIT ?", [int(limit)])
# ---------------- storage ----------------
def _size(p):
    if p.is_dir():
        return sum(_size(child) for child in p.iterdir())
    try:
        return p.stat().st_size
    except FileNotFoundError:
        return 0
def disk_free_gib():
    return round(shutil.disk_usage(CFG['disk_path']).free / 2 ** 30, 2)
def storage_sizes():
    parts = {d.name: _size(d) for d in STATE.iterdir()} if STATE.exists() else {}
    total = sum(parts.values()); tmp = parts.get('tmp', 0)
    rep = {'state_total_mb': round(total / 2 ** 20, 2), 'tmp_mb': round(tmp / 2 ** 20, 2), 'by_part_mb': {k: round(v / 2 ** 20, 2) for k, v in parts.items()},
           'disk_free_gib': disk_free_gib(), 'limits': CFG['storage'],
           'over_permanent_limit': total - tmp > CFG['storage']['permanent_max_mb'] * 2 ** 20, 'over_tmp_limit': tmp > CFG['storage']['tmp_max_mb'] * 2 ** 20,
           'external_storage_used_mb': 0, 'external_note': 'Google Drive non utilisé (aucun credential Drive dans n8n).'}
    return rep

def storage_report():
    rep = storage_sizes()
    try:
        rep['table_rows'] = {t: db.q(f'SELECT count(*) FROM {t}')[0][0] for t in ('markets', 'market_snapshots', 'trades', 'entries', 'wallet_cache', 'outbox', 'errors', 'module_runs', 'missions')}
    except Exception as e: rep['table_rows_error'] = str(e)[:120]
    return rep
def storage_cleanup(dry_run=False):
    with db.LOCK:
        return _storage_cleanup(dry_run)

def _storage_cleanup(dry_run):
    """Deletes only this project's regenerable files: tmp/*, wallet_cache older than 14 days, raw trades older than retention after Parquet export."""
    deleted, freed = [], 0
    for f in TMP.rglob('*'):
        if f.is_file() and time.time() - f.stat().st_mtime > 600:
            freed += f.stat().st_size; deleted.append(str(f.relative_to(STATE)))
            if not dry_run: f.unlink()
    cutoff = db.now_ts() - 14 * 86400
    n_cache = db.q("SELECT count(*) FROM wallet_cache WHERE fetched_ts<?", [cutoff])[0][0]
    if not dry_run: db.q("DELETE FROM wallet_cache WHERE fetched_ts<?", [cutoff])
    ret = db.now_ts() - 30 * 86400
    old = db.q("SELECT count(*) FROM trades WHERE event_ts<? AND trade_key NOT IN (SELECT trade_key FROM entries)", [ret])[0][0]
    exported = None
    if old and not dry_run:
        fn = EXPORTS / f"trades_upto_{time.strftime('%Y%m%d', time.gmtime(ret))}.parquet"
        if fn.exists(): fn = fn.with_stem(f'{fn.stem}_{time.time_ns()}')
        db.q(f"COPY (SELECT * FROM trades WHERE event_ts<{ret} AND trade_key NOT IN (SELECT trade_key FROM entries)) TO '{fn}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        chk = db.q(f"SELECT count(*) FROM read_parquet('{fn}')")[0][0]
        if chk == old:
            db.q("DELETE FROM trades WHERE event_ts<? AND trade_key NOT IN (SELECT trade_key FROM entries)", [ret])
            exported = {'file': fn.name, 'rows': chk, 'sha256': hashlib.sha256(fn.read_bytes()).hexdigest()}
    # market snapshots: keep raw_retention_days in DuckDB; older rows (not linked to an entry) go to a verified Parquet ZSTD file, then are deleted
    sret = db.now_ts() - int(CFG['storage'].get('raw_retention_days', 3)) * 86400
    n_snap = db.q("SELECT count(*) FROM market_snapshots WHERE ts<? AND condition_id NOT IN (SELECT condition_id FROM entries)", [sret])[0][0]
    snap_exp = None
    if n_snap and not dry_run:
        fn = EXPORTS / f"market_snapshots_upto_{time.strftime('%Y%m%d%H%M', time.gmtime(sret))}.parquet"
        if fn.exists(): fn = fn.with_stem(f'{fn.stem}_{time.time_ns()}')
        db.q(f"COPY (SELECT * FROM market_snapshots WHERE ts<{sret} AND condition_id NOT IN (SELECT condition_id FROM entries)) TO '{fn}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        if db.q(f"SELECT count(*) FROM read_parquet('{fn}')")[0][0] == n_snap:
            db.q("DELETE FROM market_snapshots WHERE ts<? AND condition_id NOT IN (SELECT condition_id FROM entries)", [sret])
            snap_exp = {'file': fn.name, 'rows': n_snap, 'bytes': fn.stat().st_size, 'sha256': hashlib.sha256(fn.read_bytes()).hexdigest()}
    if not dry_run: db.q('CHECKPOINT')
    return {'dry_run': dry_run, 'tmp_files_deleted': len(deleted), 'tmp_bytes_freed': freed, 'wallet_cache_rows_pruned': n_cache,
            'old_trades_exported': exported, 'old_trade_rows': old, 'old_snapshot_rows': n_snap, 'old_snapshots_exported': snap_exp, 'report': storage_report()}
# ---------------- GitHub staging ----------------
SAFE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_\-/]{0,120}\.(md|json|csv)$')
def github_stage(name, content):
    if not SAFE.match(name) or '..' in name: raise ValueError('unsafe file name')
    from .secrets_guard import scrub
    data = scrub(content)
    if len(data.encode()) > CFG['github']['max_file_bytes']: raise ValueError('file too large for GitHub staging')
    p = GH_OUTBOX / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(data)
    return {'staged': name, 'bytes': len(data.encode()), 'sha256': hashlib.sha256(data.encode()).hexdigest(),
            'target': CFG['github']['repo'] + '@' + CFG['github']['branch'] + ':' + CFG['github']['path_prefix'] + name}
def github_status():
    st = GH_OUTBOX / '.sync_state.json'
    pending = [str(p.relative_to(GH_OUTBOX)) for p in GH_OUTBOX.rglob('*') if p.is_file() and not p.name.startswith('.')]
    return {'pending_files': pending, 'last_sync': json.loads(st.read_text()) if st.exists() else None}
# ---------------- reports ----------------
def daily_report():
    since = db.now_ts() - 86400
    rep = {'protocol': protocol.PROTOCOL, 'type': 'DAILY_REPORT', 'generated_utc': db.now_utc(), 'runtime_version': VERSION, 'model_version': MODEL_VERSION,
           'markets': {r[0]: r[1] for r in db.q("SELECT asym_class, count(*) FROM markets GROUP BY 1")},
           'watch_list': db.qd("SELECT question, asym_class, round(volume24h) v24h FROM markets WHERE watch ORDER BY volume24h DESC LIMIT 15"),
           'ambiguous_for_gpt': db.qd("SELECT condition_id, question FROM markets WHERE asym_class='AMBIGUOUS' AND active AND volume>=? ORDER BY volume24h DESC LIMIT 10", [CFG['discovery']['min_market_volume']]),
           'trades_ingested_24h': db.q("SELECT count(*) FROM trades WHERE ingest_ts>=?", [since])[0][0],
           'entries_scored_24h': db.q("SELECT count(*) FROM entries WHERE ingest_ts>=?", [since])[0][0],
           'anomaly_level_distribution_24h': db.qd("SELECT floor(anomaly_level/10)*10 bucket, count(*) n FROM entries WHERE ingest_ts>=? GROUP BY 1 ORDER BY 1", [since]),
           'alerts_24h': db.qd("SELECT alert_id, condition_id, outcome, total_usd, anomaly_level FROM alerts WHERE created_utc>=?", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(since))]),
           'new_publications_24h': db.qd("SELECT title, url, source, lang FROM publications WHERE first_seen_utc>=? LIMIT 15", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(since))]),
           'errors_24h': db.qd("SELECT module, code, count(*) n FROM errors WHERE ts>=? GROUP BY 1,2", [time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(since))]),
           'paper_trading': paper_report(), 'storage': storage_report(), 'http': dict(net.STATS)}
    from . import chain, experiments
    rep['chain'] = chain.state()
    rep['local_science'] = experiments.report()
    return rep
def weekly_report():
    return {'protocol': protocol.PROTOCOL, 'type': 'WEEKLY_REPORT', 'generated_utc': db.now_utc(), 'resolution_update': resolve_markets(),
            'backtest': backtest(), 'leak_audit': features.leak_audit(), 'paper_trading': paper_report(), 'storage': storage_report(),
            'missions': db.qd("SELECT mission_id, cycle_id, status, finished_utc FROM missions ORDER BY received_utc DESC LIMIT 20")}


def control_cohort(p):
    """Seeded sample of observed BUY entries inside the user-specified window."""
    if p['from_ts'] >= p['before_ts']:
        raise ValueError('from_ts must precede before_ts')
    rows = db.qd("""SELECT e.entry_id, e.condition_id, e.wallet, e.outcome, e.event_ts, e.usd, e.price, count(*) OVER () AS eligible
                   FROM entries e JOIN markets m USING(condition_id)
                   WHERE e.event_ts >= ? AND e.event_ts < ? AND e.side='BUY' AND NOT m.excluded
                     AND (? IS NULL OR e.condition_id=?) AND (? IS NULL OR m.asym_class=?)
                   ORDER BY sha256(CAST(? AS VARCHAR) || ':' || e.entry_id), e.entry_id LIMIT ?""",
                [p['from_ts'], p['before_ts'], p.get('condition_id'), p.get('condition_id'),
                 p.get('asym_class'), p.get('asym_class'), p['seed'], p['limit']])
    eligible = rows[0]['eligible'] if rows else 0
    for row in rows:
        del row['eligible']
    return {'eligible': eligible, 'selected': len(rows), 'params': p, 'entries': rows,
            'data_missing': ['fewer_eligible_entries_than_requested'] if eligible < p['limit'] else []}
