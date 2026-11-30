"""Crossed books, gaps between prints and a clean book in microstructure.score_events, with hand-computed answers.

    cd integrations/quantitative_engine && python3 -B -m unittest tests.test_book_integrity -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from microstructure import book_integrity, score_events  # noqa: E402


def book(ts, ordinal, bid, ask, size=100):
    return {"kind": "BOOK", "asset": "A", "market": "M", "ts": ts, "ordinal": ordinal, "bids": [(bid, size)], "asks": [(ask, size)]}


def trade(ts, ordinal, tx, side="BUY", price=4100, size=10):
    return {"kind": "PRINT", "asset": "A", "market": "M", "ts": ts, "ordinal": ordinal, "side": side, "price": price, "size": size, "tx": tx}


def seen(scored):
    return [(s["tx"], s["spread_1e4"], s["mid_1e4"], s["depth_1e6"], s["burst_gap_ms"]) for s in scored]


class BookIntegrity(unittest.TestCase):
    def test_a_clean_book_gives_its_spread_mid_and_depth(self):
        got = score_events([book(0, 1, 4000, 4100, size=70), trade(1_000, 2, "T1"), trade(4_000, 3, "T2", side="SELL")])
        self.assertEqual(seen(got), [("T1", 100, 4050, 70, None), ("T2", 100, 4050, 70, 3_000)])

    def test_a_crossed_book_is_never_read_as_the_book(self):
        got = score_events([book(0, 1, 4200, 4100), trade(1_000, 2, "T1")])   # bid above ask
        self.assertEqual(seen(got), [("T1", None, None, None, None)])
        locked = score_events([book(0, 1, 4100, 4100), trade(1_000, 2, "T1")])  # bid equal to ask
        self.assertEqual(seen(locked), [("T1", None, None, None, None)])

    def test_a_refused_book_is_counted_and_the_age_of_the_book_used_is_stated(self):
        # the crossed book at 2 s is skipped and the print at 3 s is scored on the book of 0 s. score_events keeps its
        # archived output; book_integrity says what it left out: one refused book after the book used, which is 3 s old
        events = [book(0, 1, 4000, 4100), book(2_000, 2, 4300, 4200), trade(3_000, 3, "T1")]
        self.assertEqual(seen(score_events(events)), [("T1", 100, 4050, 100, None)])
        self.assertEqual(book_integrity(events), {
            "assets": {"A": {"books_kept": 1, "books_crossed_or_locked": 1, "books_one_sided": 0, "quotes_refused": 0}},
            "prints": [{"tx": "T1", "asset": "A", "ts": 3_000, "book_ts": 0, "book_age_ms": 3_000, "refused_books_since_that_book": 1}]})

    def test_integrity_counts_a_locked_book_a_one_sided_book_and_a_refused_quote_apart(self):
        one_sided = {"kind": "BOOK", "asset": "A", "market": "M", "ts": 500, "ordinal": 2, "bids": [(4000, 10)], "asks": [(4100, 0)]}   # ask size 0
        crossed_quote = {"kind": "QUOTE", "asset": "A", "market": "M", "ts": 600, "ordinal": 3, "best_bid": 5000, "best_ask": 4900}
        events = [book(0, 1, 4100, 4100), one_sided, crossed_quote, trade(1_000, 4, "T1"), book(2_000, 5, 4000, 4100), trade(2_500, 6, "T2")]
        got = book_integrity(events)
        self.assertEqual(got["assets"]["A"], {"books_kept": 1, "books_crossed_or_locked": 1, "books_one_sided": 1, "quotes_refused": 1})
        # T1 has no usable book before it, so the count is every book refused before the print (the locked one); T2 uses the book of 2 s
        self.assertEqual([(p["tx"], p["book_ts"], p["book_age_ms"], p["refused_books_since_that_book"]) for p in got["prints"]],
                         [("T1", None, None, 1), ("T2", 2_000, 500, 0)])

    def test_a_crossed_quote_is_not_an_outcome(self):
        quote = {"kind": "QUOTE", "asset": "A", "market": "M", "ts": 70_000, "ordinal": 3, "best_bid": 5000, "best_ask": 4900}
        valid = dict(quote, ts=90_000, ordinal=4, best_bid=4300, best_ask=4500)
        got = score_events([book(0, 1, 4000, 4100), trade(1_000, 2, "T1"), quote, valid])
        self.assertEqual((got[0]["outcome_mid_1e4"], got[0]["moved"]), (4400, True))   # (4300+4500)//2 - 4050 = 350 >= 200


if __name__ == "__main__":
    unittest.main()
