"""Select 40 fills of three published accounts and read the receipts of their transactions from two public Polygon nodes.

Run once, from the repository root, with network access:
    python3 -B research_notes/toolkit-validation-20261129/roles/fetch.py
It writes selection.json (the fills and the role behaviour.roles gives them) and receipts.json (per transaction and node:
the state, the digest of the whole receipt as phi_forensics.evidence computes it, and the receipt reduced to the fields
verify.py uses, with its SHA-256). verify.py then rechecks everything offline. Nothing is sent but eth_getTransactionReceipt.
"""
import gzip
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from phi_forensics import evidence, sources  # noqa: E402

ARCHIVES = ROOT / "investigations" / "ledger-benchmark-20261128" / "sources" / "data" / "api_rows"
# Account: (taker fills, maker fills) to take, spread evenly over its fills in time order.
PLAN = {"0x050eff8ecc821cafd29e98c88cf6a9fe7fb28095": (8, 8),   # takes and rests orders
        "0x091b69434da7dd838342e1dd1014e73790277b0a": (6, 6),   # mostly a taker
        "0x7ae7e40c2779de2390bc707ca2275df07ca53cb7": (0, 12)}  # its taker-only list is empty
ORDER_FILLED = {"0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee",  # V2
                "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6"}  # V1


def key(row):
    return [row["transaction_hash"].lower(), str(row["token_id"]), row["side"], row["size"], row["price"]]


def labelled(record):
    """Every fill of the full list with the role the two lists give it (the rule of behaviour.roles), in time order."""
    taker = [key(r) for r in record["trades_taker"]["rows"]]
    out = []
    for row in sorted(record["trades_all"]["rows"], key=lambda r: (r["timestamp"], *map(str, key(r)))):
        k = key(row)
        role = "TAKER" if k in taker else "MAKER"
        if role == "TAKER":
            taker.remove(k)
        out.append({"timestamp": row["timestamp"], "transaction_hash": k[0], "token_id": k[1], "side": k[2], "size": k[3], "price": k[4],
                    "api_role": role})
    return out


def spread(rows, n):
    return [rows[i * len(rows) // n] for i in range(n)] if n else []


def reduced(receipt):
    """The fields verify.py reads: block, status and the OrderFilled logs."""
    return {"transactionHash": receipt["transactionHash"].lower(), "blockNumber": receipt["blockNumber"], "blockHash": receipt["blockHash"],
            "status": receipt["status"],
            "logs": [{"address": log["address"].lower(), "topics": [t.lower() for t in log["topics"]], "data": log["data"].lower(),
                      "logIndex": log["logIndex"]} for log in receipt["logs"] if log["topics"] and log["topics"][0].lower() in ORDER_FILLED]}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main():
    selection = []
    for account, (takers, makers) in PLAN.items():
        path = ARCHIVES / f"{account}.json.gz"
        with gzip.open(path, "rt", encoding="utf-8") as f:
            rows = labelled(json.load(f))
        chosen = spread([r for r in rows if r["api_role"] == "TAKER"], takers) + spread([r for r in rows if r["api_role"] == "MAKER"], makers)
        selection += [{"account": account, **r} for r in sorted(chosen, key=lambda r: (r["timestamp"], r["transaction_hash"]))]
    archives = {a: hashlib.sha256((ARCHIVES / f"{a}.json.gz").read_bytes()).hexdigest() for a in PLAN}
    (HERE / "selection.json").write_text(json.dumps({"archives_sha256": archives, "fills": selection}, indent=1) + "\n")

    reader, receipts = sources.Sources(), {}
    for tx in sorted({f["transaction_hash"] for f in selection}):
        seen = []
        for node in evidence.read_receipts(reader, tx):
            entry = {"endpoint": node["endpoint"], "state": node["state"]}
            if node["state"] == "FOUND":
                entry.update(receipt_digest=node["digest"], reduced=reduced(node["receipt"]))
                entry["reduced_sha256"] = digest(entry["reduced"])
            elif "detail" in node:
                entry["detail"] = node["detail"]
            seen.append(entry)
        receipts[tx] = seen
        time.sleep(0.3)
    (HERE / "receipts.json").write_text(json.dumps({"read_utc": sources.utc(time.time()), "nodes": list(evidence.ENDPOINTS),
                                                    "receipts": receipts}, indent=1) + "\n")
    states = [n["state"] for seen in receipts.values() for n in seen]
    print(json.dumps({"fills": len(selection), "transactions": len(receipts), "node_answers": {s: states.count(s) for s in set(states)}}))


if __name__ == "__main__":
    main()
