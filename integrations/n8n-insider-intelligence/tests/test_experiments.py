"""Offline regression for the existing n8n orchestrator and experiment checkpoints."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TEMP = tempfile.TemporaryDirectory()
os.environ["PMI_STATE"] = TEMP.name
os.environ["PMI_DISK_PATH"] = TEMP.name

from pmi import db, experiments, modules

CUTOFF = 1796256000
PREVIOUS = "2026-12-02T18:00:00Z"


class ExperimentsTest(unittest.TestCase):
    def setUp(self):
        db.q(experiments.DDL)
        for table in ("local_experiments", "markets", "trades", "market_snapshots", "entries", "missions"):
            db.q(f"DELETE FROM {table}")
        for condition, question, reason, closed in (
            ("eligible", "Will the Oscar go to X?", "AWARD_DECIDED_BY_JURY", True),
            ("violence", "Will the Oscar cause an armed attack?", "AWARD_DECIDED_BY_JURY", True),
            ("crypto", "Will bitcoin price reach the IPO target?", "CORPORATE_DECISION", True),
            ("open", "Will a minister resign?", "APPOINTMENT_RESIGNATION", False),
        ):
            db.q("""INSERT INTO markets
                    (condition_id, question, asym_reason, first_seen_utc, resolved_utc,
                     end_date, excluded, closed, resolved_outcome)
                    VALUES (?, ?, ?, ?, ?, ?, false, ?, 'Yes')""",
                 [condition, question, reason, PREVIOUS, PREVIOUS, PREVIOUS, closed])
            db.q("INSERT INTO market_snapshots VALUES (?, ?, 500, .4, .5, .45)", [condition, CUTOFF-30000])
            db.q("""INSERT INTO trades (trade_key,condition_id,token_id,wallet,side,size,usd,event_ts,ingest_ts)
                    VALUES (?,?, 'token','wallet','SELL',4,2,?,?)""",
                 [condition, condition, CUTOFF-30000, CUTOFF-29000])
        db.q("""INSERT INTO entries
                (entry_id, condition_id, event_ts, ingest_ts, feature_available_ts, prediction_ts)
                VALUES ('E','eligible',?,?,?,?)""",
             [CUTOFF-30000, CUTOFF-29000, CUTOFF-20000, CUTOFF-29000])

    def test_orchestrator_without_gpt_resumes_and_deduplicates(self):
        with patch.object(db, "now_ts", return_value=CUTOFF+60), \
             patch.object(experiments.batch, "space_available", return_value=True), \
             patch.object(modules, "_lisbon_now") as now:
            now.return_value.hour = 0
            now.return_value.weekday.return_value = 3
            db.q("""INSERT INTO local_experiments(version,cutoff,name,status,attempts)
                    VALUES (?,?, 'coverage','RUNNING',1)""", [experiments.VERSION, CUTOFF])
            first = modules.orchestrate()
            self.assertEqual(first["missions"], [])
            self.assertEqual(first["local_experiments"]["name"], "coverage")
            db.close()  # State must survive reopening the database.
            for expected in ("temporal", "ledger", "controls"):
                run = modules.orchestrate()["local_experiments"]
                self.assertEqual((run["status"], run["name"]), ("COMPLETED", expected))
            self.assertEqual(modules.orchestrate()["local_experiments"]["status"], "UP_TO_DATE")
            self.assertEqual(db.q("SELECT count(*) FROM missions")[0][0], 0)
            report = experiments.report()
            results = {item["name"]: item for item in report["experiments"]}
            self.assertEqual(results["coverage"]["attempts"], 2)
            self.assertEqual(results["coverage"]["result"]["eligible_markets"], 1)
            self.assertEqual(results["coverage"]["result"]["all_markets"], 4)
            self.assertEqual(results["coverage"]["result"]["control_candidates"], 1)
            self.assertIsNone(results["coverage"]["result"]["complete_histories"])
            self.assertEqual(results["temporal"]["result"]["temporal_violations"], 1)
            self.assertEqual(results["ledger"]["result"]["sell_exceeds_observed_buy"], 1)
            self.assertEqual(report["synthetic_false_positive_rate"], 11/1024)
            self.assertIsNone(report["real_false_positive_rate"])
        with patch.object(db, "now_ts", return_value=CUTOFF+experiments.DAY+60), \
             patch.object(experiments.batch, "space_available", return_value=True):
            for _ in range(4):
                experiments.tick()
            self.assertEqual(db.q("SELECT count(*) FROM local_experiments WHERE name='controls' AND status='COMPLETED'")[0][0], 1)
            self.assertEqual(db.q("SELECT count(*) FROM local_experiments WHERE status='SKIPPED_UNCHANGED'")[0][0], 1)

    def test_retry_limit_blocks_dependents(self):
        with patch.object(db, "now_ts", return_value=CUTOFF+60), \
             patch.object(experiments.batch, "space_available", return_value=True), \
             patch.object(experiments, "EXPERIMENTS", (
                 ("coverage", (), lambda _: 1/0), *experiments.EXPERIMENTS[1:])):
            for _ in range(3):
                self.assertEqual(experiments.tick()["status"], "ERROR")
            experiments.tick()
            statuses = dict(db.q("SELECT name,status FROM local_experiments"))
            self.assertEqual(statuses, {"coverage":"FAILED", "temporal":"FAILED", "ledger":"FAILED", "controls":"COMPLETED"})


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        db.close()
        TEMP.cleanup()
