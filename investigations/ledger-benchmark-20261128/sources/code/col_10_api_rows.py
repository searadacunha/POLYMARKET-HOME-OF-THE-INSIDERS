"""Collect the public API rows of every cohort account, cut at the ground-truth end block time.

These rows are the common input of every P&L method compared: each method sees the same bytes. For each account:
  activity      /v2/activity, all types, oldest first
  trades_all    /v2/trades with maker fills
  trades_taker  /v2/trades as returned by default (taker fills only), the request most third-party tools make
Rows after the cutoff are dropped here and counted. A failed or incomplete read is recorded as such and the
account is retried on the next run; it is never written as an empty history. Resumable.

usage: col_10_api_rows.py REPO OUT_DIR [--only DEV|TEST]
"""
import csv
import gzip
import json
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from split import split_of  # noqa: E402

repo, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
sys.path.insert(0, str(repo))
from phi_forensics import sources  # noqa: E402

results = repo / "investigations" / "data-completion-20261123" / "results"
plan = json.loads((results / "ledger_results.json").read_text())["plan"]
CUTOFF = int(datetime.fromisoformat(plan["end_block_time_utc"]).timestamp())
accounts = [row["account"] for row in csv.DictReader(open(results / "wallet_summary.csv", newline=""))]
out.mkdir(parents=True, exist_ok=True)
log = open(out / "collection_log.jsonl", "a")


class Taker(sources.Sources):
    """The default request: no taker_only parameter, as most third-party tools send it."""

    def trades_default(self, wallet, end, max_rows=400_000):
        rows, complete, pages = self.pages("trades", {"user": wallet.lower(), "end": end}, max_rows)
        return {"rows": rows, "complete": complete, "pages": pages}


def paced(fetch, gap=0.25):
    def inner(url):
        time.sleep(gap)
        return fetch(url)
    return inner


done = failed = 0
for account in accounts:
    if only and split_of(account) != only:
        continue
    target = out / f"{account}.json.gz"
    if target.exists():
        done += 1
        continue
    s = Taker(fetch=paced(sources.net.fetch))
    try:
        got = {"activity": s.activity(account, end=CUTOFF, max_rows=400_000),
               "trades_all": s.trades(wallet=account, end=CUTOFF, max_rows=400_000),
               "trades_taker": s.trades_default(account, CUTOFF)}
    except sources.SourceError as err:
        failed += 1
        log.write(json.dumps({"account": account, "status": "ERROR", "detail": str(err)[:200], "requests": len(s.requests)}) + "\n")
        log.flush()
        continue
    record = {"account": account, "split": split_of(account), "cutoff_ts": CUTOFF, "requests": s.requests}
    for name, part in got.items():
        kept = [r for r in part["rows"] if r["timestamp"] <= CUTOFF]
        record[name] = {"rows": kept, "complete": part["complete"], "pages": part["pages"], "dropped_after_cutoff": len(part["rows"]) - len(kept)}
    if not all(record[n]["complete"] for n in got):
        failed += 1
        log.write(json.dumps({"account": account, "status": "INCOMPLETE", "pages": {n: record[n]["pages"] for n in got}}) + "\n")
        log.flush()
        continue
    with gzip.open(target, "wt") as f:
        json.dump(record, f, separators=(",", ":"), sort_keys=True)
    done += 1
    log.write(json.dumps({"account": account, "status": "OK", "rows": {n: len(record[n]["rows"]) for n in got}, "requests": len(s.requests)}) + "\n")
    log.flush()
print(json.dumps({"cutoff_ts": CUTOFF, "accounts": len(accounts), "saved": done, "failed_or_incomplete": failed}))
