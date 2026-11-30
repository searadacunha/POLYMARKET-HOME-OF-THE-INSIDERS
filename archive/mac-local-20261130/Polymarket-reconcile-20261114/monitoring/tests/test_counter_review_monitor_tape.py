"""Findings monitor-F2 and monitor-F3 of the independent counter-review of 15 November 2026 (GPT through the Codex CLI),
each reproduced by a reviewer that did not write the fix. Offline."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_monitor_regressions import Base, fill, T, store, detect, collect, net, tapefeat   # noqa: E402


class CounterReview(Base):
    def test_monitor_F2_one_second_keeps_chain_order_A_B_A(self):
        con = self.db()
        a = fill(tx="0xa", block=5, ts=200, shares=100.0, cash=41.0, price=0.41)
        b = dict(a, shares=100.0, cash=95.0, price=0.95)
        with con:
            store.add_fills(con, [dict(a, log_index=0), dict(b, log_index=1), dict(a, log_index=2)], "chain")
            store.add_fills(con, [dict(a, log_index=-1, block=None)], "api")      # older snapshot: only the first A
        prices = [r[5] for r in store.tape(con, "0xc1", 0, 999)]
        self.assertEqual(prices, [0.41, 0.95, 0.41])

    def test_monitor_F3_buyer_of_exactly_1000_is_followed(self):
        con = self.db()
        f = fill(tx="0xa", log_index=3, block=5, ts=T + 10, wallet="0xbuyer", shares=7000.0, cash=1000.0, price=1000.0 / 7000.0)
        with con:
            store.add_fills(con, [f], "chain")
            store.add_fills(con, [dict(f, log_index=-1, block=None, cash=7000.0 * 0.142857, price=0.142857)], "api")
        asked = []
        self.patch(collect, "baseline", lambda c, w, t: asked.append((w, t)) or {"prior_markets": 99, "first_activity": None})
        detect.followup(con, {"condition_id": "0xc1", "side": "YES", "t_first": T, "features": {"initiator": "0xinit"}, "funding": []}, T + 5000)
        self.assertEqual(asked, [("0xbuyer", T + 10)])

    # monitor-F4 (`run --once` ends with code 0 after a source error) is the behaviour of the main branch, kept on
    # purpose: test_monitor_regressions.Main.test_main_f_SAME_a_source_error_is_printed_not_journaled.


if __name__ == "__main__":
    unittest.main()
