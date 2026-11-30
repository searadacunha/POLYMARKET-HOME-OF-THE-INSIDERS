"""Coverage outputs with known answers: the first block covered and the providers of coverage_report, then a published
coverage table re-derived from the files it was built from.

    cd integrations/forensic-intelligence && python3 -B -m unittest tests.test_coverage_dates -v
"""
import csv
import json
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
from coverage import coverage_report  # noqa: E402

RESULTS = HERE.parents[3] / "investigations" / "data-completion-20261123" / "results"
SCOPE = {"chain_id": 137, "contract_address": "0x" + "a" * 40, "topic0": "0x" + "b" * 64, "protocol_variant": "CLOB_V2",
         "from_block": 100, "to_block_exclusive": 130}
CUTOFF = "2026-10-02T00:00:00Z"


def scan(start, end, provider, **changes):
    return {**{k: SCOPE[k] for k in ("chain_id", "contract_address", "topic0", "protocol_variant")}, "from_block": start,
            "to_block_exclusive": end, "completed": True, "cursor_exhausted": True, "truncated": False,
            "observed_at_utc": "2026-10-01T00:00:00Z", "provider": provider, **changes}


class FirstBlockAndProviders(unittest.TestCase):
    def test_the_first_covered_block_is_where_the_first_accepted_scan_starts_inside_the_scope(self):
        got = coverage_report(SCOPE, [scan(105, 118, "a"), scan(118, 130, "b")], CUTOFF)
        self.assertEqual((got["merged_covered_intervals"][0][0], got["missing_ranges"]), (105, [[100, 105]]))
        self.assertEqual((got["reported_covered_blocks"], got["reported_fraction"], got["status"]), (25, "0.833333333", "REPORTED_RANGE_INCOMPLETE"))

    def test_a_scan_that_starts_before_the_scope_is_clipped_to_it(self):
        got = coverage_report(SCOPE, [scan(40, 110, "a")], CUTOFF)
        self.assertEqual((got["merged_covered_intervals"], got["reported_covered_blocks"], got["missing_ranges"]), ([[100, 110]], 10, [[110, 130]]))

    def test_a_rejected_scan_neither_moves_the_first_block_nor_names_its_provider(self):
        got = coverage_report(SCOPE, [scan(100, 112, "early", truncated=True), scan(112, 130, "late"),
                                      scan(100, 130, "future", observed_at_utc="2026-10-03T00:00:00Z")], CUTOFF)
        self.assertEqual((got["merged_covered_intervals"], got["providers"]), ([[112, 130]], ["late"]))
        self.assertEqual([r["reason"] for r in got["rejected_scans"]], ["INCOMPLETE_OR_TRUNCATED", "OBSERVED_AFTER_CUTOFF"])

    def test_a_scan_observed_exactly_at_the_cutoff_counts(self):
        got = coverage_report(SCOPE, [scan(100, 130, "a", observed_at_utc=CUTOFF)], CUTOFF)
        self.assertEqual((got["status"], got["providers"]), ("REPORTED_RANGE_COVERED", ["a"]))

    def test_coverage_per_provider_needs_one_call_per_provider(self):
        # the union says the scope is covered; it does not say which provider covered which block (no per-source output)
        scans = [scan(100, 120, "a"), scan(115, 130, "b")]
        union = coverage_report(SCOPE, scans, CUTOFF)
        self.assertEqual((union["status"], union["providers"], union["merged_covered_intervals"]), ("REPORTED_RANGE_COVERED", ["a", "b"], [[100, 130]]))
        alone = {p: coverage_report(SCOPE, [s for s in scans if s["provider"] == p], CUTOFF)["missing_ranges"] for p in ("a", "b")}
        self.assertEqual(alone, {"a": [[120, 130]], "b": [[100, 115]]})


def rows(name):
    with open(RESULTS / name, newline="") as f:
        return list(csv.DictReader(f))


@unittest.skipUnless((RESULTS / "coverage_by_chain.csv").exists(), "data-completion-20261123 results not in this checkout")
class PublishedCoverageTable(unittest.TestCase):
    """investigations/data-completion-20261123/results/coverage_by_chain.csv and the dated rows of data_gap_matrix.csv,
    re-derived here from ledger_results.json, eth_weeks_coverage.csv and cross_chain_routes.csv, without its generator."""

    def weeks(self):
        by = defaultdict(list)
        for row in rows("eth_weeks_coverage.csv"):
            by[row["stream"]].append(row)
        return by

    def test_coverage_by_chain_follows_from_its_inputs(self):
        ledger = json.loads((RESULTS / "ledger_results.json").read_text())
        plan = ledger["plan"]
        want = [{"chain_id": "137", "dataset": "cohort logs", "blocks_or_weeks": f"{plan['start_block']}..{plan['end_block']}",
                 "records": str(ledger["unique_logs"]), "status": "COMPLETE" if all(v["complete"] for v in ledger["stream_coverage"].values()) else "PARTIAL",
                 "provider": plan["provider"]}]
        for stream, weeks in sorted(self.weeks().items()):
            names = sorted(w["week"] for w in weeks)   # the generator types this span by hand: it is derived here
            want.append({"chain_id": "1", "dataset": stream, "blocks_or_weeks": f"{names[0]}..{names[-1]}",
                         "records": str(sum(int(w["events"]) for w in weeks)),
                         "status": "COMPLETE" if {w["coverage_status"] for w in weeks} == {"COMPLETE"} else "PARTIAL",
                         "provider": "public Ethereum RPC and keyless explorer"})
        routes = rows("cross_chain_routes.csv")
        want.append({"chain_id": "42161", "dataset": "PR 109 passages", "blocks_or_weeks": f"{len(routes)} receipts", "records": str(len(routes)),
                     "status": "COMPLETE", "provider": "tenderly, drpc, arb1, 1rpc"})   # status and providers: no input file states them
        self.assertEqual(rows("coverage_by_chain.csv"), want)

    def test_the_first_and_last_weeks_of_the_gap_matrix_are_the_earliest_and_latest_weeks_scanned(self):
        published = {r["dataset_id"]: r for r in rows("data_gap_matrix.csv") if r["dataset_id"].startswith("eth_weeks:")}
        derived = {f"eth_weeks:{s}": (min(w["week"] for w in ws), max(w["week"] for w in ws), str(len(ws)),
                                      str(sum(w["coverage_status"] == "COMPLETE" for w in ws))) for s, ws in self.weeks().items()}
        self.assertEqual({k: (r["first_timestamp_utc"], r["last_timestamp_utc"], r["expected_records"], r["observed_records"]) for k, r in published.items()},
                         derived)
        self.assertEqual(derived["eth_weeks:1/changenow_native"][1:], ("2026-W38", "23", "6"))   # 17 of 23 weeks partial: never called complete


if __name__ == "__main__":
    unittest.main()
