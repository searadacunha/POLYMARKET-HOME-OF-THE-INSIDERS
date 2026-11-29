"""Collect, for every cohort account, what the link tests need beyond transfers: the state of each funding or
withdrawal counterparty at the block of its first payment (contract code, transaction count), read live from a
public node, and the owner keys of the account when it is a Safe. Inputs only: no truth table is read.

The counterparties are those the shipped funding.cash_flows names when run on the archived transfers. A state the
node cannot give is recorded as unknown, as the package does, never as a plain key.

usage: col_50_counterparties.py REPO STUDY OUT_DIR [--workers 3]
"""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

repo, study, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
sys.path[:0] = [str(Path(__file__).resolve().parent), str(repo)]
from monitoring.phi_monitor import chain  # noqa: E402
from phi_forensics import funding, registry  # noqa: E402
from replay import Replay  # noqa: E402

out.mkdir(parents=True, exist_ok=True)


def one(path):
    account = path.name[:-8]
    target = out / path.name
    if target.exists():
        return "cached"
    replay = Replay(study, account)
    if replay.collateral is None:
        return "no full collateral history yet"
    states = {}

    def reader(address, block):
        states[address] = {"block": block, **chain.account_kind(address, block)}
        return states[address]

    trading = {r["transaction_hash"] for r in replay.api["activity"]["rows"] if r.get("transaction_hash")}
    try:
        flows = funding.cash_flows(replay, account, trading, replay.collateral["from_block"], replay.collateral["to_block"], kind_reader=reader)
        for row in flows["deposits"] + flows["withdrawals"]:   # a labelled address is not asked by the package: its behaviour is read here
            party = row["counterparty"]
            if party not in states and (registry.known(party) or {}).get("kind") == "labelled_service":
                states[party] = {"block": row["block"], **chain.account_kind(party, row["block"]), "registry": registry.known(party)}
        owners = chain.safe_owners(account)
    except Exception as err:  # a node failure on one account must not write a partial file
        with open(out / "errors.jsonl", "a") as f:
            f.write(json.dumps({"account": account, "error": f"{type(err).__name__}: {err}"[:200]}) + "\n")
        return "error"
    with gzip.open(target, "wt") as f:
        json.dump({"account": account, "states": states, "owner_keys": owners, "counterparties": len(flows["counterparties"])}, f,
                  separators=(",", ":"), sort_keys=True)
    return "ok"


counts = {}
with ThreadPoolExecutor(max_workers=workers) as pool:
    for status in pool.map(one, sorted((study / "data" / "api_rows").glob("0x*.json.gz"))):
        counts[status] = counts.get(status, 0) + 1
print(json.dumps(counts))
sys.exit(1 if counts.get("error") else 0)
