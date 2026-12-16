"""Rebuild all historical imbalance cells. No network, writes or order submission."""
import gzip
import hashlib
import itertools
import json
import math
from array import array
from bisect import bisect_left, bisect_right
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2] / "edge_research"
HASHES = {
    "data/quotes.jsonl.gz": "2205775c35cd794c812b7c246c015698499d21ebf73b26ee43051211a637872c",
    "data/books.jsonl.gz": "8ae6e2ce444f95bfbb2f3b4fe839494730873165d446b2fc86578266baf98909",
    "data/markets.json": "9e49c7ba28ce049860b89d736d33af925fb009869baf79bf5c6be76128ed20be",
    "derived/results.json": "57b3f2434f6f05fbb34cea9f6c91484dfe7d452ae57e3d8e27f7f98e93d9c170",
}
START = 1794614400
SPLITS = [("TRAIN", START, START + 86400), ("VALIDATION", START + 86400, START + 172800),
          ("TEST", START + 172800, START + 219600)]
COSTS = {"optimistic": (0, 0), "politics": (.04, .001), "stress": (.07, .002)}


def depth(frame, side):
    sizes = defaultdict(float)
    for r in frame[side]:
        price, size = float(r["price"]), float(r["size"])
        if not (0 <= price <= 1 and math.isfinite(size) and size >= 0):
            raise ValueError("invalid level")
        if size:
            sizes[price] += size
    return sum(sizes[p] for p in sorted(sizes, reverse=side == "bids")[:3])


def signals():
    tokens = {x["yes_token"] for x in json.loads((ROOT / "data/markets.json").read_bytes())}
    quotes = {a: (array("d"), array("d"), array("d")) for a in tokens}
    frames = {a: ([], []) for a in tokens}
    with gzip.open(ROOT / "data/quotes.jsonl.gz") as f:
        for line in f:
            a, t, bid, ask, _, _ = json.loads(line)
            if a in tokens:
                ts, bids, asks = quotes[a]
                if (ts and t < ts[-1]) or not 0 <= bid <= ask <= 1:
                    raise ValueError("unordered or invalid quote")
                ts.append(t)
                bids.append(bid)
                asks.append(ask)
    with gzip.open(ROOT / "data/books.jsonl.gz") as f:
        for line in f:
            r = json.loads(line)
            if r["asset_id"] in tokens:
                stamps, flags = frames[r["asset_id"]]
                if stamps and r["received"] < stamps[-1]:
                    raise ValueError("unordered book")
                stamps.append(r["received"])
                b, a = depth(r, "bids"), depth(r, "asks")
                flags.append(b + a > 0 and b / (b + a) >= .8)
    rows = []
    for token in sorted(tokens):
        ts, bid, ask = quotes[token]
        books, flags = frames[token]
        for t in range(START, SPLITS[-1][2], 60):
            i, j = bisect_right(ts, t) - 1, bisect_right(ts, t - 300) - 1
            if min(i, j) < 0 or t - ts[i] > 5 or t - 300 - ts[j] > 5:
                continue
            mid = (bid[i] + ask[i]) / 2
            if not .02 <= mid <= .98:
                continue
            k = bisect_right(books, t) - 1
            selected = k >= 0 and t - books[k] <= 5 and flags[k]
            control = abs(mid - (bid[j] + ask[j]) / 2) < .001
            if selected or control:
                rows.append(((token, int(mid * 10), t // 3600), t, selected, control))
    return quotes, rows


def fill(q, t, h, lag, end, rate, slip):
    ts, bids, asks = q
    i = bisect_left(ts, t + lag)
    if i == len(ts) or ts[i] > t + lag + 5:
        return None
    target = ts[i] + h
    j = bisect_left(ts, target)
    if j == len(ts) or ts[j] >= end or ts[j] > target + 5:
        return None
    a, b = asks[i], bids[j]
    return ts[j], b - rate*b*(1-b) - slip - (a + rate*a*(1-a) + slip)


def compare(treated, controls):
    # Each entry is (decision, exit, net, selected). Controls already share
    # the token, price decile, split, horizon, lag, cost and UTC hour.
    t, _, value, _ = treated
    clean = [c for c in controls if not c[3] and c[0] != t]
    prior = [c for c in clean if c[1] < t]
    def delta(pool):
        return value - mean(c[2] for c in pool) if len(pool) >= 5 else None
    return {"decision": t, "controls": len(controls), "self": any(c[0] == t for c in controls),
            "disjoint": len(clean), "known": len(prior),
            "original_gap": delta(controls), "disjoint_gap": delta(clean), "prior_gap": delta(prior)}


def check(x, y):
    if x != y and (x is None or y is None or not math.isclose(x, y, abs_tol=1e-12)):
        raise ValueError(f"baseline mismatch {x} vs {y}")


def run():
    for path, digest in HASHES.items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"changed input {path}")
    baseline = {(x["split"], x["horizon_s"], x["latency_s"], x["cost"]): x
                for x in json.loads((ROOT / "derived/results.json").read_bytes())["cells"]
                if x["signal"] == "imbalance"}
    quotes, rows = signals()
    results = []
    for (name, lo, hi), h, lag, cost in itertools.product(SPLITS, (60, 300, 3600, 21600, 86400), (1, 5, 30), COSTS):
        ref = baseline[name, h, lag, cost]
        controls = defaultdict(list)
        selected = []
        n = 0
        for key, t, signal, control in rows:
            if not lo <= t < hi:
                continue
            n += signal
            outcome = fill(quotes[key[0]], t, h, lag, hi, *COSTS[cost])
            if outcome is None:
                continue
            row = (t, *outcome, signal)
            if control:
                controls[key].append(row)
            if signal:
                selected.append((key, row))
        checked = [compare(r, controls[key]) for key, r in selected]
        old = [x["original_gap"] for x in checked if x["original_gap"] is not None]
        check(n, ref["signals"])
        check(len(selected), ref["n"])
        check(mean(r[2] for _, r in selected) if selected else None, ref["net_per_share"])
        check(len(old), ref["matched_n"])
        check(mean(old) if old else None, ref["matched_difference"])
        results.append({"split": name, "horizon": h, "latency": lag, "cost": cost, "rows": checked})
    return {"cells": len(results), "decisions": sum(r[2] for r in rows),
            "also_control": sum(r[2] and r[3] for r in rows), "results": results}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
