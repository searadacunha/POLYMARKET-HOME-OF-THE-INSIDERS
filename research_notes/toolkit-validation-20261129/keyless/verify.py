#!/usr/bin/env python3
"""Re-check the archived keyless answer against the published on-chain truth table, offline.

    python3 -B verify.py            # exit 0 only if every check passes and comparison.json is what the two files give
    python3 -B verify.py --write    # (re)write comparison.json from answer.json and the truth table

Checks: answer.json has the SHA-256 that run.json recorded when it was collected; the truth table is the file the ledger
benchmark names (same SHA-256); the answer is about the account and carries its provenance; and the comparison of each
market (result to the micro-unit, held shares by outcome) is the one committed in comparison.json.
"""
import csv
import gzip
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRUTH = ROOT / "investigations" / "data-completion-20261123" / "results" / "wallet_position_summary.csv.gz"
TRUTH_SHA256 = "d01b011e4bd373bb41a82c7d07304ee8fe24622ec024bffd5604dabcd7b9f6ea"  # TRUTH_SHA256 of the benchmark's run_10_pnl_positions.py
ACCOUNT = "0x00af67cf261dffb1941eff04d099a05ba8a941f3"
CENT = Decimal("0.01")


def key(name):
    """An outcome name reduced to its letters and digits, as the benchmark compares them."""
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def truth_rows():
    with gzip.open(TRUTH, "rt", newline="") as f:
        return {r["market"]: r for r in csv.DictReader(f) if r["account"] == ACCOUNT}


def truth_inventory(text):
    """'Up:0.002305;Down:0' as {outcome key: decimal shares}, zeros left out."""
    out = {}
    for item in filter(None, text.split(";")):
        name, value = item.rsplit(":", 1)
        if Decimal(value):
            out[key(name)] = Decimal(value)
    return out


def answer_inventory(market):
    if Decimal(market["complete_sets"]):
        raise SystemExit(f"{market['condition_id']} holds complete sets: this comparison does not handle them")
    return {key(s["outcome"]): Decimal(s["held_with_sets"]) for s in market["shares"] if Decimal(s["held_with_sets"])}


def comparison(answer, truth):
    """One line per market of either side, then the counts."""
    got = {m["condition_id"]: m for m in answer["markets"]["rows"]}
    lines = []
    for market in sorted(set(truth) | set(got)):
        t, a = truth.get(market), got.get(market)
        line = {"market": market, "truth_status": t["status"] if t else None, "truth_net": t["net_position_pnl"] if t else None,
                "answer_net": a["net"] if a else None, "answer_flags": a["flags"] if a else None}
        if t and a and a["net"] is not None:
            diff = Decimal(a["net"]) - Decimal(t["net_position_pnl"])
            line.update(difference=str(diff), equal=diff == 0, within_one_cent=abs(diff) <= CENT)
        if t and a:
            want, held = truth_inventory(t["remaining_inventory"]), answer_inventory(a)
            line.update(truth_inventory={k: str(v) for k, v in want.items()}, answer_inventory={k: str(v) for k, v in held.items()},
                        inventory_match=want == held)
        lines.append(line)
    resolved = [l for l in lines if l["truth_status"] == "RESOLVED"]
    summary = {"truth_markets": len(truth), "answer_markets": len(got), "answer_markets_total": answer["markets"]["total"],
               "resolved_in_truth": len(resolved), "resolved_equal": sum(l.get("equal") is True for l in resolved),
               "resolved_within_one_cent": sum(l.get("within_one_cent") is True for l in resolved),
               "inventory_match": sum(l.get("inventory_match") is True for l in lines),
               "missing_from_answer": [l["market"] for l in lines if l["truth_status"] and l["answer_net"] is None and l["market"] not in got],
               "not_in_truth": [l["market"] for l in lines if l["truth_status"] is None]}
    return {"account": ACCOUNT, "truth_table": TRUTH.relative_to(ROOT).as_posix(), "truth_sha256": TRUTH_SHA256,
            "answer_sha256": hashlib.sha256((HERE / "answer.json").read_bytes()).hexdigest(), "summary": summary, "markets": lines}


def main(argv):
    raw, run = (HERE / "answer.json").read_bytes(), json.loads((HERE / "run.json").read_text())
    answer = json.loads(raw)
    checks = {"answer.json is the archived answer": hashlib.sha256(raw).hexdigest() == run["answer_sha256"],
              "the child had an empty environment and exited 0": run["environment"] == {} and run["exit_code"] == 0,
              "the truth table is the one the benchmark names": hashlib.sha256(TRUTH.read_bytes()).hexdigest() == TRUTH_SHA256,
              "the answer is the exact ledger of the account": answer["wallet"] == ACCOUNT and answer["amounts"] == "CHAIN",
              "the answer names what it read": answer["provenance"]["http_answers"] > 0 and answer["provenance"]["chain_reads"] > 0,
              "every market of the answer was returned": answer["markets"]["returned"] == answer["markets"]["total"]}
    computed = comparison(answer, truth_rows())
    if argv[1:] == ["--write"]:
        (HERE / "comparison.json").write_text(json.dumps(computed, indent=1) + "\n")
    checks["comparison.json is what answer.json and the truth table give"] = json.loads((HERE / "comparison.json").read_text()) == computed
    for name, ok in checks.items():
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps(computed["summary"]))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
