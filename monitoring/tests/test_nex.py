import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from monitoring.livecollect.nex import Books


def snapshot(asset="yes", **kw):
    return {"event_type": "book", "asset_id": asset, "bids": [{"price": ".4", "size": "10"}],
            "asks": [{"price": ".6", "size": "10"}], **kw}


def delta(asset="yes", **kw):
    return {"event_type": "price_change", "asset_id": asset, "side": "BUY", "price": ".4", "size": "5",
            "epoch": "e1", "seq": 42, **kw}


class Nex(unittest.TestCase):
    def test_cached_baseline_mirrors_duplicates_and_removal(self):
        b = Books(["yes", "no"], 0)
        self.assertEqual(b.consume(delta(), 1)["action"], "drop_until_snapshot")
        for asset in ("yes", "no"):
            b.consume(snapshot(asset), 2)
            self.assertEqual(b.consume(delta(asset), 3)["action"], "apply")
            self.assertEqual(b.consume(delta(asset), 4)["action"], "duplicate_or_old")
            self.assertEqual(b.slots[asset]["seq"], 42)
        b.consume(delta(seq=43, size="0"), 5)
        self.assertEqual(b.slots["yes"]["levels"]["bids"], {})

    def test_gap_quarantine_until_snapshot_and_reconnect_clears_all(self):
        b = Books(["yes"], 0)
        b.consume(snapshot(epoch="e1", seq=2), 1)
        self.assertTrue(b.consume(delta(seq=4), 2)["resync"])
        self.assertEqual(b.consume(delta(seq=3), 3)["action"], "drop_until_snapshot")
        self.assertEqual(b.consume(snapshot(), 4)["closed_quarantine"], {"start": 1, "end": 4})
        self.assertFalse(b.consume(delta(seq=99), 5)["resync"])
        b.reset(6)
        self.assertNotIn("levels", b.slots["yes"])

    def test_epoch_and_unsequenced_delta_require_resync(self):
        for row in (delta(epoch="e2"), {k:v for k,v in delta().items() if k not in {"epoch", "seq"}}):
            b = Books(["yes"], 0)
            b.consume(snapshot(epoch="e1", seq=41), 1)
            self.assertTrue(b.consume(row, 2)["resync"])

    def test_full_book_replaces_unless_lower_same_epoch(self):
        b = Books(["yes"], 0)
        b.consume(snapshot(epoch="e1", seq=42), 1)
        self.assertEqual(b.consume(snapshot(epoch="e1", seq=41), 2)["action"], "stale_book")
        self.assertEqual(b.consume(snapshot(epoch="e2", seq=1), 3)["action"], "snapshot")
        self.assertEqual(b.slots["yes"]["seq"], 1)

    def test_malformed_cursor_and_depth_quarantine(self):
        for row in (delta(seq=True), delta(size="NaN"), delta(side="other"), snapshot(bids=[{"price":".4", "size":"-1"}])):
            b = Books(["yes"], 0)
            b.consume(snapshot(), 1)
            self.assertTrue(b.consume(row, 2)["resync"])

    def test_numeric_price_equivalence_removes_the_original_level(self):
        b = Books(["yes"], 0)
        b.consume(snapshot(bids=[{"price": "0.40", "size": "10"}]), 1)
        b.consume(delta(price="0.4", size="0"), 2)
        self.assertEqual(b.slots["yes"]["levels"]["bids"], {})
