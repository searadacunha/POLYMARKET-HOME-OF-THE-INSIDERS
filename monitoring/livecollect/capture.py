"""Bounded, resumable HTTP snapshots. Raw responses and cursors commit together.

No orders, credentials, RPC or background process. Use a private output directory.
Completion describes the requested HTTP window, never completeness of the chain.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from ..phi_monitor.net import SourceError, cursor_page, RETRY
from .trades import trade_observation

SCHEMA = "polymarket-http-capture/1"
ALLOWED = {
    "data-api.polymarket.com": {"/v2/status", "/v2/tokens", "/v2/trades", "/v2/activity", "/v2/positions", "/v2/prices-history"},
    "gamma-api.polymarket.com": {"/markets", "/markets/keyset"},
    "clob.polymarket.com": {"/book", "/time"},
}
MAX_BODY = 2_000_000


def now():
    return datetime.now(timezone.utc).isoformat()


def validate_url(url):
    u = urllib.parse.urlsplit(url)
    if (u.scheme != "https" or u.username or u.password or u.port or u.fragment
            or not (u.path in ALLOWED.get(u.hostname, set()) or
                    (u.hostname == "clob.polymarket.com" and u.path.startswith("/clob-markets/0x")
                     and len(u.path.removeprefix("/clob-markets/0x")) == 64))):
        raise ValueError("capture only supports the listed public GET endpoints")
    if {"cursor", "after_cursor", "offset"} & urllib.parse.parse_qs(u.query).keys():
        raise ValueError("capture owns pagination; omit cursor and offset from the URL")
    query = urllib.parse.parse_qs(u.query)
    if u.path == "/v2/trades" and not query.get("user") and {"start", "end"} & query.keys():
        raise ValueError("trade time filters are only honored for user queries; capture the market feed without them")


def validate_snapshot(payload, url):
    """An HTTP 200 object alone is not evidence that the requested source answered."""
    path = urllib.parse.urlsplit(url).path
    if isinstance(payload, dict) and ("error" in payload or "errors" in payload):
        raise SourceError("source returned an error object with HTTP 200")
    rows = payload if isinstance(payload, list) else payload.get("data", payload.get("markets")) if isinstance(payload, dict) else None
    if isinstance(rows, list) and any(not isinstance(r, dict) or "error" in r or "errors" in r for r in rows):
        raise SourceError("invalid or error row in snapshot")
    if path in {"/markets", "/markets/keyset"} and isinstance(rows, list):
        if any(not isinstance(r.get("id"), (str, int)) or not isinstance(r.get("question"), str) for r in rows):
            raise SourceError("market row without identity or question")
    required = ({"bids", "asks", "asset_id", "timestamp"} if path == "/book" else
                {"t", "mos", "mts"} if path.startswith("/clob-markets/") else
                {"markets", "next_cursor"} if path == "/markets/keyset" else set())
    if required and (not isinstance(payload, dict) or not required <= payload.keys()):
        raise SourceError(f"missing snapshot fields for {path}")
    if path == "/book":
        token = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("token_id", [None])[0]
        if str(payload["asset_id"]) != token or any(not isinstance(payload[k], list) for k in ("bids", "asks")):
            raise SourceError("book token or depth does not match request")
        if any(not isinstance(level, dict) or not {"price", "size"} <= level.keys()
               for level in payload["bids"] + payload["asks"]):
            raise SourceError("invalid book level")
    if path == "/markets/keyset" and not isinstance(payload["markets"], list):
        raise SourceError("invalid catalogue snapshot")
    if path == "/v2/status":
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or not {"computed_at", "age_seconds", "serving", "ingestion"} <= data.keys():
            raise SourceError("missing freshness measurements")


class Capture:
    def __init__(self, path, config, *, opener=urllib.request.urlopen, clock=time.time, sleep=time.sleep):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = (self.path / "writer.lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise
        self.opener, self.clock, self.sleep = opener, clock, sleep
        self.db = sqlite3.connect(self.path / "capture.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS config (body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS streams (name TEXT PRIMARY KEY, url TEXT, shape TEXT,
                cursor TEXT, complete INTEGER NOT NULL DEFAULT 0, retry_at REAL NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY, stream TEXT, url TEXT,
                cursor TEXT, requested_utc TEXT, first_received_utc TEXT, received_utc TEXT,
                status INTEGER, headers TEXT, body BLOB, sha256 TEXT, accepted INTEGER DEFAULT 0, error TEXT, row_count INTEGER);
        """)
        encoded = json.dumps(config, sort_keys=True)
        old = self.db.execute("SELECT body FROM config").fetchone()
        if old and old[0] != encoded:
            self.close()
            raise ValueError("resume requires the identical configuration, budget and code SHA")
        if not old:
            if type(config["attempt_budget"]) is not int or config["attempt_budget"] < 1:
                raise ValueError("attempt_budget must be a positive integer")
            if not config["streams"] and not config.get("book_capture"):
                raise ValueError("capture needs at least one stream")
            with self.db:
                for spec in config["streams"]:
                    validate_url(spec["url"])
                    route = urllib.parse.urlsplit(spec["url"]).path
                    expected = ("keyset" if route == "/markets/keyset" else
                                "paged" if route in {"/v2/trades", "/v2/activity", "/v2/positions", "/v2/prices-history"} else
                                "data_array" if route == "/v2/tokens" else "array" if route == "/markets" else
                                "integer" if route == "/time" else "object")
                    if spec["shape"] != expected:
                        raise ValueError(f"{route} requires shape={expected}")
                    self.db.execute("INSERT INTO streams(name,url,shape) VALUES(?,?,?)", (spec["name"], spec["url"], spec["shape"]))
                self.db.execute("INSERT INTO config VALUES(?)", (encoded,))
        self.config = config
        window = config.get("trade_window")
        if window is not None and (config.get("schema_version") != "polymarket-http-capture/2" or
                window.get("inclusive") is not True or
                any(type(window.get(k)) is not int for k in ("start", "end")) or
                not 0 < window["start"] <= window["end"]):
            self.close()
            raise ValueError("trade windows require schema /2 and positive inclusive integer UTC bounds")
        for r in self.db.execute("SELECT body,sha256 FROM attempts WHERE accepted=1"):
            if hashlib.sha256(r[0]).hexdigest() != r[1]:
                self.close()
                raise SourceError("archived response digest mismatch")

    def close(self):
        self.db.close()
        self.lock.close()

    def run(self, page_cap=4):
        if type(page_cap) is not int or page_cap < 1:
            raise ValueError("page_cap must be a positive integer")
        for name, in self.db.execute("SELECT name FROM streams ORDER BY rowid").fetchall():
            for _ in range(page_cap):
                state = self.db.execute("SELECT * FROM streams WHERE name=?", (name,)).fetchone()
                if state["complete"]:
                    break
                if self.db.execute("SELECT count(*) FROM attempts").fetchone()[0] >= self.config["attempt_budget"]:
                    return self.manifest()
                if shutil.disk_usage(self.path).free < 13_500_000_000 + MAX_BODY:
                    raise OSError("disk floor: capture paused before request")
                delay = state["retry_at"] - self.clock()
                if delay > 0:
                    break  # caller can resume later; never shorten Retry-After
                self.sleep(0.25)
                url = state["url"]
                if state["cursor"] is not None:
                    key = "after_cursor" if state["shape"] == "keyset" else "cursor"
                    url += ("&" if "?" in url else "?") + urllib.parse.urlencode({key: state["cursor"]})
                with self.db:
                    attempt = self.db.execute("INSERT INTO attempts(stream,url,cursor,requested_utc) VALUES(?,?,?,?)",
                                              (name, url, state["cursor"], now())).lastrowid
                status, headers, raw, first_received = None, {}, b"", None
                error, following, row_count = None, None, None
                try:
                    request = urllib.request.Request(url, headers={"User-Agent": "phi-readonly-capture/1", "Accept": "application/json"})
                    try:
                        response = self.opener(request, timeout=30)
                    except urllib.error.HTTPError as exc:
                        response = exc
                    with response:
                        first_received = now()
                        status = response.status
                        headers = {k: response.headers[k] for k in ("Date", "Retry-After", "Content-Type") if k in response.headers}
                        raw = response.read(MAX_BODY + 1)
                    if len(raw) > MAX_BODY:
                        raise SourceError("response exceeds capture body limit; not accepted")
                    if status != 200:
                        raise SourceError(f"HTTP {status}", status)
                    payload = json.loads(raw)
                    validate_snapshot(payload, url)
                    if self.config.get("trade_window") and urllib.parse.urlsplit(url).path == "/v2/trades":
                        for row in payload["data"]:
                            trade_observation(row, {})
                            if not all(row.get(k) is not None for k in ("token_id", "proxy_wallet", "side", "price", "size")):
                                raise SourceError("trade missing economic fields")
                    if state["shape"] in {"paged", "keyset"}:
                        envelope = payload
                        if state["shape"] == "keyset":
                            envelope = {"data": payload["markets"], "pagination": {
                                "has_more": payload["next_cursor"] is not None, "next_cursor": payload["next_cursor"]}}
                        rows, following = cursor_page(envelope, name)
                        row_count = len(rows)
                        if following is not None and (following == state["cursor"] or self.db.execute(
                                "SELECT 1 FROM attempts WHERE stream=? AND cursor=? AND accepted=1", (name, following)).fetchone()):
                            raise SourceError("repeated cursor")
                    elif not ({"object": isinstance(payload, dict), "array": isinstance(payload, list),
                               "data_array": isinstance(payload, dict) and isinstance(payload.get("data"), list),
                               "integer": type(payload) is int}[state["shape"]]):
                        raise SourceError("unexpected snapshot shape")
                    else:
                        row_count = len(payload if state["shape"] == "array" else payload["data"]) if state["shape"] in {"array", "data_array"} else 1
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                with self.db:
                    self.db.execute("UPDATE attempts SET first_received_utc=?,received_utc=?,status=?,headers=?,body=?,sha256=?,accepted=?,error=?,row_count=? WHERE id=?",
                                    (first_received, now(), status, json.dumps(headers), raw, hashlib.sha256(raw).hexdigest(), int(error is None), error, row_count, attempt))
                    if error is None:
                        self.db.execute("UPDATE streams SET cursor=?,complete=?,retry_at=0 WHERE name=?", (following, int(following is None), name))
                    elif status in RETRY or status is None:
                        retry_at = self.clock() + 2 ** min(6, self.db.execute("SELECT count(*) FROM attempts WHERE stream=? AND accepted=0", (name,)).fetchone()[0])
                        value = headers.get("Retry-After")
                        if value:
                            try:
                                retry_at = max(retry_at, self.clock() + float(value))
                            except ValueError:
                                try:
                                    retry_at = max(retry_at, parsedate_to_datetime(value).timestamp())
                                except (TypeError, ValueError, OverflowError):
                                    pass  # malformed header retains bounded exponential backoff
                        self.db.execute("UPDATE streams SET retry_at=? WHERE name=?", (retry_at, name))
                if error:
                    break
        return self.manifest()

    def manifest(self):
        sources = [dict(r) for r in self.db.execute("SELECT id,stream,url,cursor,requested_utc,first_received_utc,received_utc,status,sha256,accepted,error,row_count FROM attempts ORDER BY id")]
        streams = [dict(r) for r in self.db.execute("SELECT * FROM streams ORDER BY rowid")]
        for stream in streams:
            reads = [r for r in sources if r["stream"] == stream["name"]]
            stream["counts"] = {"requested": len(reads), "received": sum(r["status"] is not None for r in reads),
                                "accepted": sum(r["accepted"] for r in reads),
                                "empty": sum(bool(r["accepted"]) and r["row_count"] == 0 for r in reads),
                                "errors": sum(r["error"] is not None for r in reads),
                                "interrupted": sum(r["received_utc"] is None for r in reads),
                                "http_429": sum(r["status"] == 429 for r in reads)}
            stamps = []
            for raw, in self.db.execute("SELECT body FROM attempts WHERE stream=? AND accepted=1", (stream["name"],)):
                payload = json.loads(raw)
                rows = payload.get("data", []) if isinstance(payload, dict) else []
                if isinstance(rows, list):
                    stamps.extend(r["timestamp"] for r in rows if isinstance(r, dict) and type(r.get("timestamp")) is int)
            stream["observed_event_seconds"] = {"min": min(stamps, default=None), "max": max(stamps, default=None)}
            stream["reason"] = ("documented_cursor_exhaustion" if stream["complete"] and stream["shape"] in {"paged", "keyset"} else
                                "snapshot_received" if stream["complete"] else
                                reads[-1]["error"] if reads and reads[-1]["error"] else
                                "interrupted" if reads and reads[-1]["received_utc"] is None else
                                "attempt_budget" if len(sources) >= self.config["attempt_budget"] else
                                "retry_after" if stream["retry_at"] > self.clock() else "page_cap_or_not_started")
            if self.config.get("trade_window") and urllib.parse.urlsplit(stream["url"]).path == "/v2/trades":
                observations = list(self.trade_rows(stream["name"]))
                window = self.config["trade_window"]
                stream["trade_coverage"] = {
                    "window": window, "query": urllib.parse.parse_qs(urllib.parse.urlsplit(stream["url"]).query),
                    "proof": "documented_cursor_exhaustion" if stream["complete"] else None,
                    "order_guarantee": "unestablished; no early timestamp/transaction stop",
                    "raw_occurrences": len(observations),
                    "in_window_occurrences": sum(r["_observation"]["in_window"] for r in observations),
                    "fingerprint_groups": len({r["_observation"]["fingerprint"] for r in observations}),
                    "scope": "API filtered stream at collection time, not all on-chain transactions",
                    "finality": "not guaranteed; later publication requires a new head traversal",
                    "retention": "user: default 3 years or start=1 full; condition/event: 3 years; bare: current and prior month",
                }
        return {"schema_version": self.config.get("schema_version", SCHEMA), **self.config, "collected_utc": now(),
                "config_sha256": hashlib.sha256(json.dumps(self.config, sort_keys=True).encode()).hexdigest(),
                "status": "REQUESTED_READS_COMPLETE" if all(s["complete"] for s in streams) else "PARTIAL",
                "attempts": len(sources), "source_manifest": sources, "coverage": streams,
                "limits": ["HTTP snapshots only; no continuous book deltas or passive queue", "No on-chain reconciliation or prospective outcome test"]}

    def trade_rows(self, stream=None):
        """Derived occurrences; immutable response bytes remain the authority."""
        window = self.config["trade_window"]
        for r in self.db.execute("SELECT * FROM attempts WHERE accepted=1 ORDER BY id"):
            if urllib.parse.urlsplit(r["url"]).path != "/v2/trades" or (stream and r["stream"] != stream):
                continue
            for ordinal, row in enumerate(json.loads(r["body"])["data"]):
                yield trade_observation(row, {
                    "run_id": self.config["run_id"], "attempt_id": r["id"], "stream": r["stream"],
                    "row_ordinal": ordinal, "cursor": r["cursor"], "response_sha256": r["sha256"],
                    "first_received_utc": r["first_received_utc"], "received_utc": r["received_utc"],
                    "in_window": window["start"] <= row["timestamp"] <= window["end"],
                })


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--page-cap", type=int, default=4)
    a = p.parse_args()
    config = json.loads(a.config.read_text())
    root = Path(__file__).resolve().parents[2]
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if config["code_sha"] != sha:
        p.error("config code_sha does not match the current checkout")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "monitoring", "phi_forensics"], cwd=root, text=True)
    if dirty:
        p.error("commit collector code and fixtures before recording code_sha")
    capture = Capture(a.out, config)
    try:
        result = capture.run(a.page_cap)
        tmp = a.out / "manifest.json.tmp"
        tmp.write_text(json.dumps(result, indent=2) + "\n")
        os.replace(tmp, a.out / "manifest.json")
        if config.get("trade_window"):
            temporary = a.out / "trade-observations.jsonl.tmp"
            with temporary.open("w") as handle:
                for row in capture.trade_rows():
                    handle.write(json.dumps(row, sort_keys=True) + "\n")
            os.replace(temporary, a.out / "trade-observations.jsonl")
        print(json.dumps({k: result[k] for k in ("run_id", "status", "attempts")}))
        return 0 if result["status"] == "REQUESTED_READS_COMPLETE" else 2
    finally:
        capture.close()


if __name__ == "__main__":
    raise SystemExit(main())
