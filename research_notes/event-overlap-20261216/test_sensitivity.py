"""Offline baseline and falsification checks. No external dependencies."""
import itertools
import json
import math
import unittest

import controls
import replay


def row(event, time, cls="a", price=.2, win=1, pop="validation_info"):
    return {"event": event, "t": time, "class": cls, "price": price, "win": win,
            "population": pop, "hours_before_real_close": 0.0001}


class HistoricalTests(unittest.TestCase):
    def test_tail_matches_full_enumeration(self):
        prices = [.0, .15, .81, 1.]
        for k in range(6):
            expected = sum(math.prod(p if flag else 1-p for p, flag in zip(prices, state))
                           for state in itertools.product((0, 1), repeat=4) if sum(state) >= k)
            self.assertAlmostEqual(replay.upper_tail(prices, k), expected)

    def test_holm_monotone(self):
        cells = [{"p": p} for p in [.021, .02, 1., .001]]
        replay.adjust(cells)
        self.assertEqual([x["holm"] for x in cells], [.06, .06, 1., .004])

    def test_whole_event_omitted_at_embargo_boundary(self):
        d = row("d", 0, pop="discovery_info")
        items = [d, row("e", 86401), row("e", 86405, cls="b"), row("f", 86402)]
        full, late, cutoff = replay.partition(items)
        self.assertEqual((len(full), late, cutoff), (3, [items[-1]], 86401))

    def test_discovery_overlap_blocked(self):
        with self.assertRaises(ValueError):
            replay.partition([row("x", 0, pop="discovery_info"), row("x", 90000, cls="b")])

    def test_weighting_and_opposite_sides(self):
        g = replay.summarize([row("e", 1, price=0), row("e", 2, price=1, win=0), row("f", 3, price=0)], 100)
        self.assertAlmostEqual(g["per_alert"]["excess"], 1/3)
        self.assertAlmostEqual(g["per_event"]["excess"], .5)
        self.assertEqual(g["mixed_outcome_events"], 1)

    def test_nonfinite_price_bad_outcome_and_duplicate_rejected(self):
        for rows in ([row("x", 1, price=float("nan"))], [row("x", 1, win=True)],
                     [row("x", 1), row("x", 5)]):
            with self.assertRaises(ValueError):
                replay.validate(rows)

    def test_historical_anchor(self):
        rows = [json.loads(s) for s in replay.SOURCE.read_bytes().splitlines()]
        out = replay.diagnostics(rows, draws=100)
        full, late = (out["panels"][key] for key in ("original", "embargo"))
        self.assertEqual((full["rows"], full["events"], late["rows"], late["events"]), (2885, 949, 687, 289))
        published = json.loads((controls.ROOT / "derived/historical_recount.json").read_text())
        self.assertAlmostEqual(full["per_alert"]["excess"], published["declared"]["excess"])
        self.assertEqual(out["comparisons"], 24)
        self.assertTrue(all(c["holm"] > .05 for c in out["cells"]))


class MatchingTests(unittest.TestCase):
    def test_self_and_all_treated_removed(self):
        treated = (100, 150, .1, True)
        pool = [(i, i+10, .03, False) for i in range(4)] + [treated, (50, 60, .01, True)]
        audit = controls.compare(treated, pool)
        self.assertIsNotNone(audit["original_gap"])
        self.assertIsNone(audit["disjoint_gap"])
        self.assertEqual(audit["known"], 4)

    def test_exit_must_be_strictly_prior(self):
        treated = (100, 150, .1, True)
        pool = [(i, i+10, .03, False) for i in range(4)] + [(90, 100, .03, False)]
        self.assertIsNone(controls.compare(treated, pool)["prior_gap"])
        pool.append((88, 98, .03, False))
        self.assertAlmostEqual(controls.compare(treated, pool)["prior_gap"], .07)

    def test_latency_exit_cost_and_split_end(self):
        quotes = ([1, 5, 65], [.39, .4, .45], [.4, .41, .5])
        self.assertIsNone(controls.fill(quotes, 0, 60, 5, 65, 0, 0))
        _, gross = controls.fill(quotes, 0, 60, 5, 66, 0, 0)
        _, net = controls.fill(quotes, 0, 60, 5, 66, .04, .001)
        self.assertAlmostEqual(gross, .04)
        self.assertAlmostEqual(net, gross - .04*(.41*.59 + .45*.55) - .002)

    def test_frozen_imbalance(self):
        out = controls.run()
        self.assertEqual((out["cells"], out["decisions"], out["also_control"]), (135, 14, 13))
        test = [c for c in out["results"] if c["split"] == "TEST"]
        for k, expected in (("original_gap", 6), ("disjoint_gap", 3), ("prior_gap", 0)):
            self.assertEqual(sum(any(r[k] is not None for r in c["rows"]) for c in test), expected)


if __name__ == "__main__":
    unittest.main()
