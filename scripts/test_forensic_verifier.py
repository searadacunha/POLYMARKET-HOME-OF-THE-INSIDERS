"""Portable replay checks: exact fields and an independent Fisher oracle."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

NOTE = Path(__file__).resolve().parents[1] / "research_notes/forensic-engine-2026-11-13"
spec = importlib.util.spec_from_file_location("forensic_verify", NOTE / "verify.py")
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


class Verification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads((NOTE / "data/results.json").read_text())["evaluation"]
        cls.fresh = verify.evaluate([json.loads(l) for l in (NOTE / "data/scored_prints.jsonl").read_text().splitlines() if l])

    def test_original_archive_matches_independent_recomputation(self):
        self.assertTrue(verify.same_evaluation(self.fresh, self.saved))

    def test_exact_rational_probabilities_match_both_libm_results(self):
        exact = copy.deepcopy(self.saved)
        for name, p in zip(exact["family"], (5 / 8, 6 / 7, 1 / 3)):
            exact["tests"][name]["validation"]["fisher_one_sided"] = p
        self.assertTrue(verify.same_evaluation(exact, self.saved))
        self.assertTrue(verify.same_evaluation(self.fresh, exact))

    def test_equal_but_wrong_probabilities_are_rejected(self):
        for p in (0.5, 0.625 + 1e-12, -1.0, 2.0, float("nan"), float("inf"), True, None):
            with self.subTest(p=p):
                bad = copy.deepcopy(self.saved)
                bad["tests"]["H1_DEPTH_CONSUMPTION"]["validation"]["fisher_one_sided"] = p
                self.assertFalse(verify.same_evaluation(bad, bad))
                self.assertFalse(verify.same_evaluation(bad, self.saved))
                self.assertFalse(verify.same_evaluation(self.fresh, bad))

    def test_other_fields_are_exact_even_for_one_float_step(self):
        import math
        mutations = [
            (("alpha",), math.nextafter(self.saved["alpha"], 1.0)),
            (("rows", "validation"), self.saved["rows"]["validation"] + 1),
            (("tests", "H1_DEPTH_CONSUMPTION", "decision"), "PASSES_VALIDATION"),
            (("tests", "H1_DEPTH_CONSUMPTION", "validation", "control_non_moves"), True),
            (("tests", "H1_DEPTH_CONSUMPTION", "validation", "signal_moves"), 4),
            (("tests", "H1_DEPTH_CONSUMPTION", "validation", "permutation_one_sided"), 0.1),
        ]
        for path, value in mutations:
            with self.subTest(path=path):
                bad = copy.deepcopy(self.saved)
                node = bad
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = value
                self.assertFalse(verify.same_evaluation(self.fresh, bad))

    def test_missing_probability_is_not_ignored(self):
        bad = copy.deepcopy(self.saved)
        del bad["tests"]["H1_DEPTH_CONSUMPTION"]["validation"]["fisher_one_sided"]
        self.assertFalse(verify.same_evaluation(self.fresh, bad))


if __name__ == "__main__":
    unittest.main()
