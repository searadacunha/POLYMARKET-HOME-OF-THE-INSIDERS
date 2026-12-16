"""Overlap of trading wallets on small hand-built activity, the co-timing null, and the loader of the legacy null model."""
import sys
import unittest
from unittest import mock

from phi_forensics import _legacy, compare

A, B, C = ("0x" + c * 40 for c in "abc")
M1, M2, M3 = ("0x" + c * 64 for c in "123")


def row(kind, side, market, index, size, cash, ts, tx):
    return {"type": kind, "side": side, "condition_id": market, "token_id": f"{index}{market[-4:]}", "outcome": ("Yes", "No")[index],
            "outcome_index": index, "size": size, "usdc_size": cash, "timestamp": ts, "transaction_hash": "0x" + f"{tx:064x}", "title": "t"}


ACTIVITY = {
    A: [row("TRADE", "BUY", M1, 0, 100, 40, 1000, 1), row("TRADE", "BUY", M1, 0, 1, 1.01, 2000, 4), row("TRADE", "BUY", M2, 1, 10, 5, 5000, 2),
        row("REDEEM", "", M1, 0, 101, 101, 9000, 9)],
    B: [row("TRADE", "BUY", M1, 0, 50, 20, 1030, 3), row("TRADE", "BUY", M2, 1, 20, 8, 5500, 2), row("TRADE", "SELL", M2, 1, 20, 9, 6000, 5),
        row("TRADE", "BUY", M3, 0, 5, 2, 7000, 6)],
    C: [row("TRADE", "BUY", M3, 1, 5, 2, 7010, 7)],
}


class Fake:
    def __init__(self, activity=ACTIVITY, incomplete=()):
        self.activity_rows, self.incomplete, self.asked = activity, incomplete, []

    def activity(self, wallet, start=None, end=None, kind=None, max_rows=200_000):
        self.asked.append((wallet, max_rows))
        return {"rows": self.activity_rows[wallet], "complete": wallet not in self.incomplete, "pages": 1}


def counts(pair):
    return (pair["a"], pair["b"], pair["markets_both_count"], pair["jaccard"], len(pair["same_side_net_buys"]), pair["bought_within_60s"],
            pair["bought_within_600s"], pair["shared_transactions"]["count"])


class Compare(unittest.TestCase):
    def test_unknown_sides_cannot_create_a_synchronised_pair(self):
        # Opposite outcomes in each of three markets. Missing indices used to produce 3 hits, p = 0.005.
        activity = {w: [row("TRADE", "BUY", m, j, 10, 5, 1000 + i * 200 + j, i * 2 + j)
                        for i, m in enumerate((M1, M2, M3))] for j, w in enumerate((A, B))}
        got = compare.compare_traders(Fake(activity), [A, B])
        self.assertEqual(got["pairs"][0]["bought_within_60s"], 0)
        for bad in (None, -1, True, "0"):
            invalid = {w: [dict(r, outcome_index=bad) for r in rows] for w, rows in activity.items()}
            with self.subTest(bad=bad), self.assertRaisesRegex(compare.SourceError, "outcome index"):
                compare.compare_traders(Fake(invalid), [A, B])
        activity[A][0].pop("transaction_hash")
        with self.assertRaisesRegex(compare.SourceError, "without a hash"):
            compare.compare_traders(Fake(activity), [A, B])

    def test_pair_overlap_counts(self):
        fake = Fake()
        got = compare.compare_traders(fake, [A.upper().replace("0X", "0x"), B, C], max_rows=700)
        self.assertEqual(fake.asked, [(A, 700), (B, 700), (C, 700)])
        # A and B bought M2's No in the same transaction 2: that is one batch or match, so only their M1 buys 30 s apart
        # (transactions 1 and 3) are co-timed. Before same-transaction buys were set aside, M2 counted within 600 s too.
        self.assertEqual([counts(p) for p in got["pairs"]],
                         [(A, B, 2, 0.666667, 1, 1, 1, 1), (A, C, 0, 0.0, 0, 0, 0, 0), (B, C, 1, 0.333333, 0, 0, 0, 0)])
        ab = got["pairs"][0]
        self.assertEqual(ab["co_timing_set_aside"]["same_transaction_buy_pairs"], 1)
        self.assertEqual(ab["markets_both"], [M1, M2])
        self.assertEqual(ab["same_side_net_buys"], [{"condition_id": M1, "outcome_index": 0}])  # B sold its M2 shares back
        self.assertEqual(ab["shared_transactions"]["transactions"], ["0x" + f"{2:064x}"])
        self.assertEqual(ab["shared_transactions"]["grade"], "NOT_A_LINK")
        self.assertEqual([(s["wallet"], s["rows"], s["trade_rows"], s["markets"]) for s in got["wallets"]],
                         [(A, 4, 3, 2), (B, 4, 4, 3), (C, 1, 1, 1)])

    def test_co_timing_null(self):
        null = compare.compare_traders(Fake(), [A, B, C])["co_timing_null"]
        # Only A and B bought one outcome within 60 seconds; A's buy that cost more than its size has no price in (0, 1];
        # the two buys of transaction 2 (A and B on M2) are set aside, so 4 of the 7 buys reach the null.
        self.assertEqual((null["available"], null["window_s"], null["buys_used"], null["buys_excluded_cash_not_in_0_to_size"]), (True, 60, 4, 1))
        self.assertEqual((null["buys_set_aside_same_transaction"], null["transactions_set_aside"]), (2, 1))
        self.assertEqual((null["observed_pairs"], null["simulations"], null["status"]), (1, 199, "EXPLORATORY_NOT_VALIDATED"))
        # Regression value of the seeded simulation, not derived by hand (it was 40 of 199 while the M2 pair of transaction 2
        # was still in the null input).
        self.assertEqual((null["null_ge_observed"], null["p_value"], null["seed"]), (15, 0.08, 20261102))

    def test_statement_and_limits(self):
        got = compare.compare_traders(Fake(incomplete=(B,)), [A, B], max_rows=4)
        self.assertIn("at most PROBABLE_COORDINATION", got["statement"])
        self.assertIn("everybody rushes into after public news proves nothing", got["statement"])
        self.assertEqual(got["limits"][0], f"activity capped at max_rows=4 and NOT complete for {B}: counts are of the rows read only")

    def test_without_the_checkout_the_overlap_stays_and_the_null_is_unavailable(self):
        with mock.patch.object(_legacy, "repository_root", lambda: None):
            got = compare.compare_traders(Fake(), [A, B])
        self.assertEqual(counts(got["pairs"][0]), (A, B, 2, 0.666667, 1, 1, 1, 1))
        self.assertEqual(got["co_timing_null"]["available"], False)

    def test_refusals(self):
        fake = Fake()
        for wallets in ([A], [A] + ["0x" + f"{i:040x}" for i in range(10)], [A, A.upper().replace("0X", "0x")], [A, "0x123"], A + B):
            with self.assertRaises(ValueError):
                compare.compare_traders(fake, wallets)
        with self.assertRaises(ValueError):
            compare.compare_traders(fake, [A, B], max_rows=0)
        self.assertEqual(fake.asked, [])


def batch(wallets, market, index, ts, tx):
    """Buys of the same outcome by every wallet in one transaction, as one matched order or one relayer batch gives them."""
    return {w: row("TRADE", "BUY", market, index, 10, 4, ts, tx) for w in wallets}


class SameTransaction(unittest.TestCase):
    def test_closeness_only_through_shared_transactions_is_not_co_timing(self):
        # Five buys of two outcomes, each made by A and B in one shared transaction. The code before the change found both
        # outcomes co-timed within 60 s and a null p-value of 0.005 (199 draws); mechanically, there is nothing.
        activity = {A: [], B: []}
        for n in range(5):
            for w, r in batch((A, B), M1 if n % 2 else M2, n % 2, 10_000 * (n + 1), 100 + n).items():
                activity[w].append(r)
        got = compare.compare_traders(Fake(activity), [A, B])
        pair, null = got["pairs"][0], got["co_timing_null"]
        self.assertEqual((pair["bought_within_60s"], pair["bought_within_600s"]), (0, 0))
        self.assertEqual((pair["co_timing_set_aside"]["same_transaction_buy_pairs"], pair["shared_transactions"]["count"]), (5, 5))
        self.assertEqual((null["buys_used"], null["buys_set_aside_same_transaction"], null["transactions_set_aside"]), (0, 10, 5))
        self.assertEqual((null["observed_pairs"], null["null_ge_observed"], null["p_value"]), (0, 199, 1.0))

    def test_buys_seconds_apart_in_different_transactions_are_still_found(self):
        # A and B buy M1 Yes 4 s apart and M2 No 300 s apart, each in its own transaction; A also shares one transaction with B
        # on M3, 2 s before B's other M3 buy: the M3 pair is co-timed through the different transaction only.
        activity = {A: [row("TRADE", "BUY", M1, 0, 10, 4, 1000, 1), row("TRADE", "BUY", M2, 1, 10, 4, 5000, 3),
                        row("TRADE", "BUY", M3, 0, 10, 4, 9000, 5)],
                    B: [row("TRADE", "BUY", M1, 0, 10, 4, 1004, 2), row("TRADE", "BUY", M2, 1, 10, 4, 5300, 4),
                        row("TRADE", "BUY", M3, 0, 10, 4, 9000, 5), row("TRADE", "BUY", M3, 0, 10, 4, 9002, 6)]}
        got = compare.compare_traders(Fake(activity), [A, B])
        pair, null = got["pairs"][0], got["co_timing_null"]
        self.assertEqual((pair["bought_within_60s"], pair["bought_within_600s"]), (2, 3))  # M1 (4 s), M3 (2 s); M2 (300 s)
        self.assertEqual(pair["co_timing_set_aside"]["same_transaction_buy_pairs"], 1)
        # The null keeps the M1 and M2 buys and B's buy of transaction 6; transaction 5 leaves it for both wallets.
        self.assertEqual((null["buys_used"], null["buys_set_aside_same_transaction"], null["observed_pairs"]), (5, 2, 1))

    def test_three_wallets_in_one_transaction(self):
        activity = batch((A, B, C), M1, 0, 1000, 7)
        got = compare.compare_traders(Fake({w: [r] for w, r in activity.items()}), [A, B, C])
        self.assertEqual([(p["bought_within_60s"], p["co_timing_set_aside"]["same_transaction_buy_pairs"]) for p in got["pairs"]],
                         [(0, 1)] * 3)
        null = got["co_timing_null"]
        self.assertEqual((null["buys_used"], null["buys_set_aside_same_transaction"], null["transactions_set_aside"]), (0, 3, 1))

    def test_unrelated_wallets_with_batched_redemptions_are_not_flagged(self):
        # Negative control: buys hours apart, then non-trade rows of both wallets at the same second, some in one batch
        # transaction. Rows that are not trades carry a BUY side here on purpose: their type alone must keep them out.
        activity = {A: [row("TRADE", "BUY", M1, 0, 10, 4, 1000, 1)], B: [row("TRADE", "BUY", M1, 0, 10, 4, 1000 + 7200, 2)]}
        for n, kind in enumerate(("REDEEM", "SPLIT", "MERGE", "CONVERSION", "REWARD")):
            activity[A].append(row(kind, "BUY", M1, 0, 10, 10, 50_000 + n, 20 + n))
            activity[B].append(row(kind, "BUY", M1, 0, 10, 10, 50_000 + n, 20 + n if n % 2 else 40 + n))
        got = compare.compare_traders(Fake(activity), [A, B])
        pair, null = got["pairs"][0], got["co_timing_null"]
        self.assertEqual((pair["bought_within_60s"], pair["bought_within_600s"], pair["co_timing_set_aside"]["same_transaction_buy_pairs"]),
                         (0, 0, 0))
        self.assertEqual(pair["shared_transactions"]["count"], 2)  # the batched rows are listed, graded NOT_A_LINK
        self.assertEqual((null["buys_used"], null["buys_set_aside_same_transaction"], null["observed_pairs"], null["p_value"]), (2, 0, 0, 1.0))


class Loader(unittest.TestCase):
    def test_the_loader_leaves_sys_path_and_sys_modules_as_it_found_them(self):
        path, sentinel = list(sys.path), object()
        sys.modules["ledger"] = sentinel
        try:
            temporal = _legacy.temporal()
            self.assertIs(sys.modules["ledger"], sentinel)
        finally:
            del sys.modules["ledger"]
        self.assertEqual(temporal.WINDOWS, (5, 30, 60, 300, 900, 3600))
        self.assertTrue(callable(temporal.circular_shift_null))
        _legacy.temporal()
        self.assertEqual(sys.path, path)
        self.assertNotIn("ledger", sys.modules)
        self.assertNotIn("temporal", sys.modules)

    def test_no_checkout_gives_none(self):
        with mock.patch.object(_legacy, "repository_root", lambda: None):
            self.assertIsNone(_legacy.temporal())


if __name__ == "__main__":
    unittest.main()
