"""Collectors: Gamma (markets), Data API v2 (trades/activity/positions), CLOB (book), Polygon logs (funding). Incremental + checkpoints."""
import json, hashlib, time, statistics
from .config import CFG
from . import db, net
from .classify import classify, VERSION as CLS_VERSION
G, D, C = CFG['apis']['gamma'], CFG['apis']['data'], CFG['apis']['clob']
def _j(v):
    if isinstance(v, str):
        try: return json.loads(v)
        except Exception: return v
    return v
UPSERT_SQL = """INSERT INTO markets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(condition_id) DO UPDATE SET
        liquidity=excluded.liquidity, volume=excluded.volume, volume24h=excluded.volume24h, outcome_prices=excluded.outcome_prices,
        active=excluded.active, closed=excluded.closed, last_seen_utc=excluded.last_seen_utc, asym_class=excluded.asym_class,
        asym_reason=excluded.asym_reason, excluded=excluded.excluded, exclude_reason=excluded.exclude_reason, tags=excluded.tags,
        end_date=excluded.end_date"""
def market_row(m, ev=None):
    tags = [t.get('label') for t in (ev or {}).get('tags', []) or []] if ev else []
    cl = classify(m.get('question') or '', m.get('slug') or '', tags)
    cid = m.get('conditionId')
    if not cid: return None, None, None
    now = db.now_utc()
    row = [cid, str((ev or {}).get('id') or ''), (ev or {}).get('slug'), m.get('slug'), m.get('question'), json.dumps(tags),
           cl['asym_class'], cl['asym_reason'], cl['excluded'], cl['exclude_reason'], m.get('endDate'),
           float(m.get('liquidityNum') or m.get('liquidity') or 0), float(m.get('volumeNum') or m.get('volume') or 0),
           float(m.get('volume24hr') or 0), json.dumps(_j(m.get('clobTokenIds'))), json.dumps(_j(m.get('outcomes'))),
           json.dumps(_j(m.get('outcomePrices'))), bool(m.get('active')), bool(m.get('closed')), False, now, now, None, None]
    snap = None if cl['excluded'] else [cid, db.now_ts(), float(m.get('liquidityNum') or 0), m.get('bestBid'), m.get('bestAsk'), m.get('lastTradePrice')]
    return row, snap, cl
MCOLS = ['condition_id', 'event_id', 'event_slug', 'slug', 'question', 'tags', 'asym_class', 'asym_reason', 'excluded', 'exclude_reason', 'end_date',
         'liquidity', 'volume', 'volume24h', 'token_ids', 'outcomes', 'outcome_prices', 'active', 'closed', 'watch', 'first_seen_utc', 'last_seen_utc',
         'resolved_outcome', 'resolved_utc']
def _flush(rows, snaps):
    """Bulk upsert through a temporary NDJSON file read by DuckDB (fast, no pandas). The temp file is deleted immediately."""
    from .config import TMP
    import os
    if rows:
        f = TMP / f'markets_{os.getpid()}_{time.time_ns()}.ndjson'
        with open(f, 'w') as fh:
            for r in rows: fh.write(json.dumps(dict(zip(MCOLS, r))) + '\n')
        try:
            with db.LOCK:
                c = db.con()
                c.execute("CREATE OR REPLACE TEMP TABLE _m AS SELECT * FROM markets LIMIT 0")
                c.execute(f"INSERT INTO _m SELECT * FROM read_json('{f}', format='newline_delimited', columns={{" + ', '.join(f"'{k}': '{t}'" for k, t in zip(MCOLS, MTYPES)) + "})")
                c.execute("INSERT INTO markets SELECT * FROM _m " + UPSERT_SQL[UPSERT_SQL.index('ON CONFLICT'):])
                c.execute("DROP TABLE _m")
        finally:
            f.unlink(missing_ok=True)
    if snaps:
        with db.LOCK: db.con().executemany("INSERT INTO market_snapshots VALUES (?,?,?,?,?,?)", snaps)
MTYPES = ['VARCHAR'] * 8 + ['BOOLEAN', 'VARCHAR', 'VARCHAR', 'DOUBLE', 'DOUBLE', 'DOUBLE', 'VARCHAR', 'VARCHAR', 'VARCHAR', 'BOOLEAN', 'BOOLEAN', 'BOOLEAN',
          'VARCHAR', 'VARCHAR', 'VARCHAR', 'VARCHAR']
def upsert_market(m, ev=None):
    row, snap, cl = market_row(m, ev)
    if not row: return None
    _flush([row], [snap] if snap else [])
    return row[0], cl
def discover(max_events=None):
    """Active events by 24h volume via keyset cursor; classify every market; choose the watch list."""
    max_events = int(max_events or CFG['discovery']['max_events'])
    cursor, n_ev, n_mk, classes = None, 0, 0, {}
    while n_ev < max_events:
        r = net.get(G + '/events/keyset', {'active': 'true', 'closed': 'false', 'limit': 100, 'order': 'volume24hr', 'ascending': 'false', 'after_cursor': cursor})
        evs = r.get('events') or []
        rows, snaps, seen = [], [], set()
        for ev in evs:
            n_ev += 1
            for m in ev.get('markets') or []:
                row, snap, cl = market_row(m, ev)
                if not row or row[0] in seen: continue
                seen.add(row[0]); rows.append(row); n_mk += 1; classes[cl['asym_class']] = classes.get(cl['asym_class'], 0) + 1
                if snap: snaps.append(snap)
        _flush(rows, snaps)
        cursor = r.get('next_cursor')
        if not cursor or not evs: break
    dc = CFG['discovery']
    db.q("UPDATE markets SET watch=false")
    db.q("""UPDATE markets SET watch=true WHERE condition_id IN (SELECT condition_id FROM markets WHERE NOT excluded AND active AND NOT closed
           AND asym_class IN ('HIGH','MEDIUM','AMBIGUOUS') AND volume>=? AND liquidity>=? ORDER BY (asym_class='HIGH') DESC, volume24h DESC LIMIT ?)""",
         [dc['min_market_volume'], dc['min_liquidity'], dc['max_watch']])
    watch = db.q("SELECT count(*) FROM markets WHERE watch")[0][0]
    db.set_cp('discovery.last_run_ts', db.now_ts())
    return {'events_read': n_ev, 'markets_upserted': n_mk, 'by_class': classes, 'watch_list': watch, 'classifier': CLS_VERSION}
def trade_key(t):
    s = '|'.join(str(t.get(k)) for k in ('transaction_hash', 'proxy_wallet', 'token_id', 'side', 'size', 'price', 'timestamp'))
    return hashlib.sha1(s.encode()).hexdigest()
def store_trades(rows):
    now = db.now_ts(); n = 0
    from . import batch
    for i, t in enumerate(rows):
        if i % 64 == 0: batch.check()
        k = trade_key(t)
        usd = float(t.get('size') or 0) * float(t.get('price') or 0)
        r = db.q("INSERT INTO trades VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING trade_key",
                 [k, t.get('transaction_hash'), t.get('condition_id'), t.get('token_id'), (t.get('proxy_wallet') or '').lower(), t.get('side'),
                  t.get('outcome'), t.get('outcome_index'), float(t.get('size') or 0), float(t.get('price') or 0), usd, int(t.get('timestamp') or 0), now])
        n += len(r)
    return n
def _trade_scope(conditions):
    conditions = list(dict.fromkeys(c.lower() for c in conditions))[:20]
    name = 'trades.hwm.' + hashlib.sha1(','.join(sorted(conditions)).encode()).hexdigest()[:12]
    return conditions, name


def _trade_pages(conditions, max_pages, hwm):
    cursor = None
    for _ in range(max_pages):
        response = net.get(D + '/v2/trades', {'condition': ','.join(conditions), 'limit': 500, 'cursor': cursor})
        rows = response.get('data') or []
        ts = [int(x.get('timestamp') or 0) for x in rows]
        if ts != sorted(ts, reverse=True):
            raise RuntimeError('trades tape not newest-first; refusing to checkpoint')
        cursor = (response.get('pagination') or {}).get('next_cursor')
        more = bool(ts and ts[-1] >= hwm and cursor)
        yield [x for x in rows if int(x.get('timestamp') or 0) >= hwm - 5], (ts[0] if ts else hwm), more
        if not more:
            break


def _advance_hwm(name, newest):
    with db.LOCK:
        db.set_cp(name, max(newest, int(db.get_cp(name, 0) or 0)))


def fetch_trades(conditions, max_pages=5, checkpoint=True):
    """Incremental cursor pages. A capped scan retains its watermark to preserve the gap for a later scan."""
    conditions, name = _trade_scope(conditions)
    if not conditions:
        return {'pages': 0, 'new': 0}
    hwm = int(db.get_cp(name, 0) or 0) or db.now_ts() - CFG['monitor']['first_run_lookback_s']
    pages, new, newest, more = 0, 0, hwm, False
    for rows, largest, more in _trade_pages(conditions, int(max_pages), hwm):
        pages += 1
        new += store_trades(rows)
        newest = max(newest, largest)
    if checkpoint and not more:
        _advance_hwm(name, newest)
    return {'pages': pages, 'new': new, 'hwm_before': hwm, 'hwm_after': hwm if more else newest, 'gap_possible': more}


def prepare_trades(conditions, max_pages):
    """Fetch bounded pages without writes. Check the original watermark before committing."""
    conditions, name = _trade_scope(conditions)
    previous = db.get_cp(name)
    hwm = int(previous or 0) or db.now_ts() - CFG['monitor']['first_run_lookback_s']
    pages = list(_trade_pages(conditions, max_pages, hwm))

    def commit():
        if db.get_cp(name) != previous:
            raise RuntimeError('trade watermark changed during collection')
        newest = max(hwm, *(row[1] for row in pages))
        more = pages[-1][2]
        new = sum(store_trades(rows) for rows, _, _ in pages)
        if not more:
            _advance_hwm(name, newest)
        return {'pages': len(pages), 'new': new, 'hwm_before': hwm, 'hwm_after': hwm if more else newest, 'gap_possible': more}

    return commit

def activity(wallet, end_ts=None, condition=None, limit=500, max_pages=1, type_=None):
    rows, cursor = [], None
    for _ in range(int(max_pages)):
        r = net.get(D + '/v2/activity', {'user': wallet, 'end': end_ts, 'condition': condition, 'limit': limit, 'cursor': cursor,
                                        'type': type_, 'sort_direction': 'DESC'})
        page = r.get('data') or []
        if end_ts is not None and any(int(x.get('timestamp') or 0) > int(end_ts) for x in page):
            raise RuntimeError('activity returned rows after end; refusing (leakage guard)')
        rows += page
        cursor = (r.get('pagination') or {}).get('next_cursor')
        if not cursor: break
    return rows, bool(cursor)
def user_stats(wallet):
    r = net.get(D + '/v2/user-stats', {'user': wallet})
    return r.get('data')
def book(token_id):
    try: return net.get(C + '/book', {'token_id': token_id})
    except Exception as e: return {'error': str(e)[:200]}
def market_by_condition(cid, closed=None):
    r = net.get(G + '/markets', {'condition_ids': cid, 'closed': closed})
    return r[0] if isinstance(r, list) and r else None
# ---- Polygon funding (public logs, bounded) ----
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
def _block_at(ts):
    hi = int(net.rpc('eth_blockNumber', []), 16)
    hb = net.rpc('eth_getBlockByNumber', [hex(hi), False]); hts = int(hb['timestamp'], 16)
    guess = max(1, hi - int((hts - ts) / 2.0))
    for _ in range(3):
        b = net.rpc('eth_getBlockByNumber', [hex(guess), False]); bts = int(b['timestamp'], 16)
        if abs(bts - ts) < 30: break
        guess = max(1, guess - int((bts - ts) / 2.0))
    return guess
def funding(wallet, before_ts, window_hours=72, max_calls=40):
    """Collateral ERC-20 transfers INTO wallet in [before_ts - window, before_ts]. Only data dated before `before_ts` is returned."""
    w = wallet.lower(); topic_to = '0x' + '0' * 24 + w[2:]
    b_end = _block_at(int(before_ts)); b_start = max(1, b_end - int(window_hours * 3600 / 2))
    step = int(CFG['apis']['polygon_logs_max_range']); calls = 0; out = []
    tokens = CFG['collateral_tokens']
    b = b_start
    while b <= b_end and calls < max_calls:
        e = min(b + step - 1, b_end)
        logs = net.rpc('eth_getLogs', [{'fromBlock': hex(b), 'toBlock': hex(e), 'address': list(tokens.values()), 'topics': [TRANSFER, None, topic_to]}])
        calls += 1
        for lg in logs:
            sym = next((k for k, v in tokens.items() if v == lg['address'].lower()), lg['address'])
            out.append({'block': int(lg['blockNumber'], 16), 'tx': lg['transactionHash'], 'token': sym,
                        'from': '0x' + lg['topics'][1][-40:], 'amount': int(lg['data'], 16) / 1e6, 'log_index': int(lg['logIndex'], 16)})
        b = e + 1
    complete = b > b_end
    t0 = int(net.rpc('eth_getBlockByNumber', [hex(b_start), False])['timestamp'], 16)
    t1 = int(net.rpc('eth_getBlockByNumber', [hex(b_end), False])['timestamp'], 16)
    for o in out:  # interpolated block time (Polygon ~2 s blocks); exact for the latest inflow below
        o['ts'] = int(t0 + (t1 - t0) * (o['block'] - b_start) / max(1, b_end - b_start)); o['ts_estimated'] = True
        o['from_kind'] = 'MINT_OR_WRAP' if o['from'] == '0x' + '0' * 40 else 'TRANSFER'
    out.sort(key=lambda o: o['block'])
    for o in out[-3:]:
        o['ts'] = int(net.rpc('eth_getBlockByNumber', [hex(o['block']), False])['timestamp'], 16); o['ts_estimated'] = False
    out = [o for o in out if o['ts'] <= int(before_ts)]
    cp = {}
    for o in out: cp[o['from']] = cp.get(o['from'], 0) + 1
    return {'wallet': w, 'before_ts': int(before_ts), 'window_hours': window_hours, 'blocks': [b_start, b_end], 'rpc_calls': calls,
            'complete_window': complete, 'counterparties': dict(sorted(cp.items(), key=lambda x: -x[1])[:15]),
            'note': 'Inflows include pUSD wraps (MINT_OR_WRAP) and trade settlements; exchange contracts are not yet labelled.', 'transfers_in': out[-50:]}


def prepare_market(condition_id):
    market = market_by_condition(condition_id) or market_by_condition(condition_id, closed='true')
    fields = ('question', 'slug', 'endDate', 'closed', 'outcomes', 'outcomePrices', 'liquidityNum', 'volumeNum')

    def commit():
        return {'stored': bool(market and upsert_market(market)),
                'market': {field: (market or {}).get(field) for field in fields}}

    return commit
