"""Trade pagination and the Polygon receipt queue.

The public feed has no documented execution identifier or total ordering
contract. Coverage requires cursor exhaustion, not a transaction high-water
match. Every occurrence is preserved; fingerprints are comparison groups,
never proof of a unique execution. See docs/trade-continuity-20261216.md.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

if __package__ == "livecollect":  # running from monitoring/
    from phi_monitor.net import SourceError, cursor_page
else:
    from ..phi_monitor.net import SourceError, cursor_page

TRADE_URL = "https://data-api.polymarket.com/v2/trades?condition={condition}"
POLYGON = "https://polygon-bor-rpc.publicnode.com"
TRADE_INTERVAL = 0.25
POLYGON_INTERVAL = 0.5
POLL_SECONDS = 90
PAGE_CAP = 4
TOPICS = {
    "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee": "v2_order_filled",
    "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6": "v1_order_filled",
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef": "erc20_transfer",
}


class Pace:
    """Minimum spacing between calls, plus a one-shot delay after a 429."""

    def __init__(self, interval: float):
        self.interval = interval
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            delay = self._next - time.time()
            if delay > 0:
                time.sleep(delay)
            self._next = time.time() + self.interval

    def delay(self, seconds: float) -> None:
        with self._lock:
            self._next = max(self._next, time.time() + seconds)


def fetch_json(url: str, pace: Pace, data: bytes | None = None, opener=None, attempts: int = 4):
    opener = opener or urllib.request.urlopen
    headers = {"User-Agent": "research-client/1.0", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    last = None
    for attempt in range(attempts):
        pace.wait()
        request = urllib.request.Request(url, data=data, headers=headers)
        try:
            with opener(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 503) and attempt + 1 < attempts:
                raw = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    delay = float(raw) if raw else float(2 ** attempt)
                except (TypeError, ValueError):
                    delay = float(2 ** attempt)
                pace.delay(min(max(delay, 1.0), 30.0))
                continue
            raise
    if last:
        raise last
    raise RuntimeError(url)


def parse_trade_page(payload: dict) -> dict:
    data, cursor = cursor_page(payload, "trades")
    return {"data": data, "has_more": cursor is not None, "next_cursor": cursor}


def trade_fetcher(condition: str, pace: Pace, opener=None):
    quoted = urllib.parse.quote(condition, safe="")

    def fetch(cursor):
        url = TRADE_URL.format(condition=quoted) + "&limit=1000"
        if cursor:
            url += "&cursor=" + urllib.parse.quote(str(cursor), safe="")
        return parse_trade_page(fetch_json(url, pace, opener=opener))

    return fetch


def trade_key(row: dict) -> str:
    """Economic-row fingerprint, NOT an execution id; equal rows remain ambiguous."""
    fields = {
        "tx": row.get("transaction_hash", row.get("tx")),
        "wallet": row.get("proxy_wallet", row.get("wallet")),
        "asset": row.get("token_id", row.get("asset_id")),
        "condition": row.get("condition_id", row.get("condition")),
        "timestamp": row.get("timestamp", row.get("t")),
        **{k: row.get(k) for k in ("side", "price", "size", "outcome_index")},
    }
    return hashlib.sha256(json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def trade_observation(row: dict, source: dict) -> dict:
    """Retain multiplicity and an address back into a captured response."""
    stamp = row.get("timestamp", row.get("t"))
    tx = row.get("transaction_hash", row.get("tx"))
    if type(stamp) is not int or not isinstance(tx, str) or not tx.strip():
        raise SourceError("trade needs an integer timestamp and a transaction hash")
    return {**row, "_observation": {
        **source, "fingerprint": trade_key(row),
        "identity_status": "execution_id_unavailable; equal rows may be multiple fills or repeated delivery",
    }}


def walk_trades(fetch_page, mark: dict | None, seen, floor: float | None,
                page_cap: int = PAGE_CAP, *, ceiling: float | None = None, on_page=None) -> dict:
    """Exhaust the supplied API stream, locally retaining the inclusive window.

    `seen` is retained for caller compatibility but cannot suppress ambiguous
    fills. Old timestamp/transaction marks never terminate a scan. A completed
    scan starts again at the head on the next poll, allowing late arrivals.
    No finite overlap can certify that the indexer will never publish late data.
    """
    if type(page_cap) is not int or page_cap < 1:
        raise ValueError("page_cap must be positive")
    if floor is not None and ceiling is not None and floor > ceiling:
        raise ValueError("window start exceeds end")
    prior = dict(mark or {})
    if prior.get("schema_version") != "trade-walk/2":
        if prior.get("cursor"):
            raise SourceError("legacy cursor requires a new versioned run")
        prior = {}
    if prior.get("cursor") and prior.get("window") != [floor, ceiling]:
        raise SourceError("resume window changed")
    mark = {**prior, "schema_version": "trade-walk/2", "window": [floor, ceiling]}
    cursor = mark.get("cursor")
    if cursor is None:
        mark.update(scan_id=uuid.uuid4().hex, visited=[], newest=None)
    pages, rows, visited = 0, [], set(mark["visited"])
    complete, error = False, None
    while pages < page_cap:
        pages += 1
        try:
            if cursor in visited:
                raise SourceError("repeated trades cursor")
            payload = fetch_page(cursor)
            if on_page:
                on_page({"scan_id": mark["scan_id"], "cursor": cursor, "payload": payload})
            data, following = cursor_page({"data": payload.get("data"), "pagination": payload}, "trades")
            if following is not None and (following == cursor or following in visited):
                raise SourceError("repeated trades cursor")
            page_sha = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
            observations = [trade_observation(row, {"scan_id": mark["scan_id"], "cursor": cursor,
                                                    "row_ordinal": ordinal, "page_sha256": page_sha})
                            for ordinal, row in enumerate(data)]
        except (SourceError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            error = f"{type(exc).__name__}: {exc}"
            break
        for observation in observations:
            stamp = observation.get("timestamp", observation.get("t"))
            mark["newest"] = max(mark["newest"] or stamp, stamp)
            if (floor is None or stamp >= floor) and (ceiling is None or stamp <= ceiling):
                rows.append(observation)
        visited.add(cursor)
        cursor = following
        if cursor is None:
            complete = True
            break
    mark.update(cursor=cursor, visited=list(visited))
    if complete:
        mark["t"] = mark["newest"]
    return {"rows": rows, "complete": complete, "pages": pages, "mark": mark,
            "reason": "documented_cursor_exhaustion" if complete else error or "page_cap; order_not_guaranteed",
            "error": error,
            "window": {"start": floor, "end": ceiling, "inclusive": True},
            "scope": "API rows matching request filters, as served during this traversal; not all on-chain fills"}


def coverage_row(condition: str, result: dict, now: float, error: str | None = None) -> dict:
    row = {
        "t": now,
        "condition": condition,
        "complete": bool(result.get("complete")) and error is None,
        "pages": result.get("pages", 0),
        "reason": error or result.get("reason"),
        "scope": result.get("scope"),
        "window": result.get("window"),
        "new_trades": len(result.get("rows") or []),
    }
    if error:
        row["error"] = error
    return row


def gap_row(condition: str, result: dict, now: float, floor: float | None) -> dict | None:
    """A page cap before the high-water mark. Absence of rows is not this gap."""
    if result.get("complete"):
        return None
    anchor = result["mark"].get("t")
    if anchor is None:
        anchor = floor
    behind = None if anchor is None else float(anchor) - now
    gap_s = None if anchor is None else max(0, int(now - float(anchor)))
    return {
        "t": now,
        "gap_s": gap_s,
        "mark_ahead_of_clock_s": round(behind, 3) if behind is not None and behind > 0 else None,   # a mark in the future is a clock error, not "no gap"
        "kind": "trade_page_cap",
        "condition": condition,
        "pages": result.get("pages", 0),
    }


class ReceiptQueue:
    """Tx hashes still needing a receipt. Done hashes and duplicates are refused."""

    def __init__(self, pending=(), done=()):
        self.done = set(done)
        self.pending = []
        self._pending = set()
        for tx_hash in pending:
            self.add(tx_hash)

    def add(self, tx_hash: str) -> bool:
        if not tx_hash or tx_hash in self.done or tx_hash in self._pending:
            return False
        self.pending.append(tx_hash)
        self._pending.add(tx_hash)
        return True

    def pop(self) -> str | None:
        while self.pending:
            tx_hash = self.pending.pop(0)
            self._pending.discard(tx_hash)
            if tx_hash in self.done:
                continue
            return tx_hash
        return None

    def ack(self, tx_hash: str) -> None:
        self.done.add(tx_hash)
        self._pending.discard(tx_hash)

    def requeue(self, tx_hash: str) -> None:
        self.add(tx_hash)


def receipt_families(tx_hash: str, pace: Pace, opener=None) -> list[str]:
    return load_receipt(tx_hash, pace, opener=opener)["families"]


CLOB_BOOKS = "https://clob.polymarket.com/books"
GAMMA_MARKET = "https://gamma-api.polymarket.com/markets?condition_ids={condition}"
BOOK_BATCH = 20


def fetch_no_tokens(specs: list[dict], pace: Pace, opener=None) -> list[dict]:
    """Yes comes from the markets file. No is read from Gamma when it is absent."""
    pairs = []
    for spec in specs:
        yes = spec.get("yes_token")
        no = spec.get("no_token")
        condition = spec.get("condition_id")
        if no:
            pairs.append({"condition_id": condition, "yes_token": yes, "no_token": no})
            continue
        if not condition:
            continue
        url = GAMMA_MARKET.format(condition=urllib.parse.quote(condition, safe=""))
        payload = fetch_json(url, pace, opener=opener)
        row = payload[0] if isinstance(payload, list) and payload else {}
        outcomes = row.get("outcomes") or []
        tokens = row.get("clobTokenIds") or []
        if isinstance(outcomes, str):
            outcomes = json.loads(outcomes)
        if isinstance(tokens, str):
            tokens = json.loads(tokens)
        found = {str(name): str(token) for name, token in zip(outcomes, tokens)}
        pairs.append({
            "condition_id": condition,
            "yes_token": found.get("Yes") or yes,
            "no_token": found.get("No"),
        })
    return pairs


def fetch_official_books(token_ids: list[str], pace: Pace, opener=None) -> list[dict]:
    """POST /books is documented at 500 requests / 10 s. One batch is enough for 40 tokens."""
    books = []
    for start in range(0, len(token_ids), BOOK_BATCH):
        chunk = token_ids[start:start + BOOK_BATCH]
        body = json.dumps([{"token_id": token} for token in chunk]).encode()
        payload = fetch_json(CLOB_BOOKS, pace, data=body, opener=opener)
        if isinstance(payload, dict):
            payload = [payload]
        for item in payload or []:
            if isinstance(item, dict):
                item["event_type"] = item.get("event_type") or "book"
                books.append(item)
    return books


def load_receipt(tx_hash: str, pace: Pace, opener=None) -> dict:
    from .decode import decode_logs
    body = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "eth_getTransactionReceipt", "params": [tx_hash],
    }).encode()
    payload = fetch_json(POLYGON, pace, data=body, opener=opener)
    result = payload.get("result") if isinstance(payload, dict) else None
    if not isinstance(result, dict) or "error" in payload or not isinstance(result.get("logs"), list):
        raise SourceError("RPC did not supply a receipt; absence is not an empty receipt")
    logs = result["logs"]
    return decode_logs(logs)
