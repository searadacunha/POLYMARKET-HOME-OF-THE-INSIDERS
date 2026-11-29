"""Collect every collateral transfer of every cohort account over the whole ground-truth window (start block to end
block), so that deposits made long before the first trade are present. Inputs only: no truth table is read.

usage: col_31_collateral_full.py REPO API_ROWS_DIR OUT_DIR [--workers 3]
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
    account = path.name[:-8]
    target = out / path.name
    if target.exists():
        return "cached"
    s = sources.Sources()
    try:
        got = {"in": s.transfers(account, "in", START, END), "out": s.transfers(account, "out", START, END)}
    except sources.SourceError as err:
        with open(out / "errors.jsonl", "a") as f:
            f.write(json.dumps({"account": account, "error": str(err)[:200]}) + "\n")
        return "error"
    record = {"account": account, "from_block": START, "to_block": END, "calls": got["in"]["calls"] + got["out"]["calls"],
              "collateral_in": got["in"]["rows"], "collateral_out": got["out"]["rows"]}
    with gzip.open(target, "wt") as f:
        json.dump(record, f, separators=(",", ":"), sort_keys=True)
    return "ok"


counts = {}
with ThreadPoolExecutor(max_workers=workers) as pool:
    for status in pool.map(one, sorted(api_dir.glob("0x*.json.gz"))):
        counts[status] = counts.get(status, 0) + 1
print(json.dumps(counts))
sys.exit(1 if counts.get("error") else 0)
