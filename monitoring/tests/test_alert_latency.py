"""The delay between a trade and its alert, as phi_engine computes it and the radar reuses it.

phi_engine/report.build writes seconds_from_trade_to_alert = floor(detected_at - t_alert); radar/record.build rebuilds the
emission time as t_alert + that delay, and radar/context.assessment refuses an alert emitted before its trigger. The
trades, the deposit and the clock below are fixed, so every delay is known by subtraction.
    cd monitoring && python3 -B -m unittest tests.test_alert_latency -v"""
import os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from test_engine import COND, FUNDER, POOL, T0, TOK_YES, W1, activity, chain_rpc, db, gamma, swap_receipt   # noqa: E402
from phi_engine import enrich, feed                        # noqa: E402
from radar import context, record                          # noqa: E402

# One wallet: a deposit at T0 - 100, a first buy of 2,000 at T0 (C1 fires on it), then buys that take it past 10,000 at
# T0 + 300 (C7 fires there). The data timestamps of the two alerts are therefore T0 and T0 + 300.
ROWS = {W1: [[T0 - 100, "D", None, None, 40000.0, None, None, "0xdep1"], [T0, "T", COND, "BUY", 2000.0, 0.06, 0, None],
             [T0 + 60, "T", COND, "BUY", 5000.0, 0.10, 0, None], [T0 + 300, "T", COND, "BUY", 4000.0, 0.30, 0, None]]}


class Latency(unittest.TestCase):
    def alerts(self, clock):
        """{class: (engine alert, radar record)} of the scenario evaluated when the local clock reads `clock`."""
        con, _ = db(self)
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("0xentry" + W1[-2:], 1, 500, T0, "0xe111180000d2663c0091e4f400237545b87b996b",
                                                                         W1, "0x0", TOK_YES, "BUY", 2000.0 / 0.06, 2000.0, 0.0, 0.06, T0 + 6.0)); con.commit()
        feed.open_entries(con, 0, get_json=gamma())
        e = dict(con.execute("select * from entries where wallet=?", (W1,)).fetchone())
        rpc = chain_rpc({"0xdep1": swap_receipt(W1, 39_991_000_000, 900)}, [(W1, FUNDER, 40_000_000_000, 880, "0xfund1"), (W1, POOL, 39_991_000_000, 900, "0xdep1")])
        found, _ = enrich.evaluate(con, e, rpc=rpc, get_json=activity(ROWS), now=lambda: clock)
        return {a["class"]: (a, record.build(a, "0" * 64, clock + 5)) for a in found}

    def delays(self, clock):
        got = self.alerts(clock)
        return {cls: (got[cls][0]["t_alert"], got[cls][0]["seconds_from_trade_to_alert"], got[cls][1]["emitted_t"],
                      got[cls][1]["data_latency"]["seconds_from_trade_to_alert"]) for cls in ("C1_FRESH_FUNDED_BET", "C7_HEAVY_NEWCOMER")}

    def test_the_delay_is_the_clock_at_detection_minus_the_trade_time(self):
        self.assertEqual(self.delays(T0 + 400), {"C1_FRESH_FUNDED_BET": (T0, 400, T0 + 400, 400), "C7_HEAVY_NEWCOMER": (T0 + 300, 100, T0 + 400, 100)})

    def test_an_alert_stamped_before_its_data_keeps_its_negative_delay(self):
        # a clock 50 s behind the block of the C7 trade: the delay is reported as -50, not clipped to zero
        self.assertEqual(self.delays(T0 + 250), {"C1_FRESH_FUNDED_BET": (T0, 250, T0 + 250, 250), "C7_HEAVY_NEWCOMER": (T0 + 300, -50, T0 + 250, -50)})

    def test_the_radar_does_not_assess_an_alert_emitted_before_its_trigger(self):
        late = self.alerts(T0 + 250)["C7_HEAVY_NEWCOMER"][1]
        answer = context.assessment(None, late)     # refused before any read of the archive, so no database is needed
        self.assertEqual((answer["status"], answer["as_of"], late["trigger_t"]), ("unknown", T0 + 250, T0 + 300))

    def test_a_fraction_of_a_second_is_floored(self):
        # time.time() gives fractions; the delay is floored: 400.7 s is written as 400, and the radar's emission time moves back by 0.7 s
        self.assertEqual(self.delays(T0 + 400.7)["C1_FRESH_FUNDED_BET"], (T0, 400, T0 + 400, 400))

    def test_an_alert_less_than_a_second_before_its_data_keeps_a_negative_delay(self):
        # 0.5 s before the C7 trade: floored to -1, never written as 0 (int() did that), so the emission time stays before the
        # trigger and the radar still refuses to assess the alert
        alert, sealed = self.alerts(T0 + 299.5)["C7_HEAVY_NEWCOMER"]
        self.assertEqual((alert["seconds_from_trade_to_alert"], sealed["emitted_t"], sealed["trigger_t"]), (-1, T0 + 299, T0 + 300))
        self.assertEqual(context.assessment(None, sealed)["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
