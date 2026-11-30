"""How each public endpoint answers eth_getLogs by block hash: a block it has, and a hash no chain has.

    python3 -I scripts/probe_block_hash.py <monitoring folder of the repository> <output json>      (network: about 20 requests)

The engine proves that a block without OrderFilled logs was read by asking for its logs by hash: that proof holds only
on an endpoint that refuses an unknown hash instead of answering an empty list. About 5 calls an endpoint."""
import json, sys, time

sys.path.insert(0, sys.argv[1])
from phi_monitor import net                      # noqa: E402
from phi_engine import contracts                 # noqa: E402

UNKNOWN = "0x" + "5a" * 32                       # no block has this hash


def call(url, method, params):
    try:
        j = net.get_json(url, data={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, tries=2)
    except net.SourceError as e:
        return {"transport_or_http_error": str(e)[:160]}
    return {"error": j["error"]} if "error" in j else {"result": j["result"]}


out = {"read_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "endpoints": {}}
for url in net.RPC_URLS:
    r = {}
    fin = call(url, "eth_getBlockByNumber", ["finalized", False])
    b = fin.get("result") or {}
    r["finalized"] = {"number": int(b["number"], 16), "hash_present": bool(b.get("hash"))} if b.get("number") else fin
    if b.get("hash"):
        by_hash = call(url, "eth_getLogs", [{"blockHash": b["hash"], "topics": [contracts.ORDER_FILLED]}])
        logs = by_hash.get("result")
        r["logs_of_a_known_block_by_hash"] = ({"logs": len(logs), "all_in_that_block": all(l.get("blockHash") == b["hash"] for l in logs),
                                               "carry_blockTimestamp": all(bool(l.get("blockTimestamp")) for l in logs)} if isinstance(logs, list) else by_hash)
        by_range = call(url, "eth_getLogs", [{"fromBlock": b["number"], "toBlock": b["number"], "topics": [contracts.ORDER_FILLED]}])
        rl = by_range.get("result")
        r["same_block_by_range"] = ({"logs": len(rl), "carry_blockHash": all(l.get("blockHash") == b["hash"] for l in rl)} if isinstance(rl, list) else by_range)
        r["header_by_number"] = {"same_hash": (call(url, "eth_getBlockByNumber", [b["number"], False]).get("result") or {}).get("hash") == b["hash"]}
    unk = call(url, "eth_getLogs", [{"blockHash": UNKNOWN, "topics": [contracts.ORDER_FILLED]}])
    r["logs_of_an_unknown_hash"] = ("EMPTY LIST: this endpoint cannot prove an empty block" if unk.get("result") == [] else
                                    {"refused": True, "answer": json.dumps(unk)[:200]})
    ahead = call(url, "eth_getBlockByNumber", [hex(int(b["number"], 16) + 100000) if b.get("number") else "0xffffffff", False])
    r["header_of_a_future_block"] = "null" if ahead.get("result", 0) is None else json.dumps(ahead)[:120]
    out["endpoints"][url] = r
    time.sleep(1.0)
json.dump(out, open(sys.argv[2], "w"), indent=1)
print(json.dumps(out, indent=1))
