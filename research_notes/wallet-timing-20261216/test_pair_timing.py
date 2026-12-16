"""Small tests with independent enumeration. Run from this directory."""
import random
from pathlib import Path
import tempfile
import unittest

from sensitivity import aligned, bucket_arcs, checked, circular_bound, groups_for_pair, joint_tail, union, wrap


class SensitivityTests(unittest.TestCase):
    def test_digest_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "archive"
            path.write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "source digest mismatch"):
                checked(path, "0" * 64)

    def test_repeated_fills_and_shared_transactions(self):
        def row(tx, at, market="first", nominal=1):
            return dict(type="TRADE", side="BUY", transaction_hash=tx, condition_id=market,
                        outcome_index=1, usdc_size=nominal, size=100, timestamp=at, price=0.01,
                        event_slug=market)
        rows = {"a": [row("mix", 1), row("x", 5), row("x", 5), row("p", 8, "second")],
                "b": [row("MIX", 1), row("y", 65), row("q", 8, "second", nominal=0)]}
        bought = {w: {r["transaction_hash"].lower() for r in rs} for w, rs in rows.items()}
        groups, hits, _, keep, extra = groups_for_pair("a", "b", rows, bought, int)
        self.assertEqual(groups, [({5}, {65})])
        self.assertEqual(hits, [(60, 5, "first")])
        self.assertEqual(keep, [False])
        self.assertEqual(extra["shared_buy_transactions"], 1)
        self.assertEqual(extra["hits_touched_by_shared_buys"], 1)

    def test_intervals(self):
        self.assertEqual(wrap(-2, 1, 10), [(8, 10), (0, 1)])
        self.assertEqual(wrap(5, 15, 10), [(0, 10)])
        self.assertEqual(wrap(5, 3, 10), [])
        self.assertEqual(union([(3, 7), (1, 4), (7, 9), (0, 0), (12, 14)]), [(1, 9), (12, 14)])

    def test_circular_probability_against_every_half_second_phase(self):
        # Integer endpoints partition the continuous phase into cells of unit length.
        for x, y in (([0], [1]), ([1, 16], [1, 7, 12]), ([11, 100, 103], [90, 201])):
            period = max(40, max(x + y) - min(x + y) + 2)
            hits = 0
            for phase in range(period):
                gaps = [abs((a - b - phase - 0.5 + period / 2) % period - period / 2) for a in x for b in y]
                hits += min(gaps) <= 2
            self.assertEqual(circular_bound(x, y, window=2), hits / period)

    def test_circular_bound_covers_linear_proximity(self):
        # A continuous uniform phase for each singleton gives 2q-q^2 linear versus 2q circular.
        self.assertAlmostEqual(circular_bound([100], [101]), 0.1)
        self.assertGreaterEqual(circular_bound([100], [101]), 2 * 0.05 - 0.05**2)

    def test_clock_sweep_matches_exhaustive_enumeration(self):
        rng = random.Random(1412)
        for _ in range(50):
            groups = [([rng.randrange(36) for _ in range(3)], [rng.randrange(36) for _ in range(4)]) for _ in range(4)]
            counts = []
            for shift in range(12):
                def moved(y):
                    return (y // 12) * 12 + (y + shift + 0.5) % 12
                counts.append(sum(any(abs(a - moved(b)) <= 2 for a in x for b in y) for x, y in groups))
            for k in range(5):
                self.assertEqual(joint_tail(groups, k, 12, window=2), sum(c >= k for c in counts) / 12)

    def test_bucket_crossings_and_repeated_times(self):
        self.assertEqual(bucket_arcs([59], [60], 60, 2), [(0, 1)])
        self.assertEqual(bucket_arcs([59], [120], 60, 2), [])
        groups = [([50, 50], [50, 50])] * 3
        self.assertEqual(joint_tail(groups, 3, 300, 10), 20 / 300)
        self.assertEqual(joint_tail(groups, 4, 300, 10), 0)

    def test_permutation_locks_unmatched_and_singleton_strata(self):
        groups = [([10], [10]), ([100], [104]), ([300], [300]), ([312], [312])]
        labels = [("btc-updown-5m-1700000100", "0"), ("btc-updown-5m-1700000400", "1"),
                  ("btc-updown-5m-1700086500", "0"), ("other", "0")]
        out = aligned(groups, labels, seed=2, draws=199)
        self.assertEqual((out["movable"], out["obs60"], out["obs0"], out["p60"], out["p0"]), (0, 4, 3, 1.0, 1.0))

    def test_permutation_measures_offsets_from_contract_start(self):
        groups = [([1700000102], [1700000102]), ([1700000600], [1700000600])]
        labels = [("btc-updown-5m-1700000100", "1"), ("btc-updown-5m-1700000400", "1")]
        out = aligned(groups, labels, seed=8, draws=1999)
        self.assertEqual(out, aligned(groups, labels, seed=8, draws=1999))
        self.assertEqual((out["movable"], out["obs60"], out["obs0"]), (2, 2, 2))
        self.assertAlmostEqual(out["p60"], 0.5, delta=0.05)
        self.assertEqual(out["p60"], out["p0"])
        self.assertEqual(out["p0"], (1 + out["ge0"]) / 2000)


if __name__ == "__main__":
    unittest.main()
