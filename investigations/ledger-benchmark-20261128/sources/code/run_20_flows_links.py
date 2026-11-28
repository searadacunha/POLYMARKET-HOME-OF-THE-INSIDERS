"""Cash flows and links of the cohort, for one split, from the archived inputs.

Cash flows: the shipped funding.cash_flows on the collateral transfers of the whole window, against the non-trading
cash of the truth's account table. The truth has two buckets, in and out; the package separates deposits, rebates and
rewards (activity rows), and the net of transactions that pass money through. They are compared as
    in  = deposits + rebates and rewards + positive pass-through nets
    out = withdrawals + negative pass-through nets.

Links: the cohort was selected for a shared payment route, so a common payer inside it is not evidence of a
relation. The shipped cluster.links runs on every account of the stratum with the counterparty states read at the
block of each payment, once with the package's label list and once without any label (behaviour only), next to the
naive rule "two wallets paid by one address are linked". No truth exists for links: counts are reported, and the
only judged quantity is the number of pairs joined through an address the registry names as a service.

Writes derived/<split>/flows_links.json. TEST is refused unless the protocol is frozen with this very file in it, no
frozen file has changed, the word FINAL is given and no earlier TEST output of this script exists.

usage: run_20_flows_links.py REPO DEV | run_20_flows_links.py REPO TEST FINAL
"""
import collections
import csv
import gzip
import hashlib
import itertools
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
REPO, SPLIT = Path(sys.argv[1]).resolve(), sys.argv[2]
sys.path[:0] = [str(HERE), str(HERE / "pkg")]   # the pinned copy of the package, never the working tree
os.environ.pop("PHI_REPO_ROOT", None)           # and it reads the data files of that copy, never those of a repository
from split import split_of  # noqa: E402
from replay import Replay  # noqa: E402
from phi_forensics import cluster, funding, ledger, registry  # noqa: E402

EXPOSED = json.loads((HERE / "exposed_accounts.json").read_text())["accounts"]
TRUTH_SHA256 = "c57f9b113b9853f370a816e10e8497751ab0cc68e16a5d543666e3c5613732b4"
CENT = 10_000

out = STUDY / "derived" / SPLIT.lower()
if SPLIT == "DEV":
    truth_path = STUDY / "data" / "dev" / "wallet_summary.dev.csv"
elif SPLIT == "TEST" and sys.argv[3:] == ["FINAL"]:
    from registre import _etat_gel   # raises when a frozen file has changed since the freeze
    phase, _, lock = _etat_gel(str(STUDY))
    if phase != "apres_gel" or "code/run_20_flows_links.py" not in lock["fichiers"]:
        sys.exit("the protocol is not frozen with this script in it: the held-out accounts are not read")
    if (out / "flows_links.json").exists():
        sys.exit("the held-out accounts were already scored: they are scored once")
    truth_path = REPO / "investigations" / "data-completion-20261123" / "results" / "wallet_summary.csv"
    if hashlib.sha256(truth_path.read_bytes()).hexdigest() != TRUTH_SHA256:
        sys.exit("the account table is not the one named in the plan")
else:
    sys.exit(__doc__)
truth = {r["account"]: r for r in csv.DictReader(open(truth_path, newline="")) if split_of(r["account"]) == SPLIT}
accounts = sorted(p.name[:-8] for p in (STUDY / "data" / "api_rows").glob("0x*.json.gz") if split_of(p.name[:-8]) == SPLIT)
manifest = json.loads((STUDY / "data" / "MANIFEST.json").read_text())
for account in accounts:   # every input read below must be the file whose hash was frozen
    for folder in ("api_rows", "chain_rows", "catalogue", "collateral_full", "counterparties"):
        name = f"{folder}/{account}.json.gz"
        if hashlib.sha256((STUDY / "data" / name).read_bytes()).hexdigest() != manifest[name]["sha256"]:
            sys.exit(f"{name} is not the file of data/MANIFEST.json")


def stratum(account):
    if SPLIT == "DEV":
        return "dev"
    return "exposed" if any(account.startswith(prefix) for prefix in EXPOSED) else "primary"


per_account, transfers, classes, behaviour, owners = {}, collections.defaultdict(list), {}, {}, {}
for account in accounts:
    replay = Replay(STUDY, account)
    with gzip.open(STUDY / "data" / "counterparties" / f"{account}.json.gz", "rt") as f:
        archive = json.load(f)

    lacking = set()   # counterparties the package asks about and the archive, collected before commit 5e94ab8, does not hold

    def reader(address, block, states=archive["states"], lacking=lacking):
        state = states.get(address)
        if not state:
            lacking.add(address)
        return {k: state[k] for k in ("address", "kind", "nonce") if k in state} if state else {"address": address, "kind": "unknown"}

    rows = replay.api["activity"]["rows"]
    try:
        flows = funding.cash_flows(replay, account, {r["transaction_hash"] for r in rows if r.get("transaction_hash")},
                                   replay.collateral["from_block"], replay.collateral["to_block"], kind_reader=reader)
    except Exception as error:   # no cash flows for this account: it agrees with nothing, gives no transfer to the links, and the run goes on
        per_account[account] = {"stratum": stratum(account), "exception": repr(error)[:300], **({"in_ok": False, "out_ok": False} if account in truth else {})}
        owners[account] = archive["owner_keys"] or []
        continue
    income = sum(ledger.units(r.get("usdc_size") or 0) for r in rows if r.get("type") in ledger.INCOME)
    passed = ledger.units(flows["totals"]["net_of_pass_through_transactions"])
    mine_in = ledger.units(flows["totals"]["net_deposited"]) + income + max(passed, 0)
    mine_out = ledger.units(flows["totals"]["net_withdrawn"]) + max(-passed, 0)
    t = truth.get(account)
    line = {"stratum": stratum(account), "deposits": len(flows["deposits"]), "withdrawals": len(flows["withdrawals"]),
            "counterparties_not_in_the_archive": len(lacking),
            "through_the_protocol_only": flows["transactions_through_the_protocol_only"],
            "trading_contract_transactions_without_activity_row": flows["trading_contract_transactions_without_activity_row"]}
    if t is not None:
        want_in, want_out = ledger.units(t["non_trading_cash_in"]), -ledger.units(t["non_trading_cash_out"])
        line.update(in_ok=abs(mine_in - want_in) <= CENT, out_ok=abs(mine_out - want_out) <= CENT,
                    in_diff=ledger.amount(mine_in - want_in), out_diff=ledger.amount(mine_out - want_out))
    per_account[account] = line
    transfers[line["stratum"]] += flows["deposits"] + flows["withdrawals"]
    classes.update(flows["counterparties"])
    behaviour.update({a: {"kind": s["kind"]} for a, s in archive["states"].items()})
    owners[account] = archive["owner_keys"] or []

result = {"split": SPLIT, "accounts": len(accounts), "cash_flows": {}, "links": {}}
for label in sorted({v["stratum"] for v in per_account.values()}):
    rows = [v for v in per_account.values() if v["stratum"] == label and "in_ok" in v]
    result["cash_flows"][label] = {"accounts": len(rows), "in_within_one_cent": sum(r["in_ok"] for r in rows), "out_within_one_cent": sum(r["out_ok"] for r in rows),
                                   "both_within_one_cent": sum(r["in_ok"] and r["out_ok"] for r in rows),
                                   "accounts_without_truth_row": sum(1 for v in per_account.values() if v["stratum"] == label and "in_ok" not in v),
                                   "accounts_on_which_the_package_raised": sum(1 for v in per_account.values() if v["stratum"] == label and "exception" in v)}
    wallets = sorted(a for a, v in per_account.items() if v["stratum"] == label)
    pairs = len(wallets) * (len(wallets) - 1) // 2
    payers = collections.defaultdict(set)
    for row in transfers[label]:
        if row["to"] in wallets and row["from"] not in wallets:
            payers[row["from"]].add(row["to"])
    naive = set()
    for group in payers.values():
        naive |= set(itertools.combinations(sorted(group), 2))
    block = {"wallets": len(wallets), "pairs": pairs, "naive_common_payer_pairs": len(naive),
             "counterparties_not_in_the_archive": sum(v.get("counterparties_not_in_the_archive", 0) for v in per_account.values() if v["stratum"] == label),
             "payers_shared_by_two_wallets_or_more": sum(1 for g in payers.values() if len(g) > 1)}
    for name, known in (("shipped", classes), ("without_labels", {a: behaviour.get(a, {"kind": "unknown"}) for a in classes})):
        for wallet in wallets:
            known.setdefault(wallet, {"kind": "key"})
        found = cluster.links(wallets, transfers[label], known, {w: owners[w] for w in wallets})
        joining = [l for l in found if l["grade"] in cluster.JOINING]
        via = collections.Counter(l.get("via") for l in joining if l.get("via"))
        block[name] = {"links_by_type_and_grade": dict(collections.Counter(f"{l['type']}|{l['grade']}" for l in found)),
                       "pairs_joined": len({(l["a"], l["b"]) for l in joining}),
                       "pairs_joined_through_an_address_the_registry_names_a_service":
                           len({(l["a"], l["b"]) for l in joining if l.get("via") and (registry.known(l["via"]) or {}).get("kind") == "labelled_service"}),
                       "joining_addresses": [{"address": a, "pairs": n, "kind": known.get(a, {}).get("kind"), "registry": (registry.known(a) or {}).get("label")}
                                             for a, n in via.most_common(20)],
                       "clusters": [c["size"] for c in cluster.clusters(wallets, found)]}
    result["links"][label] = block
out.mkdir(parents=True, exist_ok=True)
(out / "flows_links.json").write_text(json.dumps({"summary": result, "per_account": per_account}, indent=1, sort_keys=True) + "\n")
print(json.dumps(result, indent=1))
