"""Distributional constraints of the simulated scenarios."""
import random
import unittest

from stress import CASES, ROUNDS, UTC_MIDNIGHT, synthetic


class Design(unittest.TestCase):
    def test_rounds_have_no_bucket_spillover(self):
        for case in CASES:
            for seed in range(10):
                groups, labels = synthetic(case, random.Random(seed))
                self.assertEqual(len(groups), ROUNDS)
                for i, ((x, y), (slug, side)) in enumerate(zip(groups, labels)):
                    start = UTC_MIDNIGHT + i * 300
                    self.assertEqual((slug, side), (f"btc-updown-5m-{start}", "0"))
                    self.assertTrue(all(start <= t < start + 300 for t in x + y))
                    if case == "ten_copies" and i % 2 == 0:
                        self.assertEqual(x, y)
                    if case == "common_public_event":
                        self.assertLessEqual(abs(x[0] - y[0]), 2)
                    if case == "last_minute":
                        self.assertGreaterEqual(min(x + y), start + 240)

    def test_reproducibility_and_invalid_setting(self):
        self.assertEqual(synthetic("uniform", random.Random(37)), synthetic("uniform", random.Random(37)))
        with self.assertRaises(ValueError):
            synthetic("unknown", random.Random(37))


if __name__ == "__main__":
    unittest.main()
