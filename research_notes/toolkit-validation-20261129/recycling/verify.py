"""Recycled funds among the 108 accounts of the ledger benchmark: withdrawals of one account that fund another.

Reads the published inputs of investigations/ledger-benchmark-20261128 (never writes there), builds the cash flows of
each account with the working-tree phi_forensics.funding.cash_flows, as run_20_flows_links.py of the benchmark does
(counterparty states from the archive, read at the block of each payment), and runs funding.recycling on all of them.

    python3 -B verify.py           recompute offline; exit 1 if an input hash or an output differs
    python3 -B verify.py --write   recompute and write inputs.json, cases.csv and summary.json
"""
import collections
import csv
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DATA = REPO / "investigations" / "ledger-benchmark-20261128" / "sources" / "data"
FOLDERS = ("collateral_full", "counterparties", "api_rows", "chain_rows")
sys.path.insert(0, str(REPO))   # the working-tree package, not the pinned copy of the benchmark
from phi_forensics import funding  # noqa: E402

COLUMNS = ("from_wallet", "to_wallet", "via", "grade", "seconds_between", "explained", "withdrawal_tx", "withdrawal_log_index",
           "withdrawal_block", "withdrawal_amount", "withdrawal_token", "funding_tx", "funding_log_index", "funding_block",
           "funding_amount", "funding_token")


def load(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


class Archive:
    """The collateral transfers of one account, answered from its full-history archive."""

    def __init__(self, collateral):
        self.collateral = collateral

    def transfers(self, address, direction, from_block=0, to_block=None, tokens=None):
        if address != self.collateral["account"]:
            raise ValueError("this archive holds one account")
        to_block = self.collateral["to_block"] if to_block is None else to_block
        rows = [r for r in self.collateral[f"collateral_{direction}"] if from_block <= r["block"] <= to_block]
        return {"rows": rows, "from_block": from_block, "to_block": to_block, "calls": 0}


def inputs():
    """[{path, sha256, bytes}] of every input file read, relative to the repository."""
    out = []
    for folder in FOLDERS:
        for path in sorted((DATA / folder).glob("0x*.json.gz")):
            body = path.read_bytes()
            out.append({"path": str(path.relative_to(REPO)), "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)})
    return out


def trading_transactions(account):
    """Transactions of the account's trades, splits, merges and redemptions: its activity rows when published, and every
    transaction that moved its outcome tokens (the chain rows, published for all 108 accounts)."""
    txs, path = set(), DATA / "api_rows" / f"{account}.json.gz"
    if path.exists():
        txs |= {r["transaction_hash"] for r in load(path)["activity"]["rows"] if r.get("transaction_hash")}
    chain_rows = load(DATA / "chain_rows" / f"{account}.json.gz")
    return txs | {r["tx"] for name in ("tokens_in", "tokens_out") for r in chain_rows[name]}, path.exists()


def compute():
    """(cases rows, summary) recomputed from the inputs."""
    accounts = sorted(p.name[:-8] for p in (DATA / "collateral_full").glob("0x*.json.gz"))
    flows, summary = [], collections.Counter()
    failures, lacking = {}, set()
    for account in accounts:
        states = load(DATA / "counterparties" / f"{account}.json.gz")["states"]

        def reader(address, block, states=states):
            state = states.get(address)
            if not state:
                lacking.add(address)
            return {k: state[k] for k in ("address", "kind", "nonce") if k in state} if state else {"address": address, "kind": "unknown"}

        collateral = load(DATA / "collateral_full" / f"{account}.json.gz")
        trading, has_activity = trading_transactions(account)
        summary["accounts_with_activity_rows"] += has_activity
        try:
            flow = funding.cash_flows(Archive(collateral), account, trading, collateral["from_block"], collateral["to_block"], kind_reader=reader)
        except Exception as error:   # reported, as the benchmark does, and the run goes on
            failures[account] = repr(error)[:300]
            continue
        flows.append(flow)
        summary["deposits"] += len(flow["deposits"])
        summary["withdrawals"] += len(flow["withdrawals"])
        summary["withdrawals_to_another_account_of_the_set"] += sum(w["counterparty"] in accounts for w in flow["withdrawals"])
    found = funding.recycling(flows)
    rows = []
    for case in found["cases"]:
        w, f = case["withdrawal"], case["funding"]
        rows.append({"from_wallet": case["from_wallet"], "to_wallet": case["to_wallet"], "via": case["via"] or "", "grade": case["grade"],
                     "seconds_between": case["seconds_between"], "explained": case["explained"],
                     "withdrawal_tx": w["tx"], "withdrawal_log_index": w["log_index"], "withdrawal_block": w["block"],
                     "withdrawal_amount": w["amount"], "withdrawal_token": w["token"], "funding_tx": f["tx"], "funding_log_index": f["log_index"],
                     "funding_block": f["block"], "funding_amount": f["amount"], "funding_token": f["token"]})
    personal = {c for flow in flows for c, info in flow["counterparties"].items() if info.get("kind") == funding.PERSONAL}
    payers = collections.defaultdict(set)
    for flow in flows:
        for row in flow["deposits"] + flow["withdrawals"]:
            payers[row["counterparty"]].add(flow["wallet"])
    # control: every counterparty taken for a personal key (the fan-out rule kept) shows what the class rule removes
    blind = funding.recycling([{**f, "counterparties": {a: {**i, "kind": funding.PERSONAL} for a, i in f["counterparties"].items()}} for f in flows])
    classes = {a: i for f in flows for a, i in f["counterparties"].items()}
    removed = collections.Counter(c["via"] for c in blind["cases"])
    return rows, {"accounts": len(accounts), "accounts_with_cash_flows": len(flows), "cash_flow_failures": failures,
                  "control_every_counterparty_a_key": {
                      "cases_by_grade": dict(sorted(collections.Counter(c["grade"] for c in blind["cases"]).items())),
                      "intermediaries": [{"address": a, "cases": n, "kind": classes[a]["kind"], "label": classes[a].get("label"),
                                          "accounts_touched": len(payers[a])} for a, n in sorted(removed.items(), key=lambda x: (-x[1], x[0]))]},
                  **dict(sorted(summary.items())), "counterparties_not_in_the_archive": len(lacking),
                  "personal_keys_touching_two_accounts_or_more": sum(1 for c in personal if len(payers[c]) > 1),
                  "cases_by_grade": dict(sorted(collections.Counter(r["grade"] for r in rows).items())),
                  "rejected_pairs": found["rejected_pairs"], "limits": found["limits"]}


def render(rows, summary, listed):
    """{file name: text} of the outputs."""
    table = io.StringIO()
    writer = csv.DictWriter(table, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return {"inputs.json": _json({"root": "repository", "files": listed}), "cases.csv": table.getvalue(), "summary.json": _json(summary)}


def _json(value):
    return json.dumps(value, indent=1, sort_keys=True) + "\n"


def main(argv):
    listed = inputs()
    if "--write" not in argv:
        frozen = json.loads((HERE / "inputs.json").read_text())["files"]
        if listed != frozen:
            changed = sorted({f["path"] for f in listed} ^ {f["path"] for f in frozen} | {a["path"] for a, b in zip(listed, frozen) if a != b})
            print("inputs differ from inputs.json:", changed[:10])
            return 1
    outputs = render(*compute(), listed)
    if "--write" in argv:
        for name, text in outputs.items():
            (HERE / name).write_text(text)
        print("written:", ", ".join(outputs))
        return 0
    differing = [name for name, text in outputs.items() if (HERE / name).read_text() != text]
    print("differ:" if differing else "identical:", ", ".join(differing or outputs))
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
