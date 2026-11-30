"""Collect, for every cohort account, what it really received and sent in each transaction (collateral and outcome
tokens), from Polygon logs up to the ground-truth end block. Common input of the chain-amount P&L methods.

The scan starts before the account's first API row (1.5 s per block is faster than Polygon ever ran over the period,
so the bound is early) and never before the ground-truth start block. A failed account is retried on the next run.

usage: col_20_chain_deltas.py REPO API_ROWS_DIR OUT_DIR [--workers 3] [--only DEV|TEST]
"""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

repo, api_dir, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
sys.path.insert(0, str(repo))
from phi_forensics import ledger, sources  # noqa: E402

plan = json.loads((repo / "investigations" / "data-completion-20261123" / "results" / "ledger_results.json").read_text())["plan"]
START, END = plan["start_block"], plan["end_block"]
out.mkdir(parents=True, exist_ok=True)


def one(path):
    api = json.load(gzip.open(path))
    if only and api["split"] != only:
        return "skipped"
    target = out / f"{api['account']}.json.gz"
    if target.exists():
        return "cached"
    stamps = [r["timestamp"] for r in api["activity"]["rows"]]
    first = max(START, END - int((api["cutoff_ts"] - min(stamps)) / 1.5) - 500_000) if stamps else END
    s = sources.Sources()
    try:
        parts = [s.transfers(api["account"], "in", first, END), s.transfers(api["account"], "out", first, END),
                 s.position_transfers(api["account"], "in", first, END), s.position_transfers(api["account"], "out", first, END)]
    except sources.SourceError as err:
        with open(out / "errors.jsonl", "a") as f:
            f.write(json.dumps({"account": api["account"], "error": str(err)[:200]}) + "\n")
        return "error"
    deltas = ledger.chain_deltas(*[p["rows"] for p in parts])
    record = {"account": api["account"], "split": api["split"], "from_block": first, "to_block": END, "calls": sum(p["calls"] for p in parts),
              "log_rows": [len(p["rows"]) for p in parts], "deltas": {tx: [d["cash"], dict(d["tokens"])] for tx, d in deltas.items()}}
    with gzip.open(target, "wt") as f:
        json.dump(record, f, separators=(",", ":"), sort_keys=True)
    return "ok"


counts = {}
with ThreadPoolExecutor(max_workers=workers) as pool:
    for status in pool.map(one, sorted(api_dir.glob("0x*.json.gz"))):
        counts[status] = counts.get(status, 0) + 1
print(json.dumps(counts))
