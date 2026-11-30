"""Read-only quality and between-run price audit for collector SQLite data."""
import argparse
import json
import math
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime


PRICE_FIELDS = ("outcomePrices", "bestBid", "bestAsk", "lastTradePrice", "spread", "liquidity", "liquidityNum")


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def numeric_price(market):
    raw = market.get("outcomePrices")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return None
    if not isinstance(raw, list) or not raw:
        return None
    try:
        values = [float(x) for x in raw]
    except (ValueError, TypeError):
        return None
    return values if all(math.isfinite(x) and 0 <= x <= 1 for x in values) else None


def audit(path):
    con = sqlite3.connect("file:" + str(path) + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    runs = [dict(r) for r in con.execute("select * from runs order by run_id")]
    observations = con.execute("select * from observations order by seq").fetchall()
    chain = {"ok": True, "checked": 0, "broken_seq": None}
    previous = "0" * 64
    for row in observations:
        from collector import hashlib_observation
        expected = hashlib_observation(previous, row["received_utc"], row["kind"], row["market_id"], row["event_id"], row["payload_json"])
        if row["prev_sha256"] != previous or row["sha256"] != expected:
            chain = {"ok": False, "checked": chain["checked"], "broken_seq": row["seq"]}
            break
        previous = expected
        chain["checked"] += 1
    by_market = defaultdict(list)
    missing = Counter()
    payload_mismatch = []
    for row in con.execute("select * from observations where kind='market' order by seq"):
        market = json.loads(row["payload_json"])
        by_market[row["market_id"]].append((row, market))
        for field in PRICE_FIELDS:
            if market.get(field) is None:
                missing[field] += 1
        if str(market.get("id")) != row["market_id"]:
            payload_mismatch.append(row["seq"])
        ev = market.get("events")
        expected_event = str(ev[0]["id"]) if isinstance(ev, list) and ev and isinstance(ev[0], dict) and ev[0].get("id") is not None else None
        if expected_event != row["event_id"]:
            payload_mismatch.append(row["seq"])
    pair_deltas = []
    identity_issues = []
    projection_mismatches = []
    for mid, samples in by_market.items():
        if len(samples) > len(runs):
            identity_issues.append({"market_id": mid, "observations": len(samples), "runs": len(runs)})
        event_ids = {row["event_id"] for row, _ in samples}
        if len(event_ids) > 1:
            identity_issues.append({"market_id": mid, "event_ids": sorted(str(x) for x in event_ids)})
        if len(samples) < 2:
            continue
        (ra, a), (rb, b) = samples[-2:]
        pa, pb = numeric_price(a), numeric_price(b)
        delta = None
        if pa is not None and pb is not None and len(pa) == len(pb):
            delta = [round(y-x, 8) for x, y in zip(pa, pb)]
        pair_deltas.append({"market_id": mid, "event_id": ra["event_id"], "from_utc": ra["received_utc"],
                            "to_utc": rb["received_utc"], "outcome_prices_before": pa,
                            "outcome_prices_after": pb, "delta": delta,
                            "liquidity_before": a.get("liquidityNum", a.get("liquidity")),
                            "liquidity_after": b.get("liquidityNum", b.get("liquidity")),
                            "volume_before": a.get("volumeNum"), "volume_after": b.get("volumeNum")})
    for row in con.execute("select * from markets"):
        latest = con.execute("select payload_json from observations where kind='market' and market_id=? order by seq desc limit 1", (row["market_id"],)).fetchone()
        raw = json.dumps(json.loads(row["raw_json"]), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        import hashlib
        if not latest or raw != latest[0] or hashlib.sha256(raw.encode()).hexdigest() != row["raw_sha256"]:
            projection_mismatches.append(row["market_id"])
    gaps = []
    for prior, current in zip(runs, runs[1:]):
        gaps.append({"from_run": prior["run_id"], "to_run": current["run_id"],
                     "seconds_between_run_starts": round((utc(current["started_utc"])-utc(prior["started_utc"])).total_seconds(), 3)})
    prices = [p for r in pair_deltas if (p := r["delta"]) is not None]
    within_run = 0
    for market_rows in by_market.values():
        seen = set()
        for row, _ in market_rows:
            run_id = next((r["run_id"] for r in runs if r["started_utc"] <= row["received_utc"] <= (r["ended_utc"] or "9999")), None)
            key = (run_id, row["market_id"])
            if key in seen:
                within_run += 1
            seen.add(key)
    output = {"runs": runs, "markets": len(by_market), "market_observations": sum(map(len, by_market.values())),
              "observation_count": len(observations), "duplicate_observations_within_same_run": within_run,
              "repeated_market_ids": sum(len(x) > 1 for x in by_market.values()),
              "identity_issues": identity_issues, "payload_id_or_event_mismatches": payload_mismatch,
              "projection_mismatches": projection_mismatches,
              "missing_field_counts": dict(missing), "snapshot_pairs": len(pair_deltas),
              "price_comparable_pairs": len(prices),
              "price_delta_abs_mean_by_outcome": [round(sum(abs(x[i]) for x in prices)/len(prices), 8) for i in range(len(prices[0]))] if prices else None,
              "price_changed_pairs": sum(any(x != 0 for x in d) for d in prices),
              "liquidity_changed_pairs": sum(x["liquidity_before"] != x["liquidity_after"] for x in pair_deltas),
              "volume_changed_pairs": sum(x["volume_before"] != x["volume_after"] for x in pair_deltas),
              "run_gaps": gaps, "integrity": chain, "sample_price_deltas": [x for x in pair_deltas if x["delta"] is not None][:10]}
    con.close()
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="prospective_collector/observations.sqlite")
    a = p.parse_args()
    print(json.dumps(audit(a.db), indent=2))
