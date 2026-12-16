import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from monitoring.livecollect.capture import Capture
from monitoring.livecollect.books import Recorder


class BookCapture(unittest.TestCase):
    def test_restart_counts_attempts_preserves_raw_and_requires_new_snapshot(self):
        with tempfile.TemporaryDirectory() as directory, patch("monitoring.livecollect.capture.shutil.disk_usage", return_value=SimpleNamespace(free=20_000_000_000)):
            config = {"run_id": "synthetic", "code_sha": "0" * 40, "attempt_budget": 1,
                      "streams": [{"name": "clock", "url": "https://clob.polymarket.com/time", "shape": "integer"}],
                      "book_capture": {"assets": ["1"], "connection_budget": 2, "max_bytes": 25_000_000,
                                       "stop_at": int(time.time()) + 600}}
            cap = Capture(directory, config)
            recorder = Recorder(cap)
            recorder.start_connection()
            book = {"event_type": "book", "asset_id": "1", "bids": [], "asks": [], "timestamp": "1000"}
            self.assertFalse(recorder.record(json.dumps(book), 2, 1))
            delta = {"event_type": "price_change", "asset_id": "1", "price": ".5", "size": "10", "side": "BUY", "epoch": "e", "seq": 42}
            self.assertFalse(recorder.record(json.dumps(delta), 3, 2))
            self.assertTrue(recorder.record(json.dumps({**delta, "seq": 44}), 4, 3))
            raw = list(cap.db.execute("SELECT raw,sha256 FROM ws_frames"))
            cap.close()
            cap = Capture(directory, config)
            try:
                recorder = Recorder(cap)
                recorder.start_connection()
                self.assertEqual(list(cap.db.execute("SELECT raw,sha256 FROM ws_frames")), raw)
                recorder.record(json.dumps(delta), 5, 4)
                self.assertNotIn("levels", recorder.book.slots["1"])
                with self.assertRaisesRegex(RuntimeError, "connection_budget"):
                    recorder.start_connection()
                self.assertEqual(recorder.heartbeat("test")["connection_attempts"], 2)
            finally:
                cap.close()

    def test_malformed_frame_is_archived_and_quarantined(self):
        with tempfile.TemporaryDirectory() as directory, patch("monitoring.livecollect.capture.shutil.disk_usage", return_value=SimpleNamespace(free=20_000_000_000)):
            config = {"run_id": "synthetic", "code_sha": "0" * 40, "attempt_budget": 1,
                      "streams": [{"name": "clock", "url": "https://clob.polymarket.com/time", "shape": "integer"}],
                      "book_capture": {"assets": ["1"], "connection_budget": 1, "max_bytes": 25_000_000, "stop_at": int(time.time())+600}}
            cap = Capture(directory, config)
            try:
                recorder = Recorder(cap)
                recorder.start_connection()
                self.assertTrue(recorder.record(b"not json", 2, 1))
                self.assertEqual(cap.db.execute("SELECT raw FROM ws_frames").fetchone()[0], b"not json")
                with patch("monitoring.livecollect.books.shutil.disk_usage", return_value=SimpleNamespace(free=13_000_000_000)):
                    with self.assertRaisesRegex(RuntimeError, "disk_floor"):
                        recorder.room()
            finally:
                cap.close()

    def test_receive_headroom_is_required_before_spending_connection_budget(self):
        with tempfile.TemporaryDirectory() as directory, patch("monitoring.livecollect.capture.shutil.disk_usage", return_value=SimpleNamespace(free=20_000_000_000)):
            config = {"run_id": "synthetic", "code_sha": "0" * 40, "attempt_budget": 1,
                      "streams": [{"name": "clock", "url": "https://clob.polymarket.com/time", "shape": "integer"}],
                      "book_capture": {"assets": ["1"], "connection_budget": 1, "max_bytes": 25_000_000,
                                       "stop_at": int(time.time()) + 600}}
            cap = Capture(directory, config)
            try:
                recorder = Recorder(cap)
                with patch("monitoring.livecollect.books.shutil.disk_usage", return_value=SimpleNamespace(free=13_510_000_000)):
                    with self.assertRaisesRegex(RuntimeError, "disk_floor"):
                        recorder.start_connection()
                self.assertEqual(cap.db.execute("SELECT count(*) FROM ws_connections").fetchone()[0], 0)
                recorder.start_connection()
                self.assertEqual(recorder.heartbeat("test")["connection_attempts"], 1)
            finally:
                cap.close()
