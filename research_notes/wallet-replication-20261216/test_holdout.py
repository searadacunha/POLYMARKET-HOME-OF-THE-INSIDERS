"""Inclusion rules for a wallet-disjoint comparison."""
import unittest

from holdout import select


def trade(side="BUY", outcome=0):
    return {"type": "TRADE", "side": side, "condition_id": "C", "outcome_index": outcome}


class Replication(unittest.TestCase):
    def test_both_wallets_must_be_disjoint(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            select({"a": [trade()], "b": [trade()]}, {"b": []})

    def test_order_is_stable_and_trades_must_match_side_and_outcome(self):
        rows = {"d": [trade()], "a": [trade()], "c": [trade(outcome=1)], "b": [trade("SELL")], "e": [trade()]}
        self.assertEqual(select(rows, {"z": []}), [("a", "d"), ("a", "e"), ("d", "e")])

    def test_preserve_raw_selection_before_duplicate_exclusions(self):
        row = dict(trade(), transaction_hash="shared", usdc_size=0)
        self.assertEqual(select({"a": [row, row], "b": [row]}, {}), [("a", "b")])


if __name__ == "__main__":
    unittest.main()
