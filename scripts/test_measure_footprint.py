#!/usr/bin/env python3
"""measure_footprint.py: its counts are the archives' own and the benchmark's, and its costs stay under bounds that an
order-of-magnitude regression would cross.

The account is 0x3b965f7b..., a held-out account of the ledger benchmark with 465 activity rows and 2,394 chain rows. On
29 November 2026 (Apple M3, CPython 3.12.16) its exact ledger took 0.023 s and 6.5 MB of traced Python allocations. The
bounds are about ten times those figures: 0.25 s and 65 MB. Memory is the firmer bound, as it does not depend on the
machine; the time bound would also trip on a machine more than ten times slower. The lookup reads the real wallet index.
Run: python3 -B scripts/test_measure_footprint.py
"""
import csv
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_footprint as m  # noqa: E402

ACCOUNT = "0x3b965f7b2d38b675ba3d6ec551817dec251213d8"
DATA = m.STUDY / "data"
INDEX_ROWS = 336_732  # "336,732 addresses", datasets/WALLET_INDEX.md


def archive(name):
    with gzip.open(DATA / name / f"{ACCOUNT}.json.gz", "rt") as f:
        return json.load(f)


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = m.report([ACCOUNT], index=False)

    def test_the_report_names_the_machine_and_the_run(self):
        self.assertEqual(set(self.report), {"measured_utc", "python", "implementation", "platform", "machine", "ledgers", "max_rss_bytes_untraced"})
        self.assertRegex(self.report["measured_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)

    def test_the_counts_are_those_of_the_archives(self):
        got = self.report["ledgers"][0]
        chain = archive("chain_rows")
        self.assertEqual(got["account"], ACCOUNT)
        self.assertEqual(got["activity_rows"], len(archive("api_rows")["activity"]["rows"]))
        self.assertEqual(got["chain_rows"], sum(len(chain[k]) for k in ("collateral_in", "collateral_out", "tokens_in", "tokens_out")))
        self.assertEqual(got["input_bytes_gzip"], sum((DATA / n / f"{ACCOUNT}.json.gz").stat().st_size for n in m.INPUTS))

    def test_the_ledger_has_the_markets_the_benchmark_scored(self):
        # The benchmark scored every truth market of this account and found no extra one: markets = pairs + extra markets.
        scored = json.loads((m.STUDY / "derived" / "test" / "accounts.json").read_text())["phi_exact"][ACCOUNT]
        self.assertEqual(self.report["ledgers"][0]["markets"], scored["pairs"] + scored["extra_markets"])
        self.assertEqual(scored["pairs"] + scored["extra_markets"], 177)

    def test_the_costs_stay_under_ten_times_the_measured_run(self):
        got = self.report["ledgers"][0]
        self.assertLess(got["seconds"], 0.25)
        self.assertLess(got["tracemalloc_peak_bytes"], 65_000_000)
        self.assertGreater(got["tracemalloc_peak_bytes"], 0)
        self.assertLess(self.report["max_rss_bytes_untraced"], 2_000_000_000)


class Index(unittest.TestCase):
    def test_the_index_step_counts_distinct_addresses_and_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index.csv.gz"
            with gzip.open(path, "wt", newline="") as f:
                w = csv.writer(f)
                w.writerows([["address", "tables"], ["0x01", "1"], ["0x02", "2"], ["0x01", "3"], ["0x03", "1"]])
            got = m.index_step(path)()
            self.assertEqual(got, {"bytes_gzip": path.stat().st_size, "rows": 3, "first_address": "0x01"})

    def test_a_lookup_reads_the_whole_published_index_and_finds_one_row(self):
        got = m.timed(m.lookup_step("0x0000000000000000000000000000000000000000"))
        self.assertEqual((got["rows_scanned"], got["rows_matched"]), (INDEX_ROWS, 1))
        self.assertLess(got["seconds"], 10)  # 0.9 s measured on 29 November 2026


if __name__ == "__main__":
    unittest.main()
