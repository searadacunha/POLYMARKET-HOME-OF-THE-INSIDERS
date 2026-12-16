"""Bounded continuous, read-only NEX capture using the existing private run DB.

HTTP metadata/trades are collected first with capture.py. This process only
subscribes to public books. SIGTERM is a clean stop; a restart never resets its
connection budget or deadline and always waits for new websocket snapshots.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

from .capture import Capture, now
from .decode import frame_account
from .nex import Books

URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"


class Recorder:
    def __init__(self, capture):
        self.capture, self.db = capture, capture.db
        self.config = capture.config["book_capture"]
        self.book = Books(self.config["assets"], time.time())
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS ws_connections(id INTEGER PRIMARY KEY, requested_utc TEXT,
                connected_utc TEXT, ended_utc TEXT, reason TEXT);
            CREATE TABLE IF NOT EXISTS ws_frames(id INTEGER PRIMARY KEY, connection_id INTEGER,
                received REAL, monotonic_ns INTEGER, raw BLOB, sha256 TEXT, decisions TEXT);
            CREATE TABLE IF NOT EXISTS ws_events(id INTEGER PRIMARY KEY, utc TEXT, kind TEXT, body TEXT);
            CREATE TABLE IF NOT EXISTS ws_status(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT);
        """)
        for raw, digest in self.db.execute("SELECT raw,sha256 FROM ws_frames"):
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("websocket raw digest mismatch")
        for key in ("connection_budget", "max_bytes", "stop_at"):
            if type(self.config.get(key)) is not int or self.config[key] < 1:
                raise ValueError(f"invalid book_capture.{key}")
        assets = self.config["assets"]
        if not assets or len(set(assets)) != len(assets) or any(not isinstance(a, str) or not a.isdecimal() for a in assets):
            raise ValueError("assets must be distinct decimal token/position IDs")
        self.last_frame = None
        self.connection = None

    def room(self, need=2_000_000):
        if time.time() >= self.config["stop_at"]:
            raise RuntimeError("deadline")
        size = self.db.execute("PRAGMA page_count").fetchone()[0] * self.db.execute("PRAGMA page_size").fetchone()[0]
        if size + need > self.config["max_bytes"]:
            raise RuntimeError("run_disk_limit")
        if shutil.disk_usage(self.capture.path).free < 13_500_000_000 + need:
            raise RuntimeError("disk_floor")

    def event(self, kind, body):
        with self.db:
            self.db.execute("INSERT INTO ws_events(utc,kind,body) VALUES(?,?,?)", (now(), kind, json.dumps(body)))

    def start_connection(self):
        self.room()
        if self.db.execute("SELECT count(*) FROM ws_connections").fetchone()[0] >= self.config["connection_budget"]:
            raise RuntimeError("connection_budget")
        self.book.reset(time.time())
        with self.db:
            self.connection = self.db.execute("INSERT INTO ws_connections(requested_utc) VALUES(?)", (now(),)).lastrowid
        self.event("connect_attempt", {"id": self.connection})
        return self.connection

    def record(self, raw, received, mono):
        data = raw.encode() if isinstance(raw, str) else raw
        # Reserve before recv in the driver; persist bytes before any decoding.
        with self.db:
            frame_id = self.db.execute("INSERT INTO ws_frames(connection_id,received,monotonic_ns,raw,sha256) VALUES(?,?,?,?,?)",
                                       (self.connection, received, mono, data, hashlib.sha256(data).hexdigest())).lastrowid
        decisions = []
        resync = False
        if data not in (b"PONG", b"PING", b"pong", b"ping"):
            try:
                account = frame_account(json.loads(data))
                for ordinal, row in enumerate(account["rows"]):
                    result = self.book.consume(row, received)
                    result["row_ordinal"] = ordinal
                    try:
                        result["server_to_receive_ms"] = received * 1000 - int(row["timestamp"])
                    except (KeyError, TypeError, ValueError, OverflowError):
                        result["server_to_receive_ms"] = None
                    decisions.append(result)
                    resync = resync or result["resync"]
                for problem in account["problems"]:
                    decisions.append({"action": "decode_problem", **problem})
                    resync = resync or problem.get("event_type") in {None, "book", "price_change"}
            except Exception as exc:
                decisions.append({"action": "invalid_frame", "error": str(exc)})
                resync = True
        # A null decisions field explicitly marks an interrupted decode.
        encoded = json.dumps(decisions)
        self.room(3 * (len(data) + len(encoded.encode())) + 1_000_000)
        with self.db:
            self.db.execute("UPDATE ws_frames SET decisions=? WHERE id=?", (encoded, frame_id))
        self.last_frame = received
        if resync:
            self.book.quarantine(received, "reconnect_required")
        return resync

    def heartbeat(self, status):
        report = {"run_id": self.capture.config["run_id"], "schema_version": "polymarket-nex-capture/1",
                  "code_sha": self.capture.config["code_sha"], "pid": os.getpid(), "utc": now(),
                  "status": status, "last_frame": self.last_frame, "books": self.book.status(),
                  "connection_attempts": self.db.execute("SELECT count(*) FROM ws_connections").fetchone()[0],
                  "frames": self.db.execute("SELECT count(*) FROM ws_frames").fetchone()[0],
                  "hash_validation": "not implemented; continuity uses epoch/seq, hash retained raw",
                  "observation_latency": "server-to-local clock difference, not calibrated one-way latency"}
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ws_status VALUES(1,?)", (json.dumps(report),))
        self.event("heartbeat", report)
        return report

    def end_connection(self, reason):
        self.book.quarantine(time.time(), reason)
        with self.db:
            self.db.execute("UPDATE ws_connections SET ended_utc=?,reason=? WHERE id=?", (now(), reason, self.connection))
        self.event("disconnect", {"id": self.connection, "reason": reason})


def run(recorder, connect):
    stopping = False

    def stop(signum, frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    reason = "stopped"
    try:
        while not stopping:
            recorder.start_connection()
            reason = "stopped"
            try:
                with connect(URL, open_timeout=20, close_timeout=5, ping_interval=20,
                             ping_timeout=20, max_size=2_000_000, max_queue=16) as ws:
                    with recorder.db:
                        recorder.db.execute("UPDATE ws_connections SET connected_utc=? WHERE id=?", (now(), recorder.connection))
                    ws.send(json.dumps({"assets_ids": recorder.config["assets"], "type": "market"}))
                    pulse = 0
                    last_received = time.time()
                    while not stopping:
                        recorder.room(20_000_000)
                        if time.time() - pulse >= 10:
                            ws.send("PING")
                            recorder.heartbeat("running")
                            pulse = time.time()
                        try:
                            raw = ws.recv(timeout=1)
                        except TimeoutError:
                            if time.time() - last_received > 30:
                                raise RuntimeError("silent_connection_30s")
                            continue
                        last_received = time.time()
                        if recorder.record(raw, last_received, time.monotonic_ns()):
                            raise RuntimeError("continuity_resync")
            except Exception as exc:
                reason = f"{type(exc).__name__}: {exc}"
            finally:
                recorder.end_connection(reason)
                recorder.heartbeat("quarantined")
            if not stopping:
                # Persisted attempts bound failures across process restarts.
                delay = min(60, 2 ** min(recorder.connection, 6))
                for _ in range(delay):
                    if stopping:
                        break
                    time.sleep(1)
    except RuntimeError as exc:
        reason = str(exc)
    finally:
        recorder.heartbeat("stopped: " + reason)


def main():
    from websockets.sync.client import connect
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    config = json.loads(args.config.read_text())
    root = Path(__file__).resolve().parents[2]
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "monitoring"], cwd=root, text=True)
    if config["code_sha"] != sha or dirty:
        p.error("commit collector code and use its exact SHA before starting a new run")
    capture = Capture(args.out, config)
    try:
        run(Recorder(capture), connect)
    finally:
        capture.close()


if __name__ == "__main__":
    main()
