"""Development only: compare a P&L method with the on-chain ground truth on DEV accounts. Never reads a TEST row."""
import collections
import csv
import gzip
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from phi_forensics import ledger  # noqa: E402

truth = collections.defaultdict(dict)
for r in csv.DictReader(gzip.open(STUDY / "data" / "dev" / "wallet_position_summary.dev.csv.gz", "rt")):
    truth[r["account"]][r["market"]] = r
accounts = sorted(truth)
stats = collections.Counter()
worst, by_flag = [], collections.Counter()
for account in accounts:
    path = STUDY / "data" / "api_rows" / f"{account}.json.gz"
    if not path.exists():
        stats["accounts_without_api_rows_yet"] += 1
        continue
    api = json.load(gzip.open(path))
    assert api["split"] == "DEV"
    prices = {}
    for market, t in truth[account].items():
        if t["status"] == "RESOLVED" and "/" in t["payout"]:
            vec = [Fraction(x) for x in t["payout"].split("/")]
            total = sum(vec)
            prices[market] = {"prices": {i: v / total for i, v in enumerate(vec)}, "source": "RESOLUTION_PAYOUT"}
    chain = None
    if "--chain" in sys.argv:
        dpath = STUDY / "data" / "chain_deltas" / f"{account}.json.gz"
        if not dpath.exists():
            stats["accounts_without_chain_deltas_yet"] += 1
            continue
        chain = {tx: {"cash": d[0], "tokens": d[1]} for tx, d in json.load(gzip.open(dpath))["deltas"].items()}
    built = ledger.build(api["activity"]["rows"], prices, chain=chain)
    if built["chain"]:
        for k, v in built["chain"].items():
            if isinstance(v, int):
                stats["chain:" + k] += v
    mine = {m["condition_id"]: m for m in built["markets"]}
    stats["accounts"] += 1
    stats["unknown_rows"] += sum(built["unknown_row_types"].values())
    for market, t in truth[account].items():
        if t["status"] != "RESOLVED":
            stats["truth_not_resolved"] += 1
            continue
        stats["resolved_markets"] += 1
        m = mine.get(market)
        if m is None:
            stats["missing_in_api_ledger"] += 1
            continue
        if m["net"] is None:
            stats["not_valued"] += 1
            continue
        diff = abs(Fraction(m["net"]) - Fraction(t["net_position_pnl"]))
        if diff <= Fraction(1, 100):
            stats["within_one_cent"] += 1
        else:
            stats["off"] += 1
            for f in (t["flags"].split("|") if t["flags"] else ["no_flag"]):
                by_flag[f.split(":")[0]] += 1
            for f in m["flags"] or []:
                by_flag["api:" + f] += 1
            worst.append((float(diff), account[:10], market[:12], m["net"], t["net_position_pnl"], t["flags"], m["flags"], m["rows"]))
    stats["api_markets_not_in_truth"] += len(set(mine) - set(truth[account]))
print(dict(stats))
print("off by flag:", dict(by_flag))
for w in sorted(worst, reverse=True)[:12]:
    print(w)
