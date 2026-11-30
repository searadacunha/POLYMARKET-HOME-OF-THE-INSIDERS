"""Recheck offline the roles of 40 fills: the role from the two API lists against the role in the on-chain OrderFilled log.

    python3 -B research_notes/toolkit-validation-20261129/roles/verify.py           # check, exit 1 on any difference
    python3 -B research_notes/toolkit-validation-20261129/roles/verify.py --write   # rewrite comparison.csv

Checked: the SHA-256 of the three published archives; that the role of each selected fill is the one the two lists give it
(recounted here with a Counter) and that phi_forensics.behaviour.roles gives the same totals; the SHA-256 of every archived
receipt and, where two nodes answered, that they agree; and the comparison table, rebuilt from the receipts with a decoder
written here, against comparison.csv. A disagreement between API and chain roles is a result written in the table, not a
failure; a table that no longer rebuilds identically is.
"""
import csv
import gzip
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from phi_forensics import behaviour  # noqa: E402

ARCHIVES = ROOT / "investigations" / "ledger-benchmark-20261128" / "sources" / "data" / "api_rows"
V2, V1 = "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee", "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6"
COLUMNS = ["account", "transaction_hash", "token_id", "side", "size", "price", "api_role", "chain_role", "log_index", "chain_counterparty",
           "chain_shares_raw", "chain_cash_raw", "nodes_found", "agree"]
problems = []


def check(ok, message):
    if not ok:
        problems.append(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def key(row):
    return row["transaction_hash"].lower(), str(row["token_id"]), row["side"], row["size"], row["price"]


def decode(log):
    """(owner of the order, other party, side, token, shares, cash) of one OrderFilled log, V1 or V2."""
    words = [int(log["data"][2 + i:66 + i], 16) for i in range(0, len(log["data"]) - 2, 64)]
    owner, other = "0x" + log["topics"][2][-40:], "0x" + log["topics"][3][-40:]
    if log["topics"][0] == V2:
        side, token = ("BUY", "SELL")[words[0]], str(words[1])
    else:  # V1 logs both asset ids; the collateral is id 0
        side, token = ("BUY", str(words[1])) if words[0] == 0 else ("SELL", str(words[0]))
    given, got = words[2], words[3]  # what the order owner gave and received
    shares, cash = (got, given) if side == "BUY" else (given, got)
    return owner, other, side, token, shares, cash


def chain_role(fill, receipt):
    """The role of the fill in the receipt: TAKER when its order was filled against the exchange itself, MAKER otherwise."""
    shares = round(float(fill["size"]) * 1_000_000)
    found = []
    for log in receipt["logs"]:
        owner, other, side, token, got, cash = decode(log)
        if (owner, side, token, got) == (fill["account"], fill["side"], fill["token_id"], shares):
            found.append({"chain_role": "TAKER" if other == log["address"] else "MAKER", "log_index": int(log["logIndex"], 16),
                          "chain_counterparty": other, "chain_shares_raw": got, "chain_cash_raw": cash})
    if len({f["chain_role"] for f in found}) != 1:
        return {"chain_role": "NOT_FOUND" if not found else "AMBIGUOUS", "log_index": "", "chain_counterparty": "",
                "chain_shares_raw": "", "chain_cash_raw": ""}
    return found[0]


def main():
    selection = json.loads((HERE / "selection.json").read_text())
    receipts = json.loads((HERE / "receipts.json").read_text())["receipts"]
    for account, sha in selection["archives_sha256"].items():
        path = ARCHIVES / f"{account}.json.gz"
        check(hashlib.sha256(path.read_bytes()).hexdigest() == sha, f"archive changed: {path.name}")
        with gzip.open(path, "rt", encoding="utf-8") as f:
            record = json.load(f)
        taker, every = Counter(map(key, record["trades_taker"]["rows"])), Counter(map(key, record["trades_all"]["rows"]))
        roles = behaviour.roles(record["trades_taker"], record["trades_all"])
        check((roles["taker"]["count"], roles["maker"]["count"]) == (sum(taker.values()), sum((every - taker).values())),
              f"behaviour.roles totals differ from the recount for {account}")
        for fill in (f for f in selection["fills"] if f["account"] == account):
            k = key(fill)
            check(every[k] > 0, f"selected fill not in the archive: {k}")
            check(fill["api_role"] == ("TAKER" if taker[k] else "MAKER"), f"API role of {k} is not what the lists give")
    rows = []
    for fill in selection["fills"]:
        found = [n for n in receipts[fill["transaction_hash"]] if n["state"] == "FOUND"]
        for node in found:
            check(digest(node["reduced"]) == node["reduced_sha256"], f"receipt of {fill['transaction_hash']} from {node['endpoint']} changed")
            check(node["reduced"]["status"] == "0x1", f"{fill['transaction_hash']} did not succeed")
        check(len({n["reduced_sha256"] for n in found}) <= 1, f"the two nodes disagree on {fill['transaction_hash']}")
        if not found:
            role = {"chain_role": "NO_RECEIPT", "log_index": "", "chain_counterparty": "", "chain_shares_raw": "", "chain_cash_raw": ""}
        else:
            role = chain_role(fill, found[0]["reduced"])
        rows.append({**{c: fill[c] for c in COLUMNS[:7]}, **role, "nodes_found": len(found), "agree": fill["api_role"] == role["chain_role"]})
    # Negative controls: the decoder must read a maker fill as TAKER once its counterparty is replaced by the exchange, and
    # find nothing once the owner of the order is someone else.
    fill = next(f for f in selection["fills"] if f["api_role"] == "MAKER")
    receipt = next(n for n in receipts[fill["transaction_hash"]] if n["state"] == "FOUND")["reduced"]
    index = chain_role(fill, receipt)["log_index"]
    logs = [log for log in receipt["logs"] if int(log["logIndex"], 16) != index]
    log = next(log for log in receipt["logs"] if int(log["logIndex"], 16) == index)
    as_taker = {**log, "topics": log["topics"][:3] + ["0x" + "0" * 24 + log["address"][2:]]}
    someone = {**log, "topics": log["topics"][:2] + ["0x" + "0" * 24 + "11" * 20] + log["topics"][3:]}
    check(chain_role(fill, {"logs": logs + [as_taker]})["chain_role"] == "TAKER", "negative control: a taker log is not read as TAKER")
    check(chain_role(fill, {"logs": logs + [someone]})["chain_role"] == "NOT_FOUND", "negative control: another owner's log is matched")
    table = io.StringIO()
    writer = csv.DictWriter(table, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    target = HERE / "comparison.csv"
    if "--write" in sys.argv:
        target.write_text(table.getvalue())
    check(target.exists() and target.read_text() == table.getvalue(), "comparison.csv does not rebuild identically")
    tally = Counter((r["api_role"], r["chain_role"]) for r in rows)
    print(json.dumps({"fills": len(rows), "agree": sum(r["agree"] for r in rows), "by_api_and_chain_role": {f"{a}/{c}": n for (a, c), n in sorted(tally.items())},
                      "receipts_on_two_nodes": sum(r["nodes_found"] == 2 for r in rows), "problems": problems}, indent=1))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
