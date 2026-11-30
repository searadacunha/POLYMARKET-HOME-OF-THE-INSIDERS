"""A short live run of the chain feed alone, counting how each block was proven read.

    python3 -I scripts/live_coverage_run.py <monitoring folder of the repository> <new db file> <passes> <output json>      (network)

Only feed.watch runs (no wallet history, no receipts): about 3 requests a pass. For every pass it records the requests by
method, the blocks proven by a log shown in the range answer and the blocks proven by their hash, and at the end it reads
every block of the run again, one by one by its hash, and compares the number of OrderFilled logs with what was counted."""
import collections, json, sys, time

sys.path.insert(0, sys.argv[1])
from phi_monitor import net                      # noqa: E402
from phi_engine import contracts, feed, store    # noqa: E402

db, passes, out_path = sys.argv[2], int(sys.argv[3]), sys.argv[4]
calls = collections.Counter(); by_hash_blocks = []


def rpc(method, params, urls=None):
    kind = method + (":byhash" if method == "eth_getLogs" and "blockHash" in params[0] else "")
    calls[kind] += 1
    r = net.rpc(method, params, urls=urls)
    if kind == "eth_getLogs:byhash":
        by_hash_blocks.append(len(r))
    return r


con = store.connect(db); rows = []; first = None
for i in range(passes):
    before = dict(calls); t = time.time()
    try:
        w = feed.watch(con, rpc=rpc)
    except net.SourceError as e:
        rows.append({"pass": i, "source_error": str(e)[:160]}); time.sleep(8); continue
    first = first if first is not None else w["from"]
    rows.append({"pass": i, "from": w["from"], "to": w["to"], "behind": w["behind"], "fills": w["fills"],
                 "requests": {k: calls[k] - before.get(k, 0) for k in calls if calls[k] - before.get(k, 0)}, "seconds": round(time.time() - t, 2)})
    print(rows[-1], flush=True)
    time.sleep(8)
last = store.checkpoint(con, "chain")["block"]
counted = con.execute("select sum(fills) from coverage").fetchone()[0] or 0
quarantined = con.execute("select count(*) from quarantine").fetchone()[0]
again = 0; refused = 0                            # the independent reading: every block of the run, by its hash
for b in range(first, last + 1):
    head = net.rpc("eth_getBlockByNumber", [hex(b), False])
    logs = net.rpc("eth_getLogs", [{"blockHash": head["hash"], "topics": [contracts.ORDER_FILLED]}])
    again += len(logs); time.sleep(0.25)
summary = {"read_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "passes": passes, "first_block": first, "last_block": last,
           "blocks": last - first + 1, "requests": dict(calls), "blocks_proven_by_their_hash": len(by_hash_blocks),
           "of_which_held_fills": sum(1 for n in by_hash_blocks if n), "fills_counted_by_the_feed": counted, "logs_quarantined": quarantined,
           "orderfilled_logs_read_again_block_by_block": again, "equal": again == counted + quarantined, "per_pass": rows}
json.dump(summary, open(out_path, "w"), indent=1)
print(json.dumps({k: v for k, v in summary.items() if k != "per_pass"}, indent=1))
