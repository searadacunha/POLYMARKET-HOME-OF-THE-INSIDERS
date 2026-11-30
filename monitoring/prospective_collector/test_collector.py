import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from collector import collect, connect, status, verify
from audit import audit


class CollectorTests(unittest.TestCase):
    def test_synthetic_collect_restart_dedup_projection_and_chain(self):
        with tempfile.TemporaryDirectory() as d:
            db = str(Path(d) / "test.sqlite")
            fixture = [{"id": "m1", "events": [{"id": "e1"}], "active": True}]
            fake = lambda url: (json.dumps(fixture).encode(), fixture)
            collect(db, fetcher=fake)
            collect(db, fetcher=fake)
            s = status(db)
            self.assertEqual((s["markets"], s["errors"]), (1, 0))
            self.assertEqual(s["integrity"]["checked"], 8)
            con = connect(db)
            self.assertEqual(con.execute("select count(*) from observations where kind='market'").fetchone()[0], 2)
            con.close()
            report = audit(db)
            self.assertEqual(report["markets"], 1)
            self.assertEqual(report["snapshot_pairs"], 1)
            self.assertEqual(report["price_comparable_pairs"], 0)
            self.assertEqual(report["identity_issues"], [])

    def test_fetch_error_is_durable_and_chain_verifiable(self):
        with tempfile.TemporaryDirectory() as d:
            db = str(Path(d) / "test.sqlite")
            def fail(url): raise OSError("synthetic offline")
            with self.assertRaises(OSError): collect(db, fetcher=fail)
            s = status(db)
            self.assertEqual(s["errors"], 1)
            self.assertTrue(s["integrity"]["ok"])

    def test_sqlite_projection_matches_latest_observation_and_real_price_delta(self):
        with tempfile.TemporaryDirectory() as d:
            db = str(Path(d) / "test.sqlite")
            snapshots = iter(([{"id":"m1","events":[{"id":"e1"}],"outcomePrices":"[\"0.40\",\"0.60\"]"}],
                              [{"id":"m1","events":[{"id":"e1"}],"outcomePrices":"[\"0.45\",\"0.55\"]"}]))
            def fake(url):
                payload = next(snapshots)
                return json.dumps(payload).encode(), payload
            collect(db, fetcher=fake); collect(db, fetcher=fake)
            con = connect(db)
            projected = json.loads(con.execute("select raw_json from markets where market_id='m1'").fetchone()[0])
            observed = json.loads(con.execute("select payload_json from observations where kind='market' order by seq desc limit 1").fetchone()[0])
            self.assertEqual(projected, observed)
            con.close()
            report = audit(db)
            self.assertEqual(report["price_comparable_pairs"], 1)
            self.assertEqual(report["sample_price_deltas"][0]["delta"], [0.05, -0.05])

    def test_audit_detects_tampered_projection_and_hash_chain(self):
        with tempfile.TemporaryDirectory() as d:
            db = str(Path(d) / "test.sqlite")
            fixture = [{"id":"m1","events":[{"id":"e1"}],"outcomePrices":"[\"0.4\",\"0.6\"]"}]
            collect(db, fetcher=lambda url: (json.dumps(fixture).encode(), fixture))
            con = connect(db)
            con.execute("update markets set raw_json='{}'")
            con.commit(); con.close()
            report = audit(db)
            self.assertEqual(report["projection_mismatches"], ["m1"])
            self.assertTrue(report["integrity"]["ok"])
            con = sqlite3.connect(db)
            con.execute("update observations set payload_json='{}' where kind='market'")
            con.commit(); con.close()
            self.assertFalse(audit(db)["integrity"]["ok"])


if __name__ == "__main__":
    unittest.main()
