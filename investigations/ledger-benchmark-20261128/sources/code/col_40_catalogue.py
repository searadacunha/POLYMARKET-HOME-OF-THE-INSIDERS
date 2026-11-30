"""Collect, for every cohort account, the public catalogue records the P&L methods need: the market record of every
condition the account has an activity row in (state, payout vector, neg-risk event), and the market of every outcome
token moved by a transaction the API lists as a conversion or does not list at all. Inputs only: no truth table is
read, nothing is compared. The catalogue is read as it stands on the day of the collection.

usage: col_40_catalogue.py REPO API_ROWS_DIR CHAIN_DELTAS_DIR OUT_DIR [--workers 3]
"""
import gzip
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

repo, api_dir, chain_dir, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
sys.path.insert(0, str(repo))
from phi_forensics import sources  # noqa: E402

HASH = re.compile(r"0x[0-9a-f]{64}")
KEEP = ("conditionId", "closed", "umaResolutionStatus", "outcomePrices", "outcomes", "clobTokenIds", "negRiskMarketID", "negRisk", "question",
        "closedTime", "endDate")
out.mkdir(parents=True, exist_ok=True)


def paced(fetch, gap=0.15):
    def inner(url):
        time.sleep(gap)
        return fetch(url)
    return inner


def top_up(target):
    """Add to a file written by the first version of this script the markets of its tokens that it did not ask."""
    record = json.load(gzip.open(target))
    extra = sorted({h["condition_id"] for h in record["tokens"].values() if HASH.fullmatch(h["condition_id"])} - set(record["markets"])
                   - set(record.get("token_markets_not_in_catalogue", [])))
    if not extra:
        return "cached"
    s = sources.Sources(fetch=paced(sources.net.fetch))
    try:
        found = {c: {k: r.get(k) for k in KEEP} for c, r in s.markets(extra).items()}
    except sources.SourceError as err:
        with open(out / "errors.jsonl", "a") as f:
            f.write(json.dumps({"account": record["account"], "error": str(err)[:200]}) + "\n")
        return "error"
    record["markets"].update(found)
    record["token_markets_not_in_catalogue"] = sorted(set(extra) - set(found))
    record["conditions_asked"] += len(extra)
    record["requests"] += len(s.requests)
    with gzip.open(target, "wt") as f:
        json.dump(record, f, separators=(",", ":"), sort_keys=True)
    return "topped up"


def one(path):
    api = json.load(gzip.open(path))
    target = out / f"{api['account']}.json.gz"
    if target.exists():
        return top_up(target)
    rows = api["activity"]["rows"]
    conditions = sorted({(r.get("condition_id") or "").lower() for r in rows} & {c for c in {(r.get("condition_id") or "").lower() for r in rows} if HASH.fullmatch(c)})
    deltas = json.load(gzip.open(chain_dir / f"{api['account']}.json.gz"))["deltas"]
    listed = {r["transaction_hash"].lower() for r in rows if r.get("transaction_hash")}
    conversions = {r["transaction_hash"].lower() for r in rows if r.get("type") == "CONVERSION" and r.get("transaction_hash")}
    tokens = sorted({t for tx, (cash, moved) in deltas.items() if tx in conversions or tx not in listed for t, q in moved.items() if q})
    s = sources.Sources(fetch=paced(sources.net.fetch))
    try:
        homes = s.markets_by_tokens(tokens) if tokens else {}
        # a token moved by a conversion or by an unlisted transaction can belong to a market the account has no row in
        conditions = sorted(set(conditions) | {h["condition_id"] for h in homes.values() if HASH.fullmatch(h["condition_id"])})
        markets = {c: {k: record.get(k) for k in KEEP} for c, record in s.markets(conditions).items()} if conditions else {}
    except sources.SourceError as err:
        with open(out / "errors.jsonl", "a") as f:
            f.write(json.dumps({"account": api["account"], "error": str(err)[:200]}) + "\n")
        return "error"
    record = {"account": api["account"], "split": api["split"], "read_utc": sources.utc(time.time()), "conditions_asked": len(conditions),
              "markets": markets, "tokens_asked": len(tokens), "tokens": homes, "requests": len(s.requests)}
    with gzip.open(target, "wt") as f:
        json.dump(record, f, separators=(",", ":"), sort_keys=True)
    return "ok"


counts = {}
with ThreadPoolExecutor(max_workers=workers) as pool:
    for status in pool.map(one, sorted(api_dir.glob("0x*.json.gz"))):
        counts[status] = counts.get(status, 0) + 1
print(json.dumps(counts))
sys.exit(1 if counts.get("error") else 0)
