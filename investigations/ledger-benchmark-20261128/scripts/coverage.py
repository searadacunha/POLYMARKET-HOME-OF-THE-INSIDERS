#!/usr/bin/env python3
"""How much of what the chain records does the platform's activity API list, on the held-out accounts?

For each of the 108 held-out accounts, from the published inputs only:
  chain side  the transactions in which an outcome token enters or leaves the account (chain_rows, raw transfer logs);
  API side    the transactions of the account's activity rows (api_rows).
A chain transaction is captured when the API lists at least one row with its hash. The count of chain transactions
the API does not list is recounted here from the inputs and compared with the counter the package itself reported
during the frozen run (sources/derived/test/reports.json): two counts by two pieces of code.

Prints the totals. Without an argument, also compares them with results/coverage.json and exits 1 on a difference;
`--write` rewrites that file. Standard library only, no network.

usage: coverage.py [--write]
"""
import gzip
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
SOURCES = HERE.parent / "sources"
RESULTS = HERE.parent / "results"


def load(family, account):
    """The frozen archive, or its publication copy when the frozen one is not published (see REDACTIONS.json)."""
    path = SOURCES / "data" / family / f"{account}.json.gz"
    if not path.is_file():
        path = RESULTS / "redacted_inputs" / family / f"{account}.json.gz"
    with gzip.open(path, "rt") as f:
        return json.load(f)


def measure():
    sys.path.insert(0, str(SOURCES / "code"))
    from split import split_of
    reported = json.loads((SOURCES / "derived" / "test" / "reports.json").read_text())["phi_exact"]
    accounts = sorted(p.name[:-8] for p in (SOURCES / "data" / "chain_rows").glob("0x*.json.gz") if split_of(p.name[:-8]) == "TEST")
    per_account, totals = {}, {"accounts": 0, "chain_transactions_moving_outcome_tokens": 0, "listed_by_the_api": 0, "not_listed_by_the_api": 0,
                               "api_transactions": 0, "api_transactions_without_token_movement_on_chain": 0,
                               "accounts_with_a_chain_transaction_the_api_does_not_list": 0}
    for account in accounts:
        chain, api = load("chain_rows", account), load("api_rows", account)
        on_chain = {r["tx"].lower() for name in ("tokens_in", "tokens_out") for r in chain[name]}
        listed = {r["transaction_hash"].lower() for r in api["activity"]["rows"] if r.get("transaction_hash")}
        missing = on_chain - listed
        package = (reported.get(account, {}).get("chain") or {}).get("of_which_moving_outcome_tokens")
        per_account[account] = {"chain_transactions_moving_outcome_tokens": len(on_chain), "listed_by_the_api": len(on_chain & listed),
                                "not_listed_by_the_api": len(missing), "counted_by_the_package_in_the_frozen_run": package,
                                "api_transactions": len(listed), "api_transactions_without_token_movement_on_chain": len(listed - on_chain)}
        totals["accounts"] += 1
        for key in ("chain_transactions_moving_outcome_tokens", "listed_by_the_api", "not_listed_by_the_api", "api_transactions",
                    "api_transactions_without_token_movement_on_chain"):
            totals[key] += per_account[account][key]
        totals["accounts_with_a_chain_transaction_the_api_does_not_list"] += bool(missing)
    totals["share_listed_by_the_api"] = round(totals["listed_by_the_api"] / totals["chain_transactions_moving_outcome_tokens"], 6)
    totals["accounts_where_this_recount_differs_from_the_package_counter"] = sorted(
        a for a, v in per_account.items() if v["counted_by_the_package_in_the_frozen_run"] is not None
        and v["counted_by_the_package_in_the_frozen_run"] != v["not_listed_by_the_api"])
    totals["accounts_without_a_package_counter"] = sum(1 for v in per_account.values() if v["counted_by_the_package_in_the_frozen_run"] is None)
    return {"what": "chain transactions moving outcome tokens of the 108 held-out accounts, and whether the activity API lists them",
            "totals": totals, "per_account": per_account}


def main(argv):
    result = measure()
    text = json.dumps(result, indent=1, sort_keys=True) + "\n"
    print(json.dumps(result["totals"], indent=1, sort_keys=True))
    target = RESULTS / "coverage.json"
    if "--write" in argv:
        target.write_text(text)
        return 0
    if not target.is_file() or target.read_text() != text:
        print("DIFFERENT from results/coverage.json")
        return 1
    print("identical to results/coverage.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
