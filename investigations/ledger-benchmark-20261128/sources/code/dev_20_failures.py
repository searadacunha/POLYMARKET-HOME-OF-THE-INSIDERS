"""Development only: every DEV market where a P&L mode misses the on-chain truth by more than one cent, with the
quantities needed to say why. Never reads a TEST row. Writes derived/dev_failures_<mode>.jsonl and prints a summary.

usage: dev_20_failures.py REPO api|chain
"""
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

mode = sys.argv[2]
truth = collections.defaultdict(dict)
for r in csv.DictReader(gzip.open(STUDY / "data" / "dev" / "wallet_position_summary.dev.csv.gz", "rt")):
    truth[r["account"]][r["market"]] = r
out = open(STUDY / "derived" / f"dev_failures_{mode}.jsonl", "w")
stats = collections.Counter()
for account in sorted(truth):
    api = json.load(gzip.open(STUDY / "data" / "api_rows" / f"{account}.json.gz"))
    assert api["split"] == "DEV"
    prices = {}
    for market, t in truth[account].items():
        if t["status"] == "RESOLVED" and "/" in t["payout"]:
            vec = [Fraction(x) for x in t["payout"].split("/")]
            prices[market] = {"prices": {i: v / sum(vec) for i, v in enumerate(vec)}, "source": "RESOLUTION_PAYOUT"}
    chain = None
    if mode == "chain":
        chain = {tx: {"cash": d[0], "tokens": d[1]} for tx, d in json.load(gzip.open(STUDY / "data" / "chain_deltas" / f"{account}.json.gz"))["deltas"].items()}
    built = ledger.build(api["activity"]["rows"], prices, chain=chain)
    mine = {m["condition_id"]: m for m in built["markets"]}
    rows_by_market = collections.defaultdict(list)
    for r in api["activity"]["rows"]:
        rows_by_market[r.get("condition_id")].append(r)
    for market, t in truth[account].items():
        if t["status"] != "RESOLVED":
            continue
        stats["resolved"] += 1
        m = mine.get(market)
        if m is None:
            kind = "MISSING_IN_LEDGER"
        elif m["net"] is None:
            kind = "NOT_VALUED"
        elif abs(Fraction(m["net"]) - Fraction(t["net_position_pnl"])) <= Fraction(1, 100):
            stats["within_one_cent"] += 1
            continue
        else:
            kind = "OFF"
        stats[kind] += 1
        rec = {"account": account, "market": market, "kind": kind, "neg_risk": t["neg_risk"], "truth_flags": t["flags"],
               "truth": {k: t[k] for k in ("net_position_pnl", "trading_pnl", "cash_pnl", "inventory_value", "remaining_inventory", "payout", "fills", "buy_fills",
                                           "sell_fills", "shares_bought", "shares_sold", "split_shares", "merged_shares", "redeemed_shares", "transfer_in_shares",
                                           "transfer_out_shares", "buy_cash", "sell_cash", "fee_v2_v3_paid", "transfer_out_cost", "identity_check", "valuation_source")},
               "mine": None if m is None else {k: m[k] for k in ("net", "cash", "inventory_value", "complete_sets", "shares", "rows", "flags", "status")},
               "api_row_types": dict(collections.Counter((r.get("type"), r.get("side") or "") for r in rows_by_market.get(market, [])).items().__iter__().__class__ and
                                     {f"{k[0]}:{k[1]}": v for k, v in collections.Counter((r.get("type"), r.get("side") or "") for r in rows_by_market.get(market, [])).items()})}
        if m is not None and m["net"] is not None:
            rec["diff_net"] = str(Fraction(m["net"]) - Fraction(t["net_position_pnl"]))
            rec["diff_cash"] = str(Fraction(m["cash"]) - Fraction(t["cash_pnl"]))
            rec["diff_value"] = str(Fraction(m["inventory_value"]) - Fraction(t["inventory_value"] or 0))
        out.write(json.dumps(rec) + "\n")
out.close()
print(mode, dict(stats))
