"""Offline unit tests: decoder, pure detection functions, storage, collection logic with a fake network.
Run from the monitoring folder:  python3 -m unittest discover -s tests -v"""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from phi_monitor import chain, collect, detect, ignition, net, store, tapefeat, ws   # noqa: E402
from livecollect import trades   # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")


def fixture(name):
    with open(os.path.join(FIX, name)) as f:
        return json.load(f)


def db(case):
    con = store.connect(os.path.join(tempfile.mkdtemp(), "t.sqlite")); case.addCleanup(con.close)
    return con


class PureFunctions(unittest.TestCase):
    def test_selftests_of_the_frozen_functions(self):
        ignition._selftest(); tapefeat._selftest()

    def test_ignition_never_reads_points_after_its_time(self):
        quiet = [(i * 600, 0.03) for i in range(60)]
        jump = quiet + [(60 * 600, 0.05), (61 * 600, 0.11), (62 * 600, 0.31)]
        ig = ignition.first_ignition(jump, "YES")
        self.assertEqual(ig, ignition.first_ignition(jump + [(63 * 600, 0.99), (64 * 600, 0.01)], "YES"))
        self.assertIsNone(ignition.first_ignition(jump[:-1], "YES"))


class Decoder(unittest.TestCase):
    def test_real_logs_equal_the_data_api_rows(self):
        fx = fixture("orderfilled_20261113.json")
        got = {}
        for log in fx["logs"]:
            f = chain.decode_fill(log)
            got.setdefault(f["tx"], []).append((f["wallet"], f["token_id"], f["side"], round(f["shares"], 4), round(f["price"], 4), f["ts"]))
        self.assertEqual(set(got), set(fx["data_api_rows"]))
        for tx, rows in fx["data_api_rows"].items():
            want = sorted((r["wallet"], r["token_id"], r["side"], round(r["size"], 4), round(r["price"], 4), r["timestamp"]) for r in rows)
            self.assertEqual(sorted(got[tx]), want, tx)

    def test_removed_and_malformed_logs(self):
        log = dict(fixture("orderfilled_20261113.json")["logs"][0])
        self.assertIsNone(chain.decode_fill(dict(log, removed=True)))
        with self.assertRaises(ValueError):
            chain.decode_fill(dict(log, topics=log["topics"][:3]))
        with self.assertRaises(ValueError):
            chain.decode_fill(dict(log, data="0x" + "0" * 63 + "7" + log["data"][66:]))    # side 7 does not exist


class WebSocket(unittest.TestCase):
    def test_recorded_frames_fragments_ping_and_close(self):
        self.assertGreaterEqual(ws._selftest(), 2)

    def test_trade_prints_are_kept_and_nothing_else(self):
        msg = json.dumps([{"event_type": "last_trade_price", "asset_id": "1", "timestamp": "1794577264007", "price": "0.31", "size": "12",
                           "side": "BUY", "transaction_hash": "0xabc"}, {"event_type": "price_change", "market": "0xc"}]).encode()
        self.assertEqual(collect._ws_rows(msg, 5.0), [("1", 1794577264007, 0.31, 12.0, "BUY", "0xabc", 5.0)])
        self.assertEqual(collect._ws_rows(b"PONG", 5.0), [])


class Storage(unittest.TestCase):
    def test_fills_are_idempotent_and_journal_is_chained(self):
        con = db(self)
        f = {"tx": "0xa", "log_index": 1, "block": 5, "ts": 100, "wallet": "0xw", "counterparty": "0xc", "token_id": "1", "side": "BUY",
             "shares": 10.0, "cash": 3.0, "price": 0.3}
        self.assertEqual(store.add_fills(con, [f, dict(f, log_index=2)], "chain"), 2)
        self.assertEqual(store.add_fills(con, [f], "chain"), 0)
        store.journal(con, "alert", {"a": 1}); store.journal(con, "alert", {"a": 2})
        self.assertEqual(store.verify_journal(con), (2, None))
        con.execute("update journal set body='{\"a\": 9}' where seq=1")
        self.assertEqual(store.verify_journal(con), (0, 1))


class FakeNet:
    """Serves canned pages and counts calls; anything unexpected raises, so no test touches the network."""
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def get_json(self, url, **kw):
        self.calls.append(url)
        for key, body in self.pages:
            if key in url:
                if isinstance(body, Exception):
                    raise body
                return body
        raise AssertionError("unexpected url " + url)


def trade(ts, wallet="0xw", side="BUY", token="1", size=10.0, price=0.3, tx=None):
    return {"timestamp": ts, "proxy_wallet": wallet, "side": side, "token_id": token, "size": size, "price": price,
            "transaction_hash": tx or f"0x{ts:x}", "name": "must never be stored", "bio": "must never be stored"}


class Collection(unittest.TestCase):
    def setUp(self):
        self.con = db(self); self.real = collect.net.get_json
        store.put_market(self.con, {"condition_id": "0xc1", "yes_token": "1", "no_token": "2"})

    def tearDown(self):
        collect.net.get_json = self.real

    def test_tape_follows_the_cursor_and_a_second_read_does_not_double_rows(self):
        p1 = {"data": [trade(500), trade(400)], "pagination": {"has_more": True, "next_cursor": "C2"}}
        p2 = {"data": [trade(300), trade(90)], "pagination": {"has_more": True, "next_cursor": "C3"}}
        fake = FakeNet([("cursor=C2", p2), ("condition=0xc1", p1)]); collect.net.get_json = fake.get_json
        r = collect.fetch_tape(self.con, "0xc1", 100)
        self.assertEqual((r["rows"], r["pages"], r["complete"]), (3, 2, True))          # the row at 90 is below the window
        collect.fetch_tape(self.con, "0xc1", 100)
        self.assertEqual(self.con.execute("select count(*) from fills").fetchone()[0], 3)
        self.assertEqual([x[0] for x in store.tape(self.con, "0xc1", 0, 999)], [300, 400, 500])
        cols = [d[1] for d in self.con.execute("pragma table_info(fills)")]
        self.assertFalse({"name", "bio", "pseudonym"} & set(cols))

    def test_tape_refuses_a_stream_that_is_not_newest_first(self):
        bad = {"data": [trade(400), trade(500)], "pagination": {"has_more": False, "next_cursor": None}}
        collect.net.get_json = FakeNet([("condition=0xc1", bad)]).get_json
        with self.assertRaises(net.SourceError):
            collect.fetch_tape(self.con, "0xc1", 100)

    def test_tape_too_deep_stores_nothing(self):
        pages = [{"data": [trade(500 - i)], "pagination": {"has_more": True, "next_cursor": str(i + 1)}} for i in range(3)]
        collect.net.get_json = FakeNet([("cursor=1", pages[1]), ("cursor=2", pages[2]), ("condition=0xc1", pages[0])]).get_json
        self.assertEqual(collect.fetch_tape(self.con, "0xc1", 100, max_pages=3), {"rows": 0, "pages": 3, "complete": False})
        self.assertEqual(self.con.execute("select count(*) from fills").fetchone()[0], 0)

    def test_incomplete_or_inconsistent_refresh_preserves_the_previous_tape(self):
        def refresh(page):
            collect.net.get_json = FakeNet([("condition=0xc1", page)]).get_json
            return collect.fetch_tape(self.con, "0xc1", 100)

        terminal = {"has_more": False, "next_cursor": None}
        refresh({"data": [trade(500)], "pagination": terminal})
        before = store.tape(self.con, "0xc1", 0, 999)
        self.assertEqual(len(before), 1)
        for page in ({"data": []}, {"data": [], "pagination": {"has_more": True}},
                     {"data": [trade(500)], "pagination": {"has_more": True, "next_cursor": "loop"}},
                     {"data": [], "pagination": terminal}, {"data": [trade(600), trade(550)], "pagination": terminal},
                     {"data": [trade(500, price=float("nan"))], "pagination": terminal},
                     {"data": [trade(500, size=None)], "pagination": terminal},
                     {"data": [dict(trade(500), transaction_hash="")], "pagination": terminal},
                     {"data": [trade(600, token="unknown"), trade(500)], "pagination": terminal}):
            with self.subTest(page=page), self.assertRaises(net.SourceError):
                refresh(page)
            self.assertEqual(store.tape(self.con, "0xc1", 0, 999), before)
        self.assertEqual(refresh({"data": [trade(600), trade(500)], "pagination": terminal})["rows"], 2)

    def test_failed_insert_rolls_back_even_after_the_old_tape_was_removed(self):
        page = {"data": [trade(500)], "pagination": {"has_more": False, "next_cursor": None}}
        collect.net.get_json = FakeNet([("condition=0xc1", page)]).get_json
        collect.fetch_tape(self.con, "0xc1", 100)
        self.con.execute("create trigger test_ignore before insert on fills begin select raise(ignore); end")
        with self.assertRaises(net.SourceError):
            collect.fetch_tape(self.con, "0xc1", 100)
        self.assertEqual([r[0] for r in store.tape(self.con, "0xc1", 0, 999)], [500])

    def test_equal_fills_in_distinct_transactions_survive_reconciliation(self):
        page = {"data": [trade(500, tx="0xb")], "pagination": {"has_more": False, "next_cursor": None}}
        collect.net.get_json = FakeNet([("condition=0xc1", page)]).get_json
        collect.fetch_tape(self.con, "0xc1", 100)
        fill = dict(trade(500), wallet="0xw", ts=500, tx="0xa", log_index=1, cash=3.0, shares=10.0)
        store.add_fills(self.con, [fill], "chain")
        self.assertEqual(len(store.tape(self.con, "0xc1", 0, 999)), 2)

    def test_invalid_prior_page_cannot_advance_a_live_mark(self):
        mark = {"t": 100, "tx": "old"}
        valid = {"data": [trade(500)], "pagination": {"has_more": True, "next_cursor": "c1"}}
        for bad in ({"data": []}, {"data": [trade(400)], "pagination": {"has_more": True}},
                    {"data": [{"transaction_hash": "x"}], "pagination": {"has_more": False, "next_cursor": None}}, valid):
            with self.subTest(bad=bad):
                result = trades.walk_trades(lambda cursor: trades.parse_trade_page(valid if cursor is None else bad), mark,
                                   lambda _: False, floor=0)
                self.assertFalse(result["complete"])
                self.assertIsNotNone(result["error"])
                self.assertEqual(len(result["rows"]), 1)
            self.assertEqual(mark, {"t": 100, "tx": "old"})

    def test_an_http_error_is_never_an_empty_tape(self):
        collect.net.get_json = FakeNet([("condition=0xc1", net.SourceError("HTTP 500", 500))]).get_json
        with self.assertRaises(net.SourceError):
            collect.fetch_tape(self.con, "0xc1", 100)

    def test_an_empty_activity_answer_is_never_a_wallet_without_history(self):
        collect.net.get_json = FakeNet([("v2/activity", {"data": [], "pagination": {}})]).get_json
        with self.assertRaises(net.SourceError):             # the wallet has just traded: no row at all means the source is behind
            collect.baseline(self.con, "0xw", 1000)
        collect.net.get_json = FakeNet([("v2/activity", {"pagination": {}})]).get_json
        with self.assertRaises(net.SourceError):
            collect.baseline(self.con, "0xw", 1000)

    def test_one_fill_held_by_the_chain_and_by_the_data_api_counts_once(self):
        f = {"tx": "0xa", "log_index": 3, "block": 5, "ts": 200, "wallet": "0xw", "counterparty": "0xe", "token_id": "1", "side": "BUY", "shares": 10.0,
             "cash": 3.0, "price": 0.3}
        store.add_fills(self.con, [f, dict(f, log_index=4)], "chain")                       # two identical fills on chain
        store.add_fills(self.con, [dict(f, log_index=-1, block=None), dict(f, log_index=-2, block=None), dict(f, log_index=-3, block=None, ts=210)], "api")
        rows = store.tape(self.con, "0xc1", 0, 999)
        self.assertEqual([r[0] for r in rows], [200, 200, 210])                              # two, not four; the row only the API holds is kept

    def test_a_failed_profile_read_is_never_a_missing_date(self):
        first = {"data": [{"timestamp": 1000, "type": "TRADE"}], "pagination": {}}
        collect.net.get_json = FakeNet([("sort_direction=ASC", first), ("v2/activity", {"data": [], "pagination": {}})]).get_json
        self.addCleanup(setattr, collect.net, "fetch", collect.net.fetch)
        collect.net.fetch = lambda url, **kw: (503, b"")
        with self.assertRaises(net.SourceError):
            collect.baseline(self.con, "0xw", 1000)
        collect.net.fetch = lambda url, **kw: (404, b"{}")
        self.assertIsNone(collect.baseline(self.con, "0xw", 1000)["profile_created"])

    def test_prices_are_read_14_days_back_once_then_only_what_is_new(self):
        now, asked = 1_800_000_000, []
        self.addCleanup(setattr, collect, "fetch_prices", collect.fetch_prices)
        collect.fetch_prices = lambda con, token, start, end: asked.append((start, end))
        self.con.execute("insert into candidates values('0xc1','YES',?,'pending','')", (now,))
        detect.scan(self.con, now=now)
        self.con.execute("insert into prices values('1',?,0.03)", (now - 600,))
        detect.scan(self.con, now=now + 600)
        self.assertEqual(asked, [(now - 14 * 86400, now), (now - 600 - 3600, now + 600)])


class ChainWatch(unittest.TestCase):
    def setUp(self):
        self.con = db(self); self.real = (chain.fills, chain.head)
        self.asked = []

        def fills(a, b, bad=None):
            self.asked.append((a, b))
            return [{"tx": f"0x{n:x}", "log_index": 0, "block": n, "ts": 1000 + 2 * n, "wallet": "0xw", "counterparty": "0xe", "token_id": "9",
                     "side": "BUY", "shares": 100.0, "cash": 2.0, "price": 0.02} for n in range(a, b + 1)]
        chain.fills = fills

    def tearDown(self):
        chain.fills, chain.head = self.real

    def test_resume_from_checkpoint_without_gap_or_duplicate(self):
        r1 = collect.watch_chain(self.con, head=1000)                      # first start: one block, no history claimed
        self.assertEqual((r1["from"], r1["to"]), (997, 997))
        r2 = collect.watch_chain(self.con, head=1050)
        self.assertEqual((r2["from"], r2["to"], r2["fills"]), (998, 1047, 50))
        self.assertEqual(collect.watch_chain(self.con, head=1050)["fills"], 0)
        blocks = [r[0] for r in self.con.execute("select block from fills order by block")]
        self.assertEqual(blocks, list(range(997, 1048)))

    def test_a_long_outage_is_caught_up_without_a_hole(self):
        collect.watch_chain(self.con, head=1000)
        head = 1000 + collect.MAX_CATCHUP + 500
        for _ in range(10):
            if collect.watch_chain(self.con, head=head)["behind"] == 0:
                break
        blocks = [r[0] for r in self.con.execute("select block from fills order by block")]
        self.assertEqual(blocks, list(range(997, head - collect.CONFIRMATIONS + 1)))       # every block of the outage was read
        self.assertEqual(self.con.execute("select count(*) from journal where kind='gap'").fetchone()[0], 0)
        lag = [json.loads(r[0]) for r in self.con.execute("select body from journal where kind='catching_up'")]
        self.assertEqual((len(lag), lag[0]["from_block"]), (1, 998))                       # and the lag was written down once

    def test_an_excluded_kind_stays_excluded_after_its_token_is_known(self):
        store.put_market(self.con, {"condition_id": "0xg", "yes_token": "70", "no_token": "71", "tags": ["games"]})
        store.put_market(self.con, {"condition_id": "0xp", "yes_token": "80", "no_token": "81", "tags": ["politics"]})
        f = {"tx": "0x1", "log_index": 0, "block": 1, "wallet": "0xw", "counterparty": "0xe", "side": "BUY", "shares": 5000.0, "ts": 100000, "cash": 250.0, "price": 0.14}
        self.assertEqual(collect._trigger(self.con, dict(f, token_id="70")), 0)
        self.assertEqual(collect._trigger(self.con, dict(f, token_id="80")), 1)

    def test_trigger_needs_a_real_jump_over_a_low_reference(self):
        base = {"tx": "0x1", "log_index": 0, "block": 1, "wallet": "0xw", "counterparty": "0xe", "token_id": "7", "side": "BUY", "shares": 5000.0}
        t = 100000
        store.add_fills(self.con, [dict(base, tx=f"0xr{i}", ts=t - 5 * 3600 + i, cash=150.0, price=0.03) for i in range(6)], "chain")
        self.assertEqual(collect._trigger(self.con, dict(base, ts=t, cash=250.0, price=0.05)), 0)     # under 3x and under +0.10
        self.assertEqual(collect._trigger(self.con, dict(base, ts=t, cash=50.0, price=0.40)), 0)      # too small
        self.assertEqual(collect._trigger(self.con, dict(base, ts=t, cash=250.0, price=0.95)), 0)     # looks like a resolution
        self.assertEqual(collect._trigger(self.con, dict(base, ts=t, cash=250.0, price=0.14, side="SELL")), 0)
        self.assertEqual(collect._trigger(self.con, dict(base, ts=t, cash=250.0, price=0.14)), 1)
        self.assertEqual(collect._trigger(self.con, dict(base, ts=t + 5, cash=250.0, price=0.20)), 0)  # already a candidate


if __name__ == "__main__":
    unittest.main()
