"""Regression controls for execution multiplicity and API-stream coverage."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from monitoring.livecollect.trades import trade_key, walk_trades, SourceError
from monitoring.livecollect.trades import load_receipt, Pace


def trade(t=10, **kw):
    return {"transaction_hash": "tx", "proxy_wallet": "w", "side": "BUY", "token_id": "1",
            "timestamp": t, "price": .5, "size": 5, **kw}


def page(rows, cursor=None):
    return {"data": rows, "has_more": cursor is not None, "next_cursor": cursor}


class TradeContinuity(unittest.TestCase):
    def test_missing_rpc_receipt_is_not_an_empty_success(self):
        for payload in ({"result": None}, {"error": {"code": -1}}, {"result": {}}):
            with patch("monitoring.livecollect.trades.fetch_json", return_value=payload):
                with self.assertRaises(SourceError):
                    load_receipt("tx", Pace(0))
    def test_asset_price_size_and_exact_duplicates_survive(self):
        rows = [trade(), trade(token_id="2"), trade(price=.51), trade(size=6), trade()]
        self.assertEqual(len({trade_key(r) for r in rows}), 4)
        result = walk_trades(lambda _: page(rows), {}, lambda _: True, 10)
        self.assertEqual(len(result["rows"]), 5)
        self.assertEqual([r["_observation"]["row_ordinal"] for r in result["rows"]], list(range(5)))

    def test_known_a_then_new_b_at_t_and_later_arrival_below_mark(self):
        rows = [trade(transaction_hash="A"), trade(transaction_hash="B"), trade(9, transaction_hash="late")]
        result = walk_trades(lambda _: page(rows), {"t": 10, "tx": "A"}, lambda _: True, 9)
        self.assertEqual([r["transaction_hash"] for r in result["rows"]], ["A", "B", "late"])
        self.assertTrue(result["complete"])

    def test_same_second_on_two_pages_empty_middle_cap_and_resume(self):
        pages = {None: page([trade()], "a"), "a": page([], "b"), "b": page([trade(), trade(9)])}
        one = walk_trades(pages.__getitem__, {}, lambda _: False, 10, 1, ceiling=10)
        self.assertFalse(one["complete"])
        two = walk_trades(pages.__getitem__, one["mark"], lambda _: True, 10, 2, ceiling=10)
        self.assertTrue(two["complete"])
        self.assertEqual(len(two["rows"]), 1)
        self.assertEqual(two["rows"][0]["_observation"]["cursor"], "b")

    def test_lower_timestamp_does_not_prove_coverage_without_order(self):
        pages = {None: page([trade(1)], "a"), "a": page([trade(10)])}
        one = walk_trades(pages.__getitem__, {}, lambda _: False, 10, 1)
        self.assertFalse(one["complete"])
        self.assertIn("order_not_guaranteed", one["reason"])
        two = walk_trades(pages.__getitem__, one["mark"], lambda _: False, 10)
        self.assertEqual(len(two["rows"]), 1)

    def test_interruption_and_invalid_cursor_do_not_mutate_mark(self):
        one = walk_trades(lambda _: page([trade()], "a"), {}, lambda _: False, 10, 1)
        before = repr(one["mark"])
        def interrupted(_):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            walk_trades(interrupted, one["mark"], lambda _: False, 10)
        failed = walk_trades(lambda _: page([], "a"), one["mark"], lambda _: False, 10)
        self.assertFalse(failed["complete"])
        self.assertIn("repeated", failed["error"])
        self.assertEqual(repr(one["mark"]), before)

    def test_error_after_accepted_page_keeps_rows_and_decoded_page_archive(self):
        saved = []
        def fetch(cursor):
            if cursor is None:
                return page([trade()], "a")
            raise SourceError("invalid cursor")
        result = walk_trades(fetch, {}, lambda _: False, 10, on_page=saved.append)
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["mark"]["cursor"], "a")
        self.assertFalse(result["complete"])
        self.assertEqual(saved[0]["payload"]["data"], [trade()])
