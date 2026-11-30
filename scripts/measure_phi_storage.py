#!/usr/bin/env python3
"""Engineering storage measurement on SYNTHETIC events, never a detection study.

Creates new databases outside the repository. Measures ingestion plus one exact
duplicate read, with either no selected fills or all fills selected. No network,
historical outcomes, deletion, vacuum, alerts or funding enrichment are involved.
"""
import argparse
import json
from pathlib import Path
import sys
import time

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "monitoring"))
from phi_engine import contracts, feed, intake, store


def event(i, cash):
    wallet = "0x" + f"{1 + i % 1000:040x}"
    return {"address": next(iter(contracts.EXCHANGES)),
            "topics": [contracts.ORDER_FILLED, "0x" + f"{i:064x}", "0x" + "0" * 24 + wallet[2:], "0x" + "0" * 64],
            "data": "0x" + "".join(f"{v:064x}" for v in (0, 123, cash * 10**6, cash * 2 * 10**6, 0)),
            "blockNumber": hex(1 + i // 100), "transactionHash": "0x" + f"{i:064x}",
            "logIndex": hex(i % 100), "blockTimestamp": hex(1800000000 + i // 100), "removed": False}


def measure(out, count, cash):
    path = out / ("selected.sqlite" if cash >= 1000 else "archive.sqlite")
    con = store.connect(path)
    con.execute("pragma wal_checkpoint(truncate)")
    initial = path.stat().st_size
    peak_wal = 0
    started = time.perf_counter()
    sizes = []
    for repeat in range(2):
        for start in range(0, count, 100):
            logs = [event(i, cash) for i in range(start, min(start + 100, count))]
            observe = intake.observe(con, lambda method, params: logs, "watch", now=lambda: 1800000000.)
            observe("eth_getLogs", [{"fromBlock": logs[0]["blockNumber"], "toBlock": logs[-1]["blockNumber"], "topics": [contracts.ORDER_FILLED]}])
            fills = [dict(feed._fill(log), _raw=log) for log in logs]
            with con:
                feed._keep(con, fills, lambda: 1800000000.)
                store.checkpoint(con, "chain", {"block": fills[-1]["block"], "t": 1800000000.})
            wal = Path(str(path) + "-wal")
            peak_wal = max(peak_wal, wal.stat().st_size if wal.exists() else 0)
        con.execute("pragma wal_checkpoint(truncate)")
        sizes.append(path.stat().st_size)
    elapsed = time.perf_counter() - started
    audit = store.audit_collection(con)
    assert not audit["errors"] and audit["captured"] == count and audit["intake"]["pending_watch"] == 0
    con.close()
    marginal = (sizes[0] - initial) / count
    return {"synthetic": True, "events": count, "cash_per_event": cash, "batch_size": 100,
            "initial_db_bytes": initial, "first_read_db_bytes": sizes[0], "duplicate_read_db_bytes": sizes[1],
            "first_read_marginal_bytes_per_event": marginal,
            "extra_bytes_per_duplicate_occurrence": (sizes[1] - sizes[0]) / count,
            "observed_peak_wal_bytes": peak_wal, "elapsed_seconds": elapsed, "audit": audit,
            "scenarios_GiB_per_day_first_read_only": {str(rate): marginal * rate * 86400 / 2**30 for rate in (1, 10, 100)}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--events", type=int, default=10000)
    a = p.parse_args()
    if a.events <= 0 or a.out.resolve().is_relative_to(REPO):
        p.error("positive event count and external output required")
    a.out.mkdir(parents=True, exist_ok=False)
    results = [measure(a.out, a.events, cash) for cash in (50, 2000)]
    (a.out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
