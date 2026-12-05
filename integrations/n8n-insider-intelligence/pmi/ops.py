"""Allowlisted operations GPT may request in a MISSION. Typed params only; no code, no paths, no shell."""
from . import analysis, collect, features, db, protocol
from .config import ROOT
ADDR = {'type': 'string', 'pattern': '^0x[a-fA-F0-9]{40}$'}
CID = {'type': 'string', 'pattern': '^0x[a-fA-F0-9]{64}$'}
TS = {'type': 'integer', 'minimum': 1420070400, 'maximum': 4102444800}
def P(props=None, req=()):
    return {'type': 'object', 'additionalProperties': False, 'required': list(req), 'properties': props or {}}
def _inv():
    f = ROOT / 'docs' / 'MISSION_001_INVENTORY.md'
    t = f.read_text() if f.exists() else ''
    return {'file': 'docs/MISSION_001_INVENTORY.md', 'bytes': len(t.encode()), 'excerpt': t[:6000]}
def _score_wallet_entry(p):
    tr = {'trade_key': 'adhoc', 'wallet': p['wallet'].lower(), 'condition_id': p['condition_id'], 'token_id': p.get('token_id') or '',
          'side': 'BUY', 'outcome': p.get('outcome') or '?', 'usd': float(p['usd']), 'price': float(p['price']), 'event_ts': int(p['at_ts']), 'ingest_ts': db.now_ts()}
    e = features.compute_entry(tr, with_funding=bool(p.get('with_funding', False)))
    return e
OPS = {
 'system.status': {'params': P(), 'fn': lambda p: __import__('pmi.runner', fromlist=['x']).status(), 'module': 'HEALTHCHECK'},
 'inventory.get': {'params': P(), 'fn': lambda p: _inv(), 'module': 'REPLICATION_ENGINE'},
 'market.discover': {'params': P({'max_events': {'type': 'integer', 'minimum': 10, 'maximum': 1000}}), 'fn': lambda p: collect.discover(p.get('max_events')), 'module': 'MARKET_DISCOVERY'},
 'market.list': {'params': P({'asym_class': {'enum': ['HIGH', 'MEDIUM', 'LOW', 'AMBIGUOUS', 'EXCLUDED']}, 'watch_only': {'type': 'boolean'}, 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 200}}),
     'fn': lambda p: db.qd("SELECT condition_id, question, asym_class, asym_reason, liquidity, volume24h, end_date, watch FROM markets WHERE (? IS NULL OR asym_class=?) AND (NOT ? OR watch) ORDER BY volume24h DESC, condition_id LIMIT ?",
                           [p.get('asym_class'), p.get('asym_class'), bool(p.get('watch_only', False)), p.get('limit', 50)]), 'module': 'MARKET_DISCOVERY'},
 'market.set_watch': {'params': P({'condition_id': CID, 'watch': {'type': 'boolean'}}, ['condition_id', 'watch']),
     'fn': lambda p: (db.q("UPDATE markets SET watch=? WHERE condition_id=?", [p['watch'], p['condition_id']]), {'condition_id': p['condition_id'], 'watch': p['watch']})[1], 'module': 'MARKET_DISCOVERY'},
 'market.fetch': {'params': P({'condition_id': CID}, ['condition_id']),
     'fn': lambda p: collect.prepare_market(p['condition_id'])(), 'prepare': lambda p: collect.prepare_market(p['condition_id']), 'module': 'MARKET_DISCOVERY'},
 'trades.fetch': {'params': P({'condition_ids': {'type': 'array', 'minItems': 1, 'maxItems': 20, 'items': CID}, 'max_pages': {'type': 'integer', 'minimum': 1, 'maximum': 40}}, ['condition_ids']),
     'fn': lambda p: collect.fetch_trades(p['condition_ids'], p.get('max_pages', 5)),
     'prepare': lambda p: collect.prepare_trades(p['condition_ids'], p.get('max_pages', 5)), 'module': 'LIVE_MONITOR'},
 'monitor.run': {'params': P({'max_pages': {'type': 'integer', 'minimum': 1, 'maximum': 20}}), 'fn': lambda p: analysis.monitor_run(p.get('max_pages')), 'module': 'LIVE_MONITOR'},
 'position.reconstruct': {'params': P({'wallet': ADDR, 'condition_id': CID}, ['wallet', 'condition_id']), 'fn': lambda p: analysis.reconstruct_position(p['wallet'], p['condition_id']), 'module': 'REPLICATION_ENGINE'},
 'replication.case': {'params': P({'condition_id': CID, 'wallets': {'type': 'array', 'minItems': 1, 'maxItems': 20, 'items': ADDR}, 'public_event_ts': TS}, ['condition_id', 'wallets']),
     'fn': lambda p: analysis.replicate_case(p['condition_id'], p['wallets'], p.get('public_event_ts')), 'module': 'REPLICATION_ENGINE'},
 'wallet.funding': {'params': P({'wallet': ADDR, 'before_ts': TS, 'window_hours': {'type': 'integer', 'minimum': 1, 'maximum': 168}}, ['wallet', 'before_ts']),
     'fn': lambda p: collect.funding(p['wallet'], p['before_ts'], p.get('window_hours', 72)), 'module': 'WALLET_FORENSICS'},
 'wallet.history_at': {'params': P({'wallet': ADDR, 'at_ts': TS}, ['wallet', 'at_ts']), 'fn': lambda p: features._wallet_history(p['wallet'].lower(), int(p['at_ts'])), 'module': 'WALLET_FORENSICS'},
 'features.entry_at': {'params': P({'wallet': ADDR, 'condition_id': CID, 'at_ts': TS, 'usd': {'type': 'number', 'minimum': 0, 'maximum': 1e8}, 'price': {'type': 'number', 'minimum': 0, 'maximum': 1},
                                    'outcome': {'type': 'string', 'maxLength': 60}, 'token_id': {'type': 'string', 'pattern': '^[0-9]{10,90}$'}, 'with_funding': {'type': 'boolean'}}, ['wallet', 'condition_id', 'at_ts', 'usd', 'price']),
     'fn': _score_wallet_entry, 'module': 'FEATURE_ENGINE'},
 'features.leak_audit': {'params': P(), 'fn': lambda p: features.leak_audit(), 'module': 'FEATURE_ENGINE'},
 'entries.list': {'params': P({'min_level': {'type': 'number', 'minimum': 0, 'maximum': 100}, 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 200}}),
     'fn': lambda p: db.qd("SELECT entry_id, condition_id, wallet, outcome, usd, price, event_ts, anomaly_level, components, alert_id FROM entries WHERE anomaly_level>=? ORDER BY event_ts DESC, entry_id LIMIT ?", [p.get('min_level', 0), p.get('limit', 50)]), 'module': 'FEATURE_ENGINE'},
 'backtest.run': {'params': P({'min_level': {'type': 'number', 'minimum': 0, 'maximum': 100}, 'split_ts': TS, 'condition_id': CID, 'fee_per_usd': {'type': 'number', 'minimum': 0, 'maximum': 0.2}}),
     'fn': lambda p: analysis.backtest(p.get('min_level'), p.get('split_ts'), p.get('fee_per_usd', 0.02), p.get('condition_id')), 'module': 'BACKTEST_ENGINE'},
 'controls.cohort': {'params': P({'from_ts': TS, 'before_ts': TS, 'seed': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
                                 'condition_id': CID, 'asym_class': {'enum': ['HIGH', 'MEDIUM', 'LOW', 'AMBIGUOUS']},
                                 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 500}}, ['from_ts', 'before_ts', 'seed', 'limit']),
     'fn': lambda p: analysis.control_cohort(p), 'module': 'BACKTEST_ENGINE'},
 'stats.binomial': {'params': P({'wins': {'type': 'integer', 'minimum': 0}, 'n': {'type': 'integer', 'minimum': 1, 'maximum': 10000000}, 'p0': {'type': 'number', 'minimum': 0, 'maximum': 1}}, ['wins', 'n', 'p0']),
     'fn': lambda p: {'p_value_one_sided': analysis.binom_sf(p['wins'], p['n'], p['p0'])}, 'module': 'BACKTEST_ENGINE'},
 'validation.resolve': {'params': P({'max_markets': {'type': 'integer', 'minimum': 1, 'maximum': 300}}), 'fn': lambda p: analysis.resolve_markets(p.get('max_markets', 60)), 'module': 'PROSPECTIVE_VALIDATION'},
 'validation.paper_report': {'params': P(), 'fn': lambda p: analysis.paper_report(), 'module': 'PROSPECTIVE_VALIDATION'},
 'research.collect': {'params': P({'queries': {'type': 'array', 'maxItems': 10, 'items': {'type': 'string', 'maxLength': 120, 'pattern': '^[^`$<>{};|&]*$'}}, 'langs': {'type': 'array', 'maxItems': 4, 'items': {'enum': ['en', 'fr', 'pt', 'es']}},
                                 'sources': {'type': 'array', 'minItems': 1, 'maxItems': 4, 'uniqueItems': True,
                                             'items': {'enum': ['news', 'arxiv', 'github', 'hackernews']}}}),
     'fn': lambda p: analysis.research_collect(p.get('queries'), p.get('langs'), p.get('sources')),
     'prepare': lambda p: analysis.prepare_research(p.get('queries'), p.get('langs'), p.get('sources')), 'module': 'EXTERNAL_RESEARCH'},
 'research.list': {'params': P({'limit': {'type': 'integer', 'minimum': 1, 'maximum': 200}, 'only_with_wallets': {'type': 'boolean'}}),
     'fn': lambda p: analysis.research_list(p.get('limit', 30), p.get('only_with_wallets', False)), 'module': 'EXTERNAL_RESEARCH'},
 'research.set_status': {'params': P({'url': {'type': 'string', 'maxLength': 600, 'pattern': '^https?://'}, 'status': {'enum': ['UNVERIFIED'] + protocol.CASE_VERDICTS}}, ['url', 'status']),
     'fn': lambda p: (db.q("UPDATE publications SET verification_status=? WHERE url=?", [p['status'], p['url']]), {'url': p['url'], 'status': p['status']})[1], 'module': 'EXTERNAL_RESEARCH'},
 'storage.report': {'params': P(), 'fn': lambda p: analysis.storage_report(), 'module': 'STORAGE_CLEANUP'},
 'storage.cleanup': {'params': P({'dry_run': {'type': 'boolean'}}), 'fn': lambda p: analysis.storage_cleanup(p.get('dry_run', True)), 'module': 'STORAGE_CLEANUP'},
 'github.stage_note': {'params': P({'name': {'type': 'string', 'pattern': '^[A-Za-z0-9][A-Za-z0-9_\\-/]{0,120}\\.md$'}, 'markdown': {'type': 'string', 'maxLength': 60000}}, ['name', 'markdown']),
     'fn': lambda p: analysis.github_stage(p['name'], p['markdown']), 'module': 'GITHUB_SYNC'},
 'github.status': {'params': P(), 'fn': lambda p: analysis.github_status(), 'module': 'GITHUB_SYNC'},
 'report.daily': {'params': P(), 'fn': lambda p: analysis.daily_report(), 'module': 'MASTER_ORCHESTRATOR'},
 'report.diagnostic': {'params': P(), 'fn': lambda p: _diag(), 'module': 'MASTER_ORCHESTRATOR'},
 'protocol.docs_check': {'params': P(), 'fn': lambda p: _docs().check(), 'module': 'GITHUB_SYNC'},
 'protocol.send_pack': {'params': P(), 'fn': lambda p: _docs().send_pack('mission_request'), 'module': 'GITHUB_SYNC'},
}
def _diag():
    from . import chain
    r = chain.diagnostic(queue=True); return {'verdict': r['chain']['verdict'], 'queued': r.get('queued')}
def _docs():
    from . import docs_pack
    return docs_pack
# These operations either read state or return an ordered commit for their writes.
NETWORK_BATCH = {'market.fetch', 'trades.fetch', 'position.reconstruct', 'replication.case', 'wallet.funding', 'research.collect'}
BATCH = NETWORK_BATCH | {'market.list', 'features.leak_audit', 'entries.list', 'backtest.run', 'stats.binomial',
                         'controls.cohort', 'research.list'}
for name in BATCH:
    OPS[name].update(batch=True, network=name in NETWORK_BATCH)

def catalogue():
    return {name: {'module': 'POLYMARKET_' + op['module'], 'params_schema': op['params'], 'batch': op.get('batch', False), 'batch_network': op.get('network', False)} for name, op in OPS.items()}
