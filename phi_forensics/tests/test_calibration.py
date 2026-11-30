"""Exact intervals, time-shifted negative controls and injected synchronisations, checked on hand-built rows with known answers."""
import random
import unittest
from unittest import mock

from phi_forensics import _legacy, calibration, compare

A, B = "0x" + "a" * 40, "0x" + "b" * 40
MARKETS = ["0x" + str(n) * 64 for n in range(1, 6)]


def buy(market, ts, tx, size=10, cash=4, index=0, side="BUY", kind="TRADE"):
    return {"type": kind, "side": side, "condition_id": market, "outcome_index": index, "size": size, "usdc_size": cash,
            "timestamp": ts, "transaction_hash": "0x" + f"{tx:064x}", "proxy_wallet": "w"}


def co_timed():
    """A and B buy four outcomes 5 to 20 seconds apart, each in its own transaction, the outcomes days apart."""
    rows = {A: [], B: []}
    for n, gap in enumerate((5, 10, 15, 20)):
        rows[A].append(buy(MARKETS[n], 1_000_000 + 200_000 * n, 10 + n))
        rows[B].append(buy(MARKETS[n], 1_000_000 + 200_000 * n + gap, 20 + n))
    return rows


def apart():
    """A and B buy the same five outcomes two hours apart: nothing to find."""
    rows = {A: [], B: []}
    for n, market in enumerate(MARKETS):
        rows[A].append(buy(market, 1_000_000 + 200_000 * n, 10 + n))
        rows[B].append(buy(market, 1_000_000 + 200_000 * n + 7200, 20 + n))
    return rows


def flags(p):
    return lambda pair: (1, p)


class ExactInterval(unittest.TestCase):
    def test_zero_and_all_of_n_have_closed_forms(self):
        low, high = calibration.clopper_pearson(0, 20)
        self.assertEqual(low, 0.0)
        self.assertAlmostEqual(high, 1 - 0.025 ** (1 / 20), places=12)   # (1 - p)^20 = 0.025
        low, high = calibration.clopper_pearson(20, 20)
        self.assertAlmostEqual(low, 0.025 ** (1 / 20), places=12)        # p^20 = 0.025
        self.assertEqual(high, 1.0)
        self.assertAlmostEqual(calibration.clopper_pearson(0, 10, level=0.90)[1], 1 - 0.05 ** (1 / 10), places=12)

    def test_one_of_twenty(self):
        low, high = calibration.clopper_pearson(1, 20)
        self.assertAlmostEqual(low, 1 - 0.975 ** (1 / 20), places=12)    # 1 - (1 - p)^20 = 0.025
        self.assertAlmostEqual((1 - high) ** 20 + 20 * high * (1 - high) ** 19, 0.025, places=12)   # P(X <= 1) = 0.025
        self.assertEqual((round(low, 5), round(high, 5)), (0.00127, 0.24873))   # published tables

    def test_refusals(self):
        for k, n in ((-1, 5), (6, 5), (0, 0)):
            with self.assertRaises(ValueError):
                calibration.clopper_pearson(k, n)


class Measure(unittest.TestCase):
    pairs = [{"a": A, "b": B, "offset_s": n, "rows": {}} for n in range(20)]

    def test_a_detector_that_always_flags_and_one_that_never_does(self):
        always = calibration.measure(flags(0.0), self.pairs, 0.05)
        self.assertEqual((always["pairs"], always["flagged"], always["rate"]), (20, 20, 1.0))
        self.assertEqual(always["interval_95"], list(calibration.clopper_pearson(20, 20)))
        never = calibration.measure(flags(1.0), self.pairs, 0.05)
        self.assertEqual((never["flagged"], never["rate"], never["interval_95"][0]), (0, 0.0, 0.0))
        self.assertAlmostEqual(never["interval_95"][1], 1 - 0.025 ** (1 / 20), places=12)

    def test_threshold_is_inclusive_and_rows_are_not_returned(self):
        self.assertEqual(calibration.measure(flags(0.05), self.pairs[:3], 0.05)["flagged"], 3)
        self.assertEqual(calibration.measure(flags(0.0501), self.pairs[:3], 0.05)["flagged"], 0)
        first = calibration.measure(flags(0.2), self.pairs[:1], 0.05)["results"][0]
        self.assertEqual(first, {"a": A, "b": B, "offset_s": 0, "statistic": 1, "p_value": 0.2, "flagged": False})

    def test_no_pair(self):
        got = calibration.measure(flags(0.0), [], 0.05)
        self.assertEqual((got["pairs"], got["flagged"], got["rate"], got["interval_95"]), (0, 0, None, None))


class NegativeControl(unittest.TestCase):
    def test_the_shift_removes_the_co_timing_the_real_test_found(self):
        rows = co_timed()
        before = compare.compare_traders(calibration._Archive(rows), [A, B])
        self.assertEqual(before["pairs"][0]["bought_within_60s"], 4)
        statistic, p = calibration.compare_test({"a": A, "b": B, "rows": rows})
        self.assertEqual(statistic, 4)
        self.assertLessEqual(p, 0.05)
        controls = calibration.negative_controls(rows, [(A, B)] * 30, seed=3, low=601, high=3600)
        for control in controls:
            # gaps of 5 to 20 s moved by 601 s or more are at least 581 s: no buy pair within 60 s is left
            after = compare.compare_traders(calibration._Archive(control["rows"]), [A, B])
            self.assertEqual(after["pairs"][0]["bought_within_60s"], 0)
            self.assertEqual(calibration.compare_test(control), (0, 1.0))

    def test_each_wallet_keeps_its_own_rows_and_gaps(self):
        rows = co_timed()
        for control in calibration.negative_controls(rows, [(A, B)] * 50, seed=11, low=601, high=3600):
            offset, shifted = control["offset_s"], control["rows"][B]
            self.assertTrue(601 <= abs(offset) <= 3600)
            self.assertEqual(control["rows"][A], rows[A])
            self.assertEqual([r["timestamp"] - offset for r in shifted], [r["timestamp"] for r in rows[B]])
            self.assertEqual([{**r, "timestamp": 0} for r in shifted], [{**r, "timestamp": 0} for r in rows[B]])
            times = [r["timestamp"] for r in shifted]
            self.assertEqual([y - x for x, y in zip(times, times[1:])], [200_005, 200_005, 200_005])
        self.assertEqual(rows[B][0]["timestamp"], 1_000_005)   # the input is not modified
        signs = {c["offset_s"] > 0 for c in calibration.negative_controls(rows, [(A, B)] * 50, seed=11, low=601, high=3600)}
        self.assertEqual(signs, {True, False})

    def test_a_shift_within_twice_the_window_is_refused(self):
        for low, high in ((120, 3600), (5, 10), (3600, 601)):
            with self.assertRaises(ValueError):
                calibration.negative_controls(co_timed(), [(A, B)], seed=1, low=low, high=high)

    def test_the_shortest_shift_allowed_still_separates_a_pair_60_seconds_apart(self):
        rows = {A: [buy(MARKETS[0], 1000, 1)], B: [buy(MARKETS[0], 1060, 2)]}   # the widest gap the null test counts
        self.assertEqual(calibration.compare_test({"a": A, "b": B, "rows": rows})[0], 1)
        for control in calibration.negative_controls(rows, [(A, B)] * 20, seed=8, low=121, high=121):
            self.assertEqual(abs(control["offset_s"]), 121)
            self.assertEqual(calibration.compare_test(control), (0, 1.0))   # 61 s or 181 s apart

    def test_same_seed_same_answer(self):
        rows = co_timed()
        one = [c["offset_s"] for c in calibration.negative_controls(rows, [(A, B)] * 20, seed=5, low=601, high=86400)]
        two = [c["offset_s"] for c in calibration.negative_controls(rows, [(A, B)] * 20, seed=5, low=601, high=86400)]
        other = [c["offset_s"] for c in calibration.negative_controls(rows, [(A, B)] * 20, seed=6, low=601, high=86400)]
        self.assertEqual(one, two)
        self.assertNotEqual(one, other)


class SharedBurst(unittest.TestCase):
    def test_independent_wallets_buying_the_same_opening_minutes_are_flagged_above_the_nominal_level(self):
        # Negative control built by hand: in each of five markets two wallets buy three times at independent random seconds
        # of the same five opening minutes, and once more three hours later. Nothing links them. The null spreads each
        # wallet's buys uniformly over the three hours, so meetings inside the shared opening look rarer than they are.
        rng, pairs = random.Random(1), []
        for n in range(20):
            rows = {A: [], B: []}
            for m, market in enumerate(MARKETS):
                start = 1_000_000 + 100_000 * m
                for w, wallet in enumerate((A, B)):
                    times = [start + rng.randint(0, 300) for _ in range(3)] + [start + 10_800 + rng.randint(0, 300)]
                    rows[wallet] += [buy(market, t, 1000 * n + 100 * m + 10 * w + i) for i, t in enumerate(times)]
            pairs.append({"a": A, "b": B, "rows": rows})
        got = calibration.measure(calibration.compare_test, pairs, 0.05)
        self.assertGreater(got["interval_95"][0], 0.05)


class PositiveControl(unittest.TestCase):
    def base(self):
        return calibration.negative_controls(apart(), [(A, B)], seed=2, low=601, high=3600)[0]

    def test_an_injected_synchronisation_is_found_by_the_real_test(self):
        base = self.base()
        self.assertEqual(calibration.compare_test(base), (0, 1.0))
        injected = calibration.inject(base, 5, 10, seed=4)
        # one copy of A's buy per outcome, 0 to 10 s later: each of the five outcomes holds one co-timed pair of A and B
        statistic, p = calibration.compare_test(injected)
        self.assertEqual(statistic, 5)
        self.assertLessEqual(p, 0.05)
        self.assertEqual(calibration.compare_test(calibration.inject(base, 1, 10, seed=4))[0], 1)

    def test_an_injection_of_zero_buys_is_not_found(self):
        base = self.base()
        empty = calibration.inject(base, 0, 10, seed=4)
        self.assertEqual(empty["rows"], base["rows"])
        self.assertEqual(calibration.compare_test(empty), (0, 1.0))

    def test_the_injected_rows(self):
        base = self.base()
        injected = calibration.inject(base, 3, 30, seed=9)
        added = injected["rows"][B][len(base["rows"][B]):]
        old = {r["transaction_hash"] for rows in base["rows"].values() for r in rows}
        own = {(r["condition_id"], r["timestamp"]) for r in base["rows"][A]}
        self.assertEqual(len(added), 3)
        self.assertEqual(len({r["condition_id"] for r in added}), 3)
        for r in added:
            self.assertNotIn(r["transaction_hash"], old)
            self.assertEqual(r["proxy_wallet"], B)
            self.assertTrue(any(m == r["condition_id"] and 0 <= r["timestamp"] - t <= 30 for m, t in own))
        self.assertEqual((injected["injected"], injected["spread_s"], injected["injection_seed"]), (3, 30, 9))
        self.assertEqual(injected["rows"][A], base["rows"][A])
        self.assertEqual(calibration.inject(base, 3, 30, seed=9), injected)
        with self.assertRaises(ValueError):
            calibration.inject(base, 6, 30, seed=9)

    def test_anchors_are_buys_the_null_test_can_use(self):
        m1, m2, m3, m4, m5 = MARKETS
        rows = {A: [buy(m1, 100, 1), buy(m1, 200, 2),                   # second buy of the same outcome: not another anchor
                    buy(m2, 100, 3, size=1, cash=2),                    # costs more than its size: no price in (0, 1]
                    buy(m3, 100, 4), buy(m4, 100, 5, side="SELL"), buy(m5, 100, 6, kind="REDEEM"),
                    buy(m5, 300, 7, index=1)],
                B: [buy(m3, 100, 4)]}                                  # m3 was bought in a transaction of B
        got = calibration.anchors({"a": A, "b": B, "rows": rows})
        self.assertEqual([(r["condition_id"], r["outcome_index"], r["timestamp"]) for r in got], [(m1, 0, 100), (m5, 1, 300)])

    def test_without_the_null_model_the_test_refuses(self):
        with mock.patch.object(_legacy, "repository_root", lambda: None):
            with self.assertRaises(RuntimeError):
                calibration.compare_test(self.base())


if __name__ == "__main__":
    unittest.main()
