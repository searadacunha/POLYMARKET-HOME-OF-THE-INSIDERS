"""Order-book feed failures as livecollect sees them: a missed delta (gap), a delta newer than the snapshot it is
compared with (sequence break), a crossed book, and a clean feed that must raise nothing.

The local book is built with the collector's own functions (book_from_row, apply_levels, book_summary, concordance,
level_diffs) and the divergence record has the fields livecollect/__main__.py writes to book_status.jsonl; that record
is then labelled by classify_divergence. The comparison step itself lives in a closure of __main__ (_sync_books) and is
not callable on its own: the few lines that join the pieces are repeated in `compare` below.
    cd monitoring && python3 -B -m unittest tests.test_feed_integrity -v"""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from livecollect.decode import apply_levels, book_from_row, book_summary, classify_divergence, concordance, in_sync, level_diffs   # noqa: E402
from livecollect.trades import gap_row                                                                                    # noqa: E402

ASSET = "123"
SNAPSHOT = {"asset_id": ASSET, "timestamp": "1000", "hash": "h0",
            "bids": [{"price": "0.40", "size": "100"}, {"price": "0.39", "size": "50"}],
            "asks": [{"price": "0.45", "size": "80"}, {"price": "0.46", "size": "20"}]}
DELTAS = [{"timestamp": "1500", "side": "BUY", "price": "0.41", "size": "30"},     # a new best bid
          {"timestamp": "2000", "side": "SELL", "price": "0.45", "size": "0"},     # the best ask is taken
          {"timestamp": "2500", "side": "BUY", "price": "0.41", "size": "60"}]     # more size at the best bid
# The book after the three deltas, as the venue would serve it: bids 0.41x60, 0.40x100, 0.39x50; asks 0.46x20.
AFTER = {"asset_id": ASSET, "hash": "h3", "bids": [{"price": "0.41", "size": "60"}, {"price": "0.40", "size": "100"}, {"price": "0.39", "size": "50"}],
         "asks": [{"price": "0.46", "size": "20"}]}


def levels_of(book):
    return {"asset_id": ASSET, "bids": [{"price": p, "size": s} for p, s in book["bids"].items()],
            "asks": [{"price": p, "size": s} for p, s in book["asks"].items()]}


def compare(deltas, official):
    """(concordance, divergence record) of the local book after `deltas` against an official snapshot."""
    local = book_from_row(SNAPSHOT)
    for delta in deltas:
        local = apply_levels(local, delta)
    result = concordance({**book_summary(levels_of(local)), "hash": SNAPSHOT["hash"]}, book_summary(official), compare_hash=not deltas)
    last = deltas[-1] if deltas else {}
    return result, {"last_delta_ts": last.get("timestamp"), "snapshot_ts": official.get("timestamp"),
                    "diffs": level_diffs(local, book_from_row(official)), **result}


class FeedIntegrity(unittest.TestCase):
    def test_a_clean_feed_raises_nothing(self):
        result, record = compare(DELTAS, {**AFTER, "timestamp": "2600"})
        self.assertEqual(result, {"synchronized": True, "best_bid": True, "best_ask": True, "depth": True, "hash_match": None,
                                  "crossed_local": False, "crossed_official": False})
        self.assertEqual((record["diffs"], in_sync(record["diffs"])), ([], True))
        same, _ = compare([], {**SNAPSHOT})                     # no delta since the snapshot: the hashes are compared, and agree
        self.assertEqual((same["synchronized"], same["hash_match"]), (True, True))
        self.assertIsNone(gap_row("0xc", {"complete": True, "mark": {"t": 900}, "pages": 3}, now=1000.0, floor=None))

    def test_a_missed_delta_is_a_gap(self):
        # the second delta never arrived; the venue's snapshot five seconds after the last delta received still has it
        result, record = compare([DELTAS[0], DELTAS[2]], {**AFTER, "timestamp": "7500"})
        self.assertEqual((result["synchronized"], result["best_bid"], result["best_ask"], result["depth"]), (False, True, False, False))
        self.assertEqual([(d["side"], d["price"], d["local_size"], d["official_size"]) for d in record["diffs"]], [("asks", "0.45", "80", None)])
        self.assertEqual(classify_divergence(record), "b_missing")
        # the same hole seen within two seconds of the last delta cannot be told from a race with the snapshot
        self.assertEqual(classify_divergence(compare([DELTAS[0], DELTAS[2]], {**AFTER, "timestamp": "4000"})[1]), "c_race")

    def test_a_page_cap_on_the_trade_feed_is_a_gap_from_the_high_water_mark(self):
        self.assertEqual(gap_row("0xc", {"complete": False, "mark": {"t": 1000}, "pages": 5}, now=1600.0, floor=None),
                         {"t": 1600.0, "gap_s": 600, "mark_ahead_of_clock_s": None, "kind": "trade_page_cap", "condition": "0xc", "pages": 5})
        self.assertEqual(gap_row("0xc", {"complete": False, "mark": {}, "pages": 5}, now=1600.0, floor=1200.0)["gap_s"], 400)
        # a high-water mark 100 s ahead of the local clock is a clock error: the gap stays 0 and the error is written next to it
        ahead = gap_row("0xc", {"complete": False, "mark": {"t": 1700}, "pages": 5}, now=1600.0, floor=None)
        self.assertEqual((ahead["gap_s"], ahead["mark_ahead_of_clock_s"]), (0, 100.0))

    def test_a_snapshot_older_than_the_last_delta_is_a_sequence_break(self):
        # all three deltas applied, but the snapshot compared with them predates the last one (ts 2200 < 2500)
        before_last = {**AFTER, "timestamp": "2200", "bids": [{"price": "0.41", "size": "30"}, {"price": "0.40", "size": "100"}, {"price": "0.39", "size": "50"}]}
        result, record = compare(DELTAS, before_last)
        self.assertEqual((result["synchronized"], result["best_bid"]), (False, True))   # same best price, other size
        self.assertEqual([(d["price"], d["local_size"], d["official_size"]) for d in record["diffs"]], [("0.41", "60", "30")])
        self.assertEqual(classify_divergence(record), "a_sequencing")

    def test_a_difference_below_the_best_prices_is_a_divergence(self):
        # concordance compares the best levels and the level counts only, so it still says "synchronized" for 0.39 x 50
        # against 0.39 x 70; the collector decides with in_sync on the level differences, and that one is a divergence
        deeper = {**AFTER, "timestamp": "2600", "bids": AFTER["bids"][:2] + [{"price": "0.39", "size": "70"}]}
        result, record = compare(DELTAS, deeper)
        self.assertEqual((result["synchronized"], [(d["price"], d["local_size"], d["official_size"]) for d in record["diffs"]]),
                         (True, [("0.39", "50", "70")]))
        self.assertFalse(in_sync(record["diffs"]))

    def test_a_crossed_or_locked_book_is_flagged(self):
        # best bid 0.47 above best ask 0.45: the two books are equal, so they concord, and both are reported as crossed
        crossed = {**SNAPSHOT, "bids": [{"price": "0.47", "size": "10"}] + SNAPSHOT["bids"]}
        summary = book_summary(crossed)
        self.assertEqual((summary["best_bid"], summary["best_ask"], summary["crossed"]), ("0.47", "0.45", True))
        result = concordance(summary, book_summary(crossed), compare_hash=True)
        self.assertEqual((result["synchronized"], result["crossed_local"], result["crossed_official"]), (True, True, True))
        local = apply_levels(book_from_row(SNAPSHOT), {"side": "BUY", "price": "0.50", "size": "5"})   # a delta that crosses the local book only
        against = concordance(book_summary(levels_of(local)), book_summary(SNAPSHOT), compare_hash=False)
        self.assertEqual((against["synchronized"], against["crossed_local"], against["crossed_official"]), (False, True, False))
        locked = {**SNAPSHOT, "bids": [{"price": "0.45", "size": "10"}] + SNAPSHOT["bids"]}            # best bid equal to best ask
        self.assertEqual((book_summary(locked)["crossed"], book_summary(SNAPSHOT)["crossed"]), (True, False))
        one_sided = {**SNAPSHOT, "asks": []}                                                           # no ask at all is not a cross
        self.assertEqual((book_summary(one_sided)["best_ask"], book_summary(one_sided)["crossed"]), (None, False))


if __name__ == "__main__":
    unittest.main()
