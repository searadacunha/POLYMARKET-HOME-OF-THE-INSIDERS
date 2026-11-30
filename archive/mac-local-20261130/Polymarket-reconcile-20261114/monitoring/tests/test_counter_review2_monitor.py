"""Findings of the second independent counter-review of 15 November 2026 (GPT through the Codex CLI), which attacked the
corrections of the first: each scenario was first reproduced by a reviewer that did not write the fix (agents4/, the test
failed on the corrected code before this change). Offline. Phi_monitor: the order of one second of the tape when the
chain lacks a row (m2-R2-001), an alert without the money its initiator received, in a backtest after a failed run
(m2-R2-002) and live after a short answer of a logs node that is behind (m2-R2-003)."""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_counter_review_monitor_funding as world                                    # noqa: E402  (its classes are not imported here)
from test_monitor_regressions import Base, fill, T, store, collect, net, tapefeat         # noqa: E402
from phi_monitor import chain, detect                                                    # noqa: E402

ACCOUNT, T_FIRST, T_ALERT = world.ACCOUNT, world.T_FIRST, world.T_ALERT


class Tape(Base):
    def test_m2_R2_001_a_row_only_the_api_holds_keeps_its_place_in_the_api_order(self):
        con = self.db()
        a = dict(fill(tx="0xa", block=5, ts=T, wallet="0xw", token_id="1"), shares=1000.0, cash=500.0, price=0.5)
        with con:                                        # the chain holds A1 and A2; the log of B could not be decoded
            store.add_fills(con, [dict(a, tx="0xa1", log_index=0), dict(a, tx="0xa2", log_index=1)], "chain")
        def api(tx, size, price):
            return {"transaction_hash": tx, "timestamp": T, "proxy_wallet": "0xW", "token_id": "1", "side": "BUY", "size": size, "price": price}
        page = {"data": [api("0xb", 100, 0.95), api("0xa2", 1000, 0.5), api("0xa1", 1000, 0.5)], "pagination": {"has_more": False}}
        self.patch(net, "get_json", lambda url: page)
        collect.fetch_tape(con, "0xc1", T - 100)
        rows = store.tape(con, "0xc1", 0, T + 999)
        self.assertEqual([r[5] for r in rows], [0.5, 0.5, 0.95])
        self.assertEqual(tapefeat.alert_features(rows, "YES", 0.03, T, T + 900)[1], "price_above_post_max")

    def test_the_chain_rows_of_a_second_keep_their_order_around_a_row_only_the_api_holds(self):
        con = self.db()
        a = dict(fill(tx="0xa", block=5, ts=T, wallet="0xw", token_id="1"), shares=1000.0, cash=500.0, price=0.5)
        b = dict(a, shares=10.0, cash=9.0, price=0.9)
        with con:                                        # chain: A, B, A ; the API holds one more row, C, between its two A
            store.add_fills(con, [dict(a, tx="0x1", log_index=0), dict(b, tx="0x2", log_index=1), dict(a, tx="0x3", log_index=2)], "chain")
        def api(tx, size, price):
            return {"transaction_hash": tx, "timestamp": T, "proxy_wallet": "0xW", "token_id": "1", "side": "BUY", "size": size, "price": price}
        page = {"data": [api("0x2", 10, 0.9), api("0x3", 1000, 0.5), api("0x9", 20, 0.7), api("0x1", 1000, 0.5)], "pagination": {"has_more": False}}
        self.patch(net, "get_json", lambda url: page)
        collect.fetch_tape(con, "0xc1", T - 100)
        self.assertEqual([r[5] for r in store.tape(con, "0xc1", 0, T + 999)], [0.5, 0.7, 0.9, 0.5])


class Funding(unittest.TestCase):
    def test_m2_R2_002_a_backtest_run_again_after_a_failed_one_reads_the_funding(self):
        con, _ = world.F1.world(self, True)
        cid, side = con.execute("select condition_id, side from candidates").fetchone()
        with self.assertRaises(net.SourceError):         # run 1: the baseline is stored, then the head request fails
            detect.backtest(con, cid, T_FIRST - 600, T_ALERT + 1200)
        self.assertEqual((con.execute("select count(*) from baselines").fetchone()[0], con.execute("select count(*) from funding").fetchone()[0]), (1, 0))
        out = detect.backtest(con, cid, T_FIRST - 600, T_ALERT + 1200)
        self.assertTrue(out[side].get("funding"), f"alert without the money its initiator received: {out[side]}")

    def test_control_a_healthy_backtest_has_the_funding(self):
        con, _ = world.F1.world(self, False)
        cid, side = con.execute("select condition_id, side from candidates").fetchone()
        self.assertTrue(detect.backtest(con, cid, T_FIRST - 600, T_ALERT + 1200)[side]["funding"])

    def test_m2_R2_003_a_short_funding_answer_is_read_again_and_the_stored_alert_updated(self):
        con, _ = world.F1.world(self, False)
        lag, pay = [True], chain.transfers_to
        chain.head = lambda: 10000; chain.block_at = lambda ts: 9280         # the range ends 700 blocks before the head: not settled
        chain.transfers_to = lambda addr, a, b, **k: [] if lag[0] else pay(addr, a, b, **k)
        detect.scan(con, now=T_ALERT + 60)
        self.assertEqual(con.execute("select state from candidates").fetchone()[0], "alerted")
        self.assertEqual(json.loads(con.execute("select body from alerts").fetchone()[0])["funding"], [])
        lag[0] = False                                   # the logs node catches up
        detect.scan(con, now=T_ALERT + 120)
        body = json.loads(con.execute("select body from alerts").fetchone()[0])
        self.assertTrue(body["funding"], "the stored alert never got the money its initiator received")
        self.assertTrue(any(r.startswith(detect.DEPOSITS) for r in body["reasons"]))
        self.assertEqual(con.execute("select count(*) from journal where kind='funding'").fetchone()[0], 1)
        detect.scan(con, now=T_ALERT + 180)              # nothing new: nothing written again
        self.assertEqual(con.execute("select count(*) from journal where kind='funding'").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
