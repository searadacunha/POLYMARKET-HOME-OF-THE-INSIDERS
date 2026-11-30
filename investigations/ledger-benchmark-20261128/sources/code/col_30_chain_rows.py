"""Collect, for every cohort account, the raw transfer logs it took part in up to the ground-truth end block:
collateral transfers (USDC, USDC.e, pUSD) and outcome-token transfers, each with its block, time, log index and
counterparty. Inputs only: no truth table is read, nothing is compared.

Same block window as col_20_chain_deltas.py. The per-transaction net amounts of col_20 can be recomputed from these
rows, which is how the two collections check each other. A failed account is retried on the next run and is never
written as an empty history.

usage: col_30_chain_rows.py REPO API_ROWS_DIR OUT_DIR [--workers 3]
"""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

repo, api_dir, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
sys.path.insert(0, str(repo))
from phi_forensics import sources  # noqa: E402

plan = json.loads((repo / "investigations" / "data-completion-20261123" / "results" / "ledger_results.json").read_text())["plan"]
START, END = plan["start_block"], plan["end_block"]
out.mkdir(parents=True, exist_ok=True)


def one(path):
    api = json.load(gzip.open(path))
    target = out / f"{api['account']}.json.gz"
    if target.exists():
        return "cached"
    stamps = [r["timestamp"] for r in api["activity"]["rows"]]
    first = max(START, END - int((api["cutoff_ts"] - min(stamps)) / 1.5) - 500_000) if stamps else END
    s = sources.Sources()
    try:
        parts = {"collateral_in": s.transfers(api["account"], "in", first, END), "collateral_out": s.transfers(api["account"], "out", first, END),
                 "tokens_in": s.position_transfers(api["account"], "in", first, END), "tokens_out": s.position_transfers(api["account"], "out", first, END)}
    except sources.SourceError as err:
        with open(out / "errors.jsonl", "a") as f:
            f.write(json.dumps({"account": api["account"], "error": str(err)[:200]}) + "\n")
        return "error"
    record = {"account": api["account"], "split": api["split"], "from_block": first, "to_block": END,
              "calls": sum(p["calls"] for p in parts.values()), **{name: p["rows"] for name, p in parts.items()}}
    with gzip.open(target, "wt") as f:
        json.dump(record, f, separators=(",", ":"), sort_keys=True)
    return "ok"


counts = {}
with ThreadPoolExecutor(max_workers=workers) as pool:
    for status in pool.map(one, sorted(api_dir.glob("0x*.json.gz"))):
        counts[status] = counts.get(status, 0) + 1
print(json.dumps(counts))
sys.exit(1 if counts.get("error") else 0)
