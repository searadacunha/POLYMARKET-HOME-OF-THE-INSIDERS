"""Crash, cap and rejection tests for the durable private HTTP capture."""
import io
import json
from pathlib import Path
import tempfile
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from monitoring.livecollect.capture import Capture, SourceError, validate_url


def page(rows, cursor=None):
    return {"data": rows, "pagination": {"has_more": cursor is not None, "next_cursor": cursor}}


class Response(io.BytesIO):
    def __init__(self, value, status=200, headers=None):
        super().__init__(json.dumps(value).encode())
        self.status, self.headers = status, headers or {"Date": "Wed, 16 Dec 2026 14:00:00 GMT"}


class DurableCapture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = {"run_id": "synthetic", "code_sha": "0" * 40, "period": {"start": 1, "end": 20}, "attempt_budget": 6,
                       "streams": [{"name": "trades", "url": "https://data-api.polymarket.com/v2/trades?user=0xabc&start=1&end=20&limit=1", "shape": "paged"}]}
        self.urls = []
        disk = patch("monitoring.livecollect.capture.shutil.disk_usage", return_value=SimpleNamespace(free=20_000_000_000))
        disk.start()
        self.addCleanup(disk.stop)

    def open(self, responses, config=None, clock=lambda: 100):
        responses = iter(responses)
        def request(req, timeout):
            self.urls.append(req.full_url)
            r = next(responses)
            if isinstance(r, BaseException):
                raise r
            return r
        return Capture(self.temp.name, config or self.config, opener=request, clock=clock, sleep=lambda _: None)

    def test_limit_then_resume_keeps_raw_pages_and_original_filters(self):
        cap = self.open([Response(page([{"timestamp": 10}], "a"))])
        first = cap.run(page_cap=1)
        self.assertEqual((first["status"], first["attempts"], first["coverage"][0]["cursor"]), ("PARTIAL", 1, "a"))
        cap.close()
        cap = self.open([Response(page([], "b")), Response(page([{"timestamp": 11}]))])
        try:
            result = cap.run()
            self.assertEqual((result["status"], result["attempts"]), ("REQUESTED_READS_COMPLETE", 3))
            self.assertEqual(cap.db.execute("SELECT count(*) FROM attempts WHERE accepted=1").fetchone()[0], 3)
            self.assertTrue(all("start=1&end=20&limit=1" in u for u in self.urls))
            self.assertTrue(self.urls[1].endswith("cursor=a"))
            self.assertTrue(self.urls[2].endswith("cursor=b"))
        finally:
            cap.close()

    def test_v2_local_window_keeps_ties_and_provenance_without_early_stop(self):
        self.config.update(schema_version="polymarket-http-capture/2",
                           trade_window={"start": 10, "end": 10, "inclusive": True})
        self.config["streams"][0]["url"] = "https://data-api.polymarket.com/v2/trades?condition=0xabc&limit=1"
        row = {"timestamp": 10, "transaction_hash": "a", "proxy_wallet": "w", "token_id": "1",
               "side": "BUY", "size": 1, "price": .5}
        cap = self.open([Response(page([dict(row, timestamp=9)], "a")),
                         Response(page([], "b")), Response(page([row, row, dict(row, timestamp=11)]))])
        try:
            self.assertEqual(cap.run(1)["status"], "PARTIAL")
            result = cap.run(2)
            report = result["coverage"][0]["trade_coverage"]
            self.assertEqual((report["raw_occurrences"], report["in_window_occurrences"]), (4, 2))
            self.assertEqual(report["proof"], "documented_cursor_exhaustion")
            rows = list(cap.trade_rows())
            self.assertEqual([r["_observation"]["row_ordinal"] for r in rows], [0, 0, 1, 2])
            self.assertEqual(rows[1]["_observation"]["response_sha256"], rows[2]["_observation"]["response_sha256"])
        finally:
            cap.close()

    def test_interruption_consumes_attempt_and_never_commits_completion(self):
        cap = self.open([KeyboardInterrupt()])
        with self.assertRaises(KeyboardInterrupt):
            cap.run()
        self.assertEqual(cap.manifest()["status"], "PARTIAL")
        cap.close()
        cap = self.open([Response(page([]))])
        try:
            result = cap.run()
            self.assertEqual(result["attempts"], 2)
            self.assertEqual([x["accepted"] for x in result["source_manifest"]], [0, 1])
        finally:
            cap.close()

    def test_invalid_cursor_and_contradiction_keep_accepted_prefix(self):
        for bad in [Response({"error": "invalid cursor"}, 400),
                    Response({"data": [], "pagination": {"has_more": False, "next_cursor": "b"}}),
                    Response(page([], "a"))]:
            with self.subTest(bad=bad):
                with tempfile.TemporaryDirectory() as directory:
                    old = self.temp.name
                    self.temp.name = directory
                    cap = self.open([Response(page([{"timestamp": 10}], "a")), bad])
                    try:
                        result = cap.run()
                        self.assertEqual((result["status"], result["coverage"][0]["cursor"]), ("PARTIAL", "a"))
                        self.assertEqual([x["accepted"] for x in result["source_manifest"]], [1, 0])
                    finally:
                        cap.close()
                        self.temp.name = old

    def test_retry_after_is_persistent_and_never_truncated(self):
        cap = self.open([Response({"error": "busy"}, 429, {"Retry-After": "120"})])
        self.assertEqual(cap.run()["attempts"], 1)
        cap.close()
        cap = self.open([], clock=lambda: 200)
        self.assertEqual(cap.run()["attempts"], 1)
        cap.close()
        cap = self.open([Response(page([]))], clock=lambda: 221)
        try:
            self.assertEqual(cap.run()["status"], "REQUESTED_READS_COMPLETE")
        finally:
            cap.close()

    def test_budget_survives_restart_and_config_cannot_recreate_it(self):
        self.config["attempt_budget"] = 1
        cap = self.open([Response(page([], "a"))])
        self.assertEqual(cap.run()["status"], "PARTIAL")
        cap.close()
        cap = self.open([])
        self.assertEqual(cap.run()["attempts"], 1)
        cap.close()
        with self.assertRaisesRegex(ValueError, "identical configuration"):
            self.open([], config={**self.config, "attempt_budget": 2})

    def test_raw_tamper_refused_on_resume(self):
        cap = self.open([Response(page([]))])
        cap.run()
        with cap.db:
            cap.db.execute("UPDATE attempts SET body=?", (b"{}",))
        cap.close()
        with self.assertRaisesRegex(SourceError, "digest mismatch"):
            self.open([])

    def test_low_disk_refuses_before_attempt_and_second_writer_is_refused(self):
        cap = self.open([])
        try:
            with self.assertRaises(BlockingIOError):
                self.open([])
            with patch("monitoring.livecollect.capture.shutil.disk_usage", return_value=SimpleNamespace(free=13_000_000_000)):
                with self.assertRaises(OSError):
                    cap.run()
            self.assertEqual(cap.manifest()["attempts"], 0)
        finally:
            cap.close()

    def test_nonpaged_shapes_and_request_allowlist(self):
        self.config["streams"][0].update(url="https://clob.polymarket.com/time", shape="integer")
        cap = self.open([Response(1797400000)])
        try:
            self.assertEqual(cap.run()["status"], "REQUESTED_READS_COMPLETE")
        finally:
            cap.close()
        for url in ("http://data-api.polymarket.com/v2/trades", "https://clob.polymarket.com/order",
                    "https://evil.example/v2/trades", "https://data-api.polymarket.com/v2/trades?cursor=a",
                    "https://data-api.polymarket.com/v2/trades?condition=0xabc&start=1&end=20"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_url(url)

    def test_http_200_error_and_missing_book_cannot_complete_capture(self):
        self.config["streams"][0].update(url="https://clob.polymarket.com/book?token_id=1", shape="object")
        cap = self.open([Response({"error": "unavailable"}), Response({}),
                         Response({"asset_id": "2", "timestamp": "10", "bids": [], "asks": []}),
                         Response({"asset_id": "1", "timestamp": "10", "bids": [], "asks": []})])
        try:
            for _ in range(3):
                self.assertEqual(cap.run()["status"], "PARTIAL")
            self.assertEqual(cap.run()["status"], "REQUESTED_READS_COMPLETE")
            counts = cap.manifest()["coverage"][0]["counts"]
            self.assertEqual((counts["errors"], counts["accepted"]), (3, 1))
        finally:
            cap.close()

    def test_gamma_keyset_requires_continuation_and_rejects_error_rows(self):
        self.config["streams"][0].update(url="https://gamma-api.polymarket.com/markets/keyset?limit=1", shape="keyset")
        cap = self.open([Response({"markets": [{"id": "1", "question": "Q?"}], "next_cursor": "next"}),
                         Response({"markets": [{"error": "unavailable"}], "next_cursor": None}),
                         Response({"markets": [], "next_cursor": None})])
        try:
            self.assertEqual(cap.run(page_cap=1)["status"], "PARTIAL")
            self.assertEqual(cap.run()["status"], "PARTIAL")
            self.assertEqual(cap.run()["status"], "REQUESTED_READS_COMPLETE")
            self.assertTrue(self.urls[1].endswith("after_cursor=next"))
            self.assertEqual(self.urls[1], self.urls[2])
        finally:
            cap.close()


if __name__ == "__main__":
    unittest.main()
