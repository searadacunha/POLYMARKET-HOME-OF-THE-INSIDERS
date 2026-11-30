#!/usr/bin/env python3
"""Wall time, peak memory and input size of the toolkit on published data, printed as JSON.

    python3 -B scripts/measure_footprint.py                    # the default accounts and the wallet index
    python3 -B scripts/measure_footprint.py --account 0x... --no-index

Each ledger is the exact mode of phi_forensics.investigate.wallet_ledger, fed by the Replay class of the ledger benchmark
(investigations/ledger-benchmark-20261128/sources/code/replay.py) from that account's archives, read only: no network.
The wallet index is read whole with csv, then searched once through the package's own query_dataset.

Every step runs twice. The untraced runs come first and give the wall times; the process's maximum resident set size
(getrusage) is read right after them, so tracing does not inflate it. Then each step runs again under tracemalloc, which
slows allocations several fold, for its peak of Python allocations.
"""
import argparse
import csv
import gzip
import importlib.util
import json
import platform
import resource
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True  # replay.py sits in a frozen study: importing it must leave no __pycache__ there
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phi_forensics import archive, investigate  # noqa: E402

STUDY = ROOT / "investigations" / "ledger-benchmark-20261128" / "sources"
INPUTS = ("api_rows", "chain_rows", "catalogue", "collateral_full")  # every archive Replay opens
CHAIN = ("collateral_in", "collateral_out", "tokens_in", "tokens_out")
INDEX = "datasets/wallet_index.csv.gz"
# The largest archive of the benchmark, two mid-sized ones and the smallest of the held-out split.
ACCOUNTS = ("0x4437f414b8c6002f3d565f9efc8fba54bafe0f73", "0x2139eb851318034fd888a532208dc18ca61ca386",
            "0x443b9195789fcaec54060b6c3e06cf0a6a91f08e", "0x00af67cf261dffb1941eff04d099a05ba8a941f3")


def _replay_class():
    spec = importlib.util.spec_from_file_location("ledger_benchmark_replay", STUDY / "code" / "replay.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Replay


def ledger_step(account, replay_class):
    """A step that builds the exact ledger of one benchmark account, archives loaded inside it, and returns its counts."""
    def step():
        replay = replay_class(STUDY, account)
        built = investigate.wallet_ledger(replay, account, exact=True, max_rows=10 ** 9, block_at=replay.block_at, valuation_cap=None)
        files = [STUDY / "data" / name / f"{account}.json.gz" for name in INPUTS]
        return {"account": account, "input_bytes_gzip": sum(p.stat().st_size for p in files if p.exists()),
                "activity_rows": len(replay.api["activity"]["rows"]), "chain_rows": sum(len(replay.chain[n]) for n in CHAIN),
                "markets": len(built["markets"])}
    return step


def index_step(path):
    """A step that reads the whole wallet index at `path` into a dict keyed by address and returns its counts."""
    def step():
        with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
            rows = {row["address"]: row for row in csv.DictReader(handle)}
        return {"bytes_gzip": path.stat().st_size, "rows": len(rows), "first_address": next(iter(rows), None)}
    return step


def lookup_step(address):
    """A step that looks one address up through phi_forensics.archive.query_dataset, which reads the whole file."""
    def step():
        found = archive.query_dataset(ROOT, INDEX, where={"address": address}, limit=1)
        return {"address": address, "rows_scanned": found["rows_scanned"], "rows_matched": found["rows_matched"]}
    return step


def max_rss_bytes():
    """The process's maximum resident set size: getrusage gives bytes on macOS, kibibytes on Linux."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def timed(step):
    started = time.perf_counter()
    return {**step(), "seconds": round(time.perf_counter() - started, 3)}


def traced_peak(step):
    """The tracemalloc peak, in bytes, of one run of `step`."""
    tracemalloc.start()
    try:
        step()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def report(accounts, index=True):
    """The JSON report: the machine, one entry per ledger, then the wallet index and one lookup unless `index` is false."""
    replay_class = _replay_class()
    steps = [ledger_step(a, replay_class) for a in accounts]
    out = {"measured_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "python": platform.python_version(),
           "implementation": platform.python_implementation(), "platform": platform.platform(), "machine": platform.machine(),
           "ledgers": [timed(step) for step in steps]}
    if index:
        out["wallet_index"] = timed(index_step(ROOT / INDEX))
        out["wallet_index_lookup"] = timed(lookup_step(out["wallet_index"].pop("first_address")))
        steps += [index_step(ROOT / INDEX), lookup_step(out["wallet_index_lookup"]["address"])]
    out["max_rss_bytes_untraced"] = max_rss_bytes()
    entries = out["ledgers"] + [out[k] for k in ("wallet_index", "wallet_index_lookup") if k in out]
    for entry, step in zip(entries, steps):
        entry["tracemalloc_peak_bytes"] = traced_peak(step)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--account", action="append", help="a benchmark account (repeatable); default: four of them")
    parser.add_argument("--no-index", action="store_true", help="do not read the wallet index")
    args = parser.parse_args(argv)
    print(json.dumps(report(args.account or ACCOUNTS, index=not args.no_index), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
