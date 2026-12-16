"""The SQLite stores of phi_monitor and phi_engine, created by their own connect(): every index the schema declares
exists on the declared columns, and the lookups the code runs are answered through an index (EXPLAIN QUERY PLAN), except
the lookups listed in SCANS: those that read a whole table until their index was added to the schema on 2026-11-29 are
asserted to use it, and the two that no index can serve are asserted as the scans they are.

Each SQL text below is checked to appear verbatim in the named source file, so a changed query fails here until it is
re-listed. Not listed on purpose: the status and export commands of __main__.py (whole-table counts and listings), the
journal tail (`order by seq desc limit 1` reads one row of the rowid tree, which EXPLAIN calls a SCAN) and feed.py's read
of the whole pending_fills table. Run from monitoring/:  python3 -B tests/test_store_indexes.py
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from phi_engine import store as engine_store    # noqa: E402
from phi_monitor import store as monitor_store  # noqa: E402

DECLARED = re.compile(r"create index if not exists (\w+) on (\w+)\(([^)]*)\)")

# (source file under monitoring/, SQL pieces as written there, SQL actually run when the code formats the text)
MONITOR = [
    ("phi_monitor/store.py", ["select value from checkpoints where key=?"], None),
    ("phi_monitor/collect.py", ["select price from fills where token_id=? and ts between ? and ? and source='chain'"], None),
    ("phi_monitor/collect.py", ["select condition_id, outcome from tokens where token_id=?"], None),
    ("phi_monitor/collect.py", ["select tags from markets where condition_id=?"], None),
    ("phi_monitor/collect.py", ["select condition_id from tokens where token_id=?"], None),
    ("phi_monitor/collect.py", ["select token_id from tokens where condition_id=?"], None),
    ("phi_monitor/collect.py", ["select lower(tx), token_id, wallet, side from fills ",
                               "where source='api' and ts>=? and token_id in (select token_id from tokens where condition_id=?)"], None),
    ("phi_monitor/collect.py", ["select body from baselines where wallet=? and as_of=?"], None),
    ("phi_monitor/collect.py", ["select * from funding where proxy=? and ts between ? and ? order by ts"], None),
    ("phi_monitor/detect.py", ["select * from markets where condition_id=?"], None),
    ("phi_monitor/detect.py", ["select ts, price from prices where token_id=? and ts between ? and ? order by ts"], None),
    ("phi_monitor/detect.py", ["select tx from fills where wallet=? and token_id=? and side='BUY' and ts between ? and ? order by ts limit 5"], None),
    ("phi_monitor/detect.py", ["select tx, ts, payer, payer_kind, payer_nonce, amount from funding where proxy=? and ts between ? and ? order by ts"], None),
    ("phi_monitor/detect.py", ["select payer, payer_kind, payer_nonce, ts from funding where proxy=? and ts<=?"], None),
    ("phi_monitor/detect.py", ["select payer, payer_kind from funding where proxy=? and ts<=?"], None),
    ("phi_monitor/detect.py", ["select max(ts) from prices where token_id=?"], None),
    ("phi_monitor/detect.py", ["select ts, price from prices where token_id=? and ts<=? order by ts"], None),
    ("phi_monitor/detect.py", ["select 1 from baselines where wallet=? and as_of=?"], None),
    ("phi_monitor/detect.py", ["select body from alerts where id=?"], None),
    ("phi_monitor/__main__.py", ["select count(*) from ws_trades where token_id in (?,?)"], None),
]
ENGINE = [
    ("phi_engine/store.py", ["select value from checkpoints where key=?"], None),
    ("phi_engine/enrich.py", ["select is_contract, nonce, tags, tags_status from addresses where address=?"], None),
    ("phi_engine/enrich.py", ["select * from historical_addresses where address=? and block=?"], None),
    ("phi_engine/enrich.py", ["select is_contract, nonce, status from historical_addresses ", "where address=? and block=?"], None),
    ("phi_engine/enrich.py", ["select tags, tags_status from addresses where address=?"], None),
    ("phi_engine/enrich.py", ["select 1 from deposits where wallet=? and tx=? and status='ok'"], None),
    ("phi_engine/enrich.py", ["select nonce from historical_addresses where address=? and block=?"], None),
    ("phi_engine/enrich.py", ["select l.root, l.tx from links l join link_provenance p ", "on (p.wallet=l.wallet and p.root=l.root and p.tx=l.tx) ",
                              "where l.wallet=? and l.ts<? and l.ts>=? and p.validator='receipt_guard_v1'"], None),
    ("phi_engine/enrich.py", ["select count(distinct l.wallet) from links l join link_provenance p ",
                              "on (p.wallet=l.wallet and p.root=l.root and p.tx=l.tx) ", "where l.root=? and l.ts<? and p.validator='receipt_guard_v1'"], None),
    ("phi_engine/enrich.py", ["select en.wallet, en.t, m.event_slug from links l ", "join link_provenance p on (p.wallet=l.wallet and p.root=l.root and p.tx=l.tx) ",
                              "join entries en on en.wallet=l.wallet ", "join markets m on m.condition_id=en.condition_id ",
                              "where l.root=? and l.wallet!=? and en.t<=? and l.ts<=en.t ", "and p.validator='receipt_guard_v1'"], None),
    ("phi_engine/enrich.py", ["select ts, wallet, token_id, side, cash, price from fills where token_id in (?,?) and cash>=? and ts<? and ts>=? order by ts"], None),
    ("phi_engine/enrich.py", ["select token_id, price from fills where token_id in (?,?) and cash>=? and ts<=? order by ts desc limit 1"], None),
    ("phi_engine/enrich.py", ["select count(*) from fills f join tokens t on t.token_id=f.token_id join markets m on m.condition_id=t.condition_id ",
                              "where f.wallet=? and f.cash>=? and f.ts<? and m.family!='EXCLUDED'"], None),
    ("phi_engine/enrich.py", ["select * from markets where condition_id=?"], None),
    ("phi_engine/enrich.py", ["select * from entries where state in ('new','watching') and next_try<=? order by next_try, t limit ?"], None),
    ("phi_engine/enrich.py", ["select fetched from views where wallet=? and condition_id=? and oi=?"], None),
    ("phi_engine/enrich.py", ["select 1 from fills where wallet=? and token_id=? and side='BUY' and seen>? limit 1"], None),
    ("phi_engine/feed.py", ["select distinct wallet from entries where state in ('new','watching')"], None),
    ("phi_engine/feed.py", ["select * from tokens where token_id=?"], None),
    ("phi_engine/feed.py", ["select rowid, * from fills where %s and side='BUY' and cash>=? and price<=? order by rowid limit ?"],
     "select rowid, * from fills where rowid>? and side='BUY' and cash>=? and price<=? order by rowid limit ?"),
    ("phi_engine/feed.py", ["select family, end_ts from markets where condition_id=?"], None),
    ("phi_engine/report.py", ["select tx, log_index, block, ts, exchange, cash, price, counterparty from fills where wallet=? and token_id=? and side='BUY' ",
                              "and ts<=? order by ts limit 12"], None),
    ("phi_engine/report.py", ["select tx, ts, usdc, payer, via, block, sha256 from deposits where wallet=? and ts<? order by ts desc limit 3"], None),
    ("phi_engine/report.py", ["select is_contract, nonce, status from historical_addresses where address=? and block=?"], None),
    ("phi_engine/report.py", ["select l.root, l.kind, l.tx, l.ts from links l join link_provenance p ", "on (p.wallet=l.wallet and p.root=l.root and p.tx=l.tx) ",
                              "where l.wallet=? and l.ts<? and p.validator='receipt_guard_v1'"], None),
    ("phi_engine/__main__.py", ["select body from views where wallet=? and condition_id=? and oi=?"], None),
    ("phi_engine/__main__.py", ["select oi from alerts where id=?"], None),
]
# Lookups that read a whole table when this test was written, on 2026-11-29: (store, file, pieces, SQL run, scanned table, the index
# added to the schema since, or None when no index helps).
SCANS = [
    (monitor_store, "phi_monitor/store.py", ["select f.ts, f.wallet, f.side, t.outcome, f.shares, f.price, f.source, f.tx from fills f join tokens t on t.token_id=f.token_id ",
                                             "where t.condition_id=? and f.ts between ? and ? order by f.ts, f.block, f.log_index"], None,
     "t", "create index tokens_condition on tokens(condition_id)"),
    (monitor_store, "phi_monitor/collect.py", ["delete from fills ", "where source='api' and ts>=? and token_id in (select token_id from tokens where condition_id=?)"], None,
     "tokens", "create index tokens_condition on tokens(condition_id)"),
    (monitor_store, "phi_monitor/detect.py", ["select min(f.ts), max(f.ts) from fills f join tokens t on t.token_id=f.token_id where t.condition_id=?"], None,
     "t", "create index tokens_condition on tokens(condition_id)"),
    (monitor_store, "phi_monitor/detect.py", ["select condition_id, side, first_seen from candidates where state in ('new','pending') order by first_seen %s limit ?"],
     "select condition_id, side, first_seen from candidates where state in ('new','pending') order by first_seen asc limit ?",
     "candidates", "create index candidates_state on candidates(state, first_seen)"),
    (monitor_store, "phi_monitor/detect.py", ["select body from alerts where t_alert > ? order by t_alert desc limit 3"], None,
     "alerts", "create index alerts_t on alerts(t_alert)"),
    # ts<=as_of keeps nearly every funding row: an index on ts would not help, the query has to start from the event's fills.
    (monitor_store, "phi_monitor/detect.py", ["select distinct fu.proxy from funding fu where fu.ts<=? and exists (select 1 from fills f join tokens t on t.token_id=f.token_id ",
                                              "join markets m on m.condition_id=t.condition_id where f.wallet=fu.proxy and m.event_slug=? and f.ts<=?)"], None,
     "fu", None),
    (engine_store, "phi_engine/enrich.py", ["select token_id from tokens where condition_id=? order by oi"], None,
     "tokens", "create index tokens_condition on tokens(condition_id, oi)"),
    (engine_store, "phi_engine/enrich.py", ["select token_id from tokens where condition_id=? and oi=?"], None,
     "tokens", "create index tokens_condition on tokens(condition_id, oi)"),
    (engine_store, "phi_engine/report.py", ["select token_id from tokens where condition_id=? and oi=?"], None,
     "tokens", "create index tokens_condition on tokens(condition_id, oi)"),
    (engine_store, "phi_engine/__main__.py", ["select token_id, oi from tokens where condition_id=?"], None,
     "tokens", "create index tokens_condition on tokens(condition_id, oi)"),
    # A LIKE with a leading wildcard cannot use a b-tree index.
    (engine_store, "phi_engine/enrich.py", ["select address from addresses where tags like '%Polymarket%'"], None, "addresses", None),
]


def plan(con, sql):
    """The detail lines of EXPLAIN QUERY PLAN for `sql`, every parameter bound to null."""
    return [row[3] for row in con.execute("explain query plan " + sql, [None] * sql.count("?"))]


def scans(lines):
    """The plan lines that read a whole table or a whole index."""
    return [line for line in lines if line.startswith("SCAN ")]


def source(name):
    with open(os.path.join(HERE, "..", name), encoding="utf-8") as f:
        return f.read()


class Indexes(unittest.TestCase):
    def store(self, module):
        con = module.connect(":memory:")
        self.addCleanup(con.close)
        return con

    def test_every_declared_index_exists_on_its_columns(self):
        for module in (monitor_store, engine_store):
            con, declared = self.store(module), DECLARED.findall(module.SCHEMA)
            self.assertGreaterEqual(len(declared), 4, module.__name__)
            for name, table, columns in declared:
                with self.subTest(store=module.__name__, index=name):
                    self.assertIn(name, [r[1] for r in con.execute(f"pragma index_list({table})")])
                    self.assertEqual([r[2] for r in con.execute(f"pragma index_info({name})")], [c.strip() for c in columns.split(",")])

    def test_the_plan_reader_tells_a_scan_from_a_search(self):
        # Negative and positive control on one table: price has no index, token_id leads fills_token_ts.
        con = self.store(monitor_store)
        self.assertEqual(scans(plan(con, "select * from fills where price=?")), ["SCAN fills"])
        self.assertEqual(plan(con, "select * from fills where token_id=?"), ["SEARCH fills USING INDEX fills_token_ts (token_id=?)"])

    def test_the_lookups_of_the_code_use_an_index(self):
        for module, lookups in ((monitor_store, MONITOR), (engine_store, ENGINE)):
            con = self.store(module)
            for name, pieces, run in lookups:
                sql = run or "".join(pieces)
                with self.subTest(file=name, sql=sql):
                    self.assertTrue(all(p in source(name) for p in pieces), "the query is no longer written this way in the code")
                    lines = plan(con, sql)
                    self.assertEqual(scans(lines), [], lines)
                    self.assertTrue(any(" USING " in line for line in lines), lines)

    def test_the_full_scans_found_on_2026_11_29_are_gone_and_the_two_inherent_ones_are_named(self):
        for module, name, pieces, run, table, fix in SCANS:
            sql = run or "".join(pieces)
            with self.subTest(file=name, sql=sql):
                self.assertTrue(all(p in source(name) for p in pieces), "the query is no longer written this way in the code")
                lines = plan(self.store(module), sql)
                if fix:   # the index that removes the scan is now part of the store's own schema
                    self.assertIn(fix.replace("create index ", "create index if not exists ") + ";", module.SCHEMA)
                    self.assertEqual(scans(lines), [], lines)
                else:     # no index can serve this lookup: it is asserted as it is, so that nobody takes it for covered
                    self.assertTrue(any(line.startswith(f"SCAN {table}") for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
