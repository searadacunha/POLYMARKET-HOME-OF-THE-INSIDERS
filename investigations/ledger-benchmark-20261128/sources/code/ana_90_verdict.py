"""Verdict of the benchmark, computed from the files run_10 and run_20 wrote for one split. The rules are those of
analysis_plan.md, written before any held-out row was scored; nothing here is tuned afterwards.

Every threshold is compared on whole counts, never on a rounded share. Every check is computed and reported whatever
the others give, and whatever the coverage guard says.

usage: ana_90_verdict.py SPLIT_DIR            (derived/test for the real verdict, once)
       ana_90_verdict.py selftest
"""
import collections
import gzip
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402
from split import split_of  # noqa: E402

PRIMARY, REFERENCES = "phi_exact", ("ref_cash_payout", "ref_cash", "ref_fills", "ref_taker")   # the order breaks a tie between references
TRADING = ("TRADE", "SPLIT", "MERGE", "REDEEM", "CONVERSION")
MIN_ACCOUNTS, MIN_RESOLVED = 80, 30_000
IN_VERDICT = ("H1", "H1a", "H2")


def joint_counts(folder, strata):
    """Per stratum, for each reference method: resolved pairs it does not have EXACT, how many of those the package has
    EXACT, and the pairs the reference has EXACT and the package has not."""
    kinds = collections.defaultdict(dict)
    with gzip.open(folder / "pairs.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            if "kind" in r:
                kinds[(r["account"], r["market"])][r["method"]] = r["kind"]
    out = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for (account, _), by_method in kinds.items():
        for label in strata[account]:
            for ref in REFERENCES:
                if ref in by_method and PRIMARY in by_method:
                    mine, theirs = by_method[PRIMARY] == "EXACT", by_method[ref] == "EXACT"
                    c = out[label][ref]
                    c["reference_not_exact"] += not theirs
                    c["package_exact_where_reference_is_not"] += mine and not theirs
                    c["reference_exact_where_package_is_not"] += theirs and not mine
    return {label: {ref: dict(c) for ref, c in refs.items()} for label, refs in out.items()}


def check(statement, holds, numerator, denominator, in_verdict=False, effective_accounts=None):
    return {"statement": statement, "holds": holds, "numerator": numerator, "denominator": denominator, "in_verdict": in_verdict,
            "effective_accounts": effective_accounts}


def verdict(summary, joint, flows, stratum="primary"):
    """Every declared check on one stratum, then the verdict. A check that cannot be evaluated holds None, never True."""
    m = {name: blocks[stratum] for name, blocks in summary["methods"].items() if stratum in blocks}
    exact, api = m.get(PRIMARY), m.get("phi_api")
    h = {}
    if exact:
        n, pairs = exact["resolved"], exact["pairs"]
        g, k = exact["not_exact_by_account"]["accounts_with_resolved_pairs"], exact["not_exact_by_account"]["accounts_with_at_least_one"]
        kish = exact["kish_accounts_resolved"]
        h["H1"] = check("exact mode: resolved pairs within one cent, at least 0.995 of them", 1000 * exact["EXACT"] >= 995 * n if n else None,
                        exact["EXACT"], n, True, kish)
        h["H1a"] = check("exact mode: accounts with a resolved pair not within one cent, at most 0.05 of the accounts",
                         100 * k <= 5 * g if g else None, k, g, True, g)
        h["H2"] = check("exact mode: wrong figures without a warning flag, at most 0.001 of the resolved pairs",
                        1000 * exact["silent_error"] <= n if n else None, exact["silent_error"], n, True, kish)
        h["H4"] = check("exact mode: holdings equal to the chain, at least 0.995 of the pairs with a known market",
                        1000 * exact["inventory_match"] >= 995 * pairs if pairs else None, exact["inventory_match"], pairs, False, exact["kish_accounts_pairs"])
        held, cash_only = exact["pairs_holding_something"], m.get("ref_cash")
        h["H4"]["a_method_that_lists_no_holding_scores"] = cash_only and [cash_only["inventory_match"], cash_only["pairs"]]   # the floor of H4
        h["S4"] = check("strict, reported: exact mode holdings equal to the chain on at least 0.995 of the pairs where the chain holds something",
                        1000 * exact["inventory_match_when_holding"] >= 995 * held if held else None, exact["inventory_match_when_holding"], held,
                        False, exact["kish_accounts_pairs"])
        h["S1"] = check("strict, reported: exact mode within one cent on at least 0.9995 of the resolved pairs",
                        10000 * exact["EXACT"] >= 9995 * n if n else None, exact["EXACT"], n, False, kish)
        h["S2"] = check("strict, reported: exact mode wrong without a warning on at most 0.0001 of the resolved pairs",
                        10000 * exact["silent_error"] <= n if n else None, exact["silent_error"], n, False, kish)
        quiet = exact["silent_error_by_account"]["accounts_with_at_least_one"]
        h["S2a"] = check("strict, reported: no account with a wrong figure that carries no warning", quiet == 0 if g else None, quiet, g, False, g)
        references = [r for r in REFERENCES if r in m]
        if references:
            best = max(references, key=lambda r: m[r]["EXACT"])
            j = (joint or {}).get(stratum, {}).get(best, {})
            missed, rescued = j.get("reference_not_exact", 0), j.get("package_exact_where_reference_is_not", 0)
            raised = [r for r in references if m[r].get("exceptions")]   # a reference that raised misses pairs it would not miss: no comparison
            h["H5"] = {**check(f"exact mode within one cent on at least 0.95 of the resolved pairs the best reference method ({best}) misses",
                               100 * rescued >= 95 * missed if missed and not raised else None, rescued, missed, False, kish),
                       "reference_methods_that_raised": raised, "best_reference": best, "best_reference_exact": m[best]["EXACT"],
                       "against_each_reference": {r: (joint or {}).get(stratum, {}).get(r, {}) for r in references},
                       "pairs_the_reference_has_and_the_package_has_not": j.get("reference_exact_where_package_is_not", 0)}
    if api:
        h["H3"] = check("API mode: wrong figures without a warning flag, at most 0.005 of the resolved pairs",
                        1000 * api["silent_error"] <= 5 * api["resolved"] if api["resolved"] else None, api["silent_error"], api["resolved"],
                        False, api["kish_accounts_resolved"])
    cash = ((flows or {}).get("cash_flows") or {}).get(stratum)
    if cash:
        h["H6"] = check("cash flows: accounts whose deposits and withdrawals both agree with the ledger within one cent, at least 0.95",
                        100 * cash["both_within_one_cent"] >= 95 * cash["accounts"] if cash["accounts"] else None,
                        cash["both_within_one_cent"], cash["accounts"], False, cash["accounts"])
    links = ((flows or {}).get("links") or {}).get(stratum)
    if links:
        joined = links["without_labels"]["pairs_joined_through_an_address_the_registry_names_a_service"]
        h["H7"] = check("links, no label given: no pair of wallets joined through an address the registry names as a service",
                        joined == 0 if links["pairs"] else None, joined, links["pairs"], False, links["wallets"])
    if not exact or exact["accounts_with_pairs"] < MIN_ACCOUNTS or exact["resolved"] < MIN_RESOLVED:
        result = "INCONCLUSIVE"
    elif all(h[name]["holds"] is True for name in IN_VERDICT):
        result = "EXACT_MODE_VALIDATED_OUT_OF_SAMPLE"
    else:
        result = "EXACT_MODE_NOT_VALIDATED"
    return {"verdict": result, "coverage_guard": {"accounts_with_pairs": exact and exact["accounts_with_pairs"], "resolved": exact and exact["resolved"],
                                                  "needs_accounts": MIN_ACCOUNTS, "needs_resolved": MIN_RESOLVED},
            "accounts_on_which_a_method_raised": {name: block.get("exceptions", 0) for name, block in sorted(m.items())},
            "checks": h}


def development_markets():
    """Markets a development account has a catalogue record for: inputs only, used to set apart the held-out pairs on
    markets that no development account touched."""
    held = set()
    for path in (STUDY / "data" / "catalogue").glob("0x*.json.gz"):
        if split_of(path.name[:-8]) == "DEV":
            with gzip.open(path, "rt") as f:
                held |= set(json.load(f)["markets"])
    return held


def load(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def pairs_not_settled_alone(accounts):
    """Pairs (account, market) for which the exact mode cannot simply add the chain transfers of the market's own
    transactions: a transaction of the market that the API lists also touches another market, has no chain record or is a
    conversion, or a transaction that the API does not list moves a token of the market. Inputs only. On every other pair
    the exact mode and the truth add the same transfers, so their agreement says less."""
    out = set()
    for account in accounts:
        api, catalogue, first = (load(STUDY / "data" / folder / f"{account}.json.gz") for folder in ("api_rows", "catalogue", "chain_deltas"))
        rows = [r for r in api["activity"]["rows"] if r.get("type") in TRADING]
        by_tx = collections.defaultdict(set)
        for r in rows:
            if r.get("transaction_hash"):
                by_tx[r["transaction_hash"].lower()].add((r.get("condition_id") or "").lower())
        home = {}
        for market, record in catalogue["markets"].items():
            try:
                home.update({str(token): market.lower() for token in json.loads(record.get("clobTokenIds") or "[]")})
            except ValueError:
                pass
        for tx, (_, moved) in first["deltas"].items():
            if tx not in by_tx:
                out |= {(account, home.get(str(token), "?")) for token, quantity in moved.items() if quantity}
        for r in rows:
            tx = (r.get("transaction_hash") or "").lower()
            if r["type"] == "CONVERSION" or not tx or len(by_tx[tx]) > 1 or tx not in first["deltas"]:
                out.add((account, (r.get("condition_id") or "").lower()))
    return out


def variants(folder, strata, shared=None, unsettled=None, published=None):
    """Robustness variants of the plan for the exact mode, recomputed from the pair lines. Reported, never used to choose."""
    shared = development_markets() if shared is None else shared
    unsettled = pairs_not_settled_alone(sorted(strata)) if unsettled is None else unsettled
    if published is None:   # keys only: pairs whose per-market result the repository had published before this study
        published = {tuple(pair) for pair in json.loads((STUDY / "data" / "published_pairs.json").read_text())["pairs"]}
    by = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    flagged = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    with gzip.open(folder / "pairs.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            if r["method"] != PRIMARY or "kind" not in r:
                continue
            diff = None if r.get("abs_diff") is None else Fraction(r["abs_diff"])
            for label in strata[r["account"]]:
                c = by[label][r["account"]]
                c["resolved"] += 1
                c["exact"] += r["kind"] == "EXACT"
                c["within_0.001"] += diff is not None and diff <= Fraction(1, 1000)
                c["within_0.10"] += diff is not None and diff <= Fraction(1, 10)
                c["neg_risk"] += r.get("neg_risk") == "True"
                c["neg_risk_exact"] += r.get("neg_risk") == "True" and r["kind"] == "EXACT"
                c["unshared"] += r["market"] not in shared
                c["unshared_exact"] += r["market"] not in shared and r["kind"] == "EXACT"
                key = (r["account"], r["market"].lower())
                c["unsettled"] += key in unsettled
                c["unsettled_exact"] += key in unsettled and r["kind"] == "EXACT"
                c["unpublished"] += key not in published
                c["unpublished_exact"] += key not in published and r["kind"] == "EXACT"
                for flag in r.get("flags") or ["(no flag)"]:   # where the package took a special path, and what it scored there
                    flagged[label][flag][r["kind"]] += 1

    def pooled(rows, key, base):
        total = sum(r[base] for r in rows)
        return {"share": round(sum(r[key] for r in rows) / total, 6) if total else None, "pairs": total, "accounts": sum(1 for r in rows if r[base]),
                "holds_0.995": (1000 * sum(r[key] for r in rows) >= 995 * total) if total else None}

    out = {}
    for label, per in sorted(by.items()):
        rows = list(per.values())
        shares = [Fraction(r["exact"], r["resolved"]) for r in rows if r["resolved"]]
        out[label] = {"tolerance_0.001": pooled(rows, "within_0.001", "resolved"), "tolerance_0.01": pooled(rows, "exact", "resolved"),
                      "tolerance_0.10": pooled(rows, "within_0.10", "resolved"),
                      "mean_of_account_shares": {"share": round(float(sum(shares) / len(shares)), 6) if shares else None, "accounts": len(shares),
                                                 "holds_0.995": (1000 * sum(shares) >= 995 * len(shares)) if shares else None},
                      "neg_risk_markets": pooled(rows, "neg_risk_exact", "neg_risk"),
                      "markets_no_development_account_holds": pooled(rows, "unshared_exact", "unshared"),
                      "pairs_the_chain_transfers_do_not_settle_alone": pooled(rows, "unsettled_exact", "unsettled"),
                      "pairs_without_a_published_per_market_result": pooled(rows, "unpublished_exact", "unpublished"),
                      "resolved_pairs_by_package_flag": {flag: dict(sorted(kinds.items())) for flag, kinds in sorted(flagged[label].items())}}
    return out


def strata_of(accounts, named=None):
    """{account: [labels]}: its own stratum, 'all_held_out' for every account that is not a development account, and, for
    a primary account that no pre-freeze audit report names, the label of the variant that leaves the named ones out."""
    named = json.loads((HERE / "exposed_accounts.json").read_text())["named_in_a_pre_freeze_audit"] if named is None else named
    out = {}
    for account, row in next(iter(accounts.values())).items():
        out[account] = [row["stratum"]] + ([] if row["stratum"] == "dev" else ["all_held_out"])
        if row["stratum"] == "primary" and not any(account.startswith(prefix) for prefix in named):
            out[account].append("primary_without_the_accounts_an_audit_names")
    return out


def run(folder):
    summary = json.loads((folder / "summary.json").read_text())
    accounts = json.loads((folder / "accounts.json").read_text())
    flows = json.loads((folder / "flows_links.json").read_text())["summary"] if (folder / "flows_links.json").exists() else None
    strata = strata_of(accounts)
    stratum = "dev" if summary["split"] == "DEV" else "primary"
    result = {"split": summary["split"], "stratum": stratum, "package_commit": summary["package_commit"],
              **verdict(summary, joint_counts(folder, strata), flows, stratum), "variants": variants(folder, strata)}
    below = sorted(f"{label}/{name}" for label, block in result["variants"].items() for name, v in block.items() if v.get("holds_0.995") is False)
    result["variants_below_the_H1_threshold"] = below   # the plan: each of them is cited in the sentence that states the verdict
    return summary, result


def selftest():
    def block(accounts, resolved, exact, silent=0, pairs=None, inventory=None, with_error=0, kish=7.5, held=1000, held_match=None, raised=0):
        pairs = resolved if pairs is None else pairs
        return {"accounts_with_pairs": accounts, "resolved": resolved, "pairs": pairs, "EXACT": exact, "silent_error": silent,
                "silent_error_by_account": {"accounts_with_at_least_one": min(silent, 1)},
                "inventory_match": pairs if inventory is None else inventory, "kish_accounts_resolved": kish, "kish_accounts_pairs": kish,
                "pairs_holding_something": held, "inventory_match_when_holding": held if held_match is None else held_match, "exceptions": raised,
                "not_exact_by_account": {"accounts_with_resolved_pairs": accounts, "accounts_with_at_least_one": with_error}}

    def judge(exact, api=None, ref=20_000, missed=20_000, rescued=20_000, stratum="primary", flows=None, ref_raised=0):
        methods = {PRIMARY: {stratum: exact}, "phi_api": {stratum: api or block(100, 40_000, 38_000)}}
        methods.update({name: {stratum: block(100, 40_000, ref, raised=ref_raised)} for name in REFERENCES})
        joint = {stratum: {r: {"reference_not_exact": missed, "package_exact_where_reference_is_not": rescued,
                               "reference_exact_where_package_is_not": 3} for r in REFERENCES}}
        return verdict({"methods": methods}, joint, flows)

    ok = "EXACT_MODE_VALIDATED_OUT_OF_SAMPLE"
    checks = [
        ("39,800 of 40,000 exact, no silent error, no account in error: VALIDATED", judge(block(100, 40_000, 39_800))["verdict"] == ok),
        ("39,799 of 40,000 is under 0.995: NOT_VALIDATED", judge(block(100, 40_000, 39_799))["verdict"] == "EXACT_MODE_NOT_VALIDATED"),
        ("39,998 of 40,199 rounds to 0.995 and is under it: H1 fails", judge(block(100, 40_199, 39_998))["checks"]["H1"]["holds"] is False),
        ("41 silent errors in 40,999 rounds to 0.001 and is over it: H2 fails", judge(block(100, 40_999, 40_900, 41))["checks"]["H2"]["holds"] is False),
        ("40 silent errors in 40,000 is exactly 0.001: H2 holds", judge(block(100, 40_000, 39_900, 40))["checks"]["H2"]["holds"] is True),
        ("6 accounts of 100 with a wrong figure: NOT_VALIDATED although the pooled share holds",
         (lambda v: v["verdict"] == "EXACT_MODE_NOT_VALIDATED" and v["checks"]["H1"]["holds"] and not v["checks"]["H1a"]["holds"])(
             judge(block(100, 40_000, 39_990, with_error=6)))),
        ("5 accounts of 100 with a wrong figure: H1a holds", judge(block(100, 40_000, 39_990, with_error=5))["checks"]["H1a"]["holds"] is True),
        ("79 accounts: INCONCLUSIVE whatever the score, and every check still reported",
         (lambda v: v["verdict"] == "INCONCLUSIVE" and v["checks"]["H1"]["holds"] is False and "H2" in v["checks"])(judge(block(79, 40_000, 100)))),
        ("29,999 resolved pairs: INCONCLUSIVE", judge(block(100, 29_999, 29_999))["verdict"] == "INCONCLUSIVE"),
        ("no primary stratum: INCONCLUSIVE with no check", (lambda v: v["verdict"] == "INCONCLUSIVE" and "H1" not in v["checks"])(
            judge(block(100, 40_000, 40_000), stratum="dev"))),
        ("the API check is reported and does not change the verdict",
         (lambda v: v["verdict"] == ok and v["checks"]["H3"]["holds"] is False)(judge(block(100, 40_000, 40_000), api=block(100, 40_000, 30_000, 201)))),
        ("holdings under 0.995 fail H4 only", (lambda v: v["verdict"] == ok and v["checks"]["H4"]["holds"] is False)(
            judge(block(100, 40_000, 40_000, pairs=41_000, inventory=40_794)))),
        ("the strict check fails at 39,979 of 40,000 while the verdict holds",
         (lambda v: v["verdict"] == ok and v["checks"]["S1"]["holds"] is False)(judge(block(100, 40_000, 39_979)))),
        ("H5: 19,000 of the 20,000 pairs the reference misses is exactly 0.95 and holds", judge(block(100, 40_000, 39_900), rescued=19_000)["checks"]["H5"]["holds"] is True),
        ("H5: 18,999 fails", judge(block(100, 40_000, 39_900), rescued=18_999)["checks"]["H5"]["holds"] is False),
        ("H5: a reference that misses nothing leaves the check not evaluated, never passed",
         judge(block(100, 40_000, 39_900), missed=0, rescued=0)["checks"]["H5"]["holds"] is None),
        ("H5: a reference that raised on an account leaves the check not evaluated",
         judge(block(100, 40_000, 39_900), ref_raised=1)["checks"]["H5"]["holds"] is None),
        ("the accounts on which a method raised are reported for every method",
         judge(block(100, 40_000, 40_000, raised=2), ref_raised=1)["accounts_on_which_a_method_raised"] == {
             PRIMARY: 2, "phi_api": 0, "ref_cash": 1, "ref_cash_payout": 1, "ref_fills": 1, "ref_taker": 1}),
        ("one account with a wrong figure that carries no warning fails the strict per-account check while H2 holds",
         (lambda v: v["checks"]["H2"]["holds"] is True and v["checks"]["S2a"]["holds"] is False and v["verdict"] == ok)(
             judge(block(100, 40_000, 39_990, 3)))),
        ("holdings: 994 of the 1,000 pairs the chain holds fails the strict check while H4, on all pairs, and the verdict hold",
         (lambda v: v["verdict"] == ok and v["checks"]["H4"]["holds"] is True and v["checks"]["S4"]["holds"] is False)(
             judge(block(100, 40_000, 40_000, held_match=994)))),
        ("holdings: the score of a method that lists no holding is printed next to H4",
         judge(block(100, 40_000, 40_000))["checks"]["H4"]["a_method_that_lists_no_holding_scores"] == [40_000, 40_000]),
        ("H6 and H7 are read from the cash-flow and link file and reported",
         (lambda v: v["checks"]["H6"]["holds"] is False and v["checks"]["H7"]["holds"] is True and v["verdict"] == ok)(judge(
             block(100, 40_000, 40_000), flows={"cash_flows": {"primary": {"accounts": 100, "both_within_one_cent": 94}},
                                                "links": {"primary": {"pairs": 4950, "wallets": 100, "without_labels":
                                                                      {"pairs_joined_through_an_address_the_registry_names_a_service": 0}}}}))),
    ]
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:   # the variants, on five hand-written pair lines of two accounts
        folder = Path(tmp)
        lines = [("a", "m1", "EXACT", "0", "True"), ("a", "m2", "OFF", "1/20", "False"), ("a", "m3", "EXACT", "1/1000", "False"),
                 ("b", "m4", "EXACT", "1/500", "True"), ("b", "m5", "NOT_VALUED", None, "True")]
        with gzip.open(folder / "pairs.jsonl.gz", "wt") as f:
            for account, market, kind, diff, neg in lines:
                f.write(json.dumps({"account": account, "market": market, "method": PRIMARY, "kind": kind, "abs_diff": diff, "neg_risk": neg,
                                    "flags": ["CHAIN_TRANSACTION_WITHOUT_API_ROW"] if market == "m1" else []}) + "\n")
        got = variants(folder, {"a": ["primary", "all_held_out"], "b": ["exposed", "all_held_out"]}, shared={"m1", "m4"},
                       unsettled={("a", "m2"), ("b", "m4")}, published={("a", "m1"), ("a", "m2")})
        all_shared = variants(folder, {"a": ["primary"], "b": ["exposed"]}, shared={"m1", "m2", "m3", "m4", "m5"}, unsettled=set(), published=set())
    everyone, first = got["all_held_out"], got["primary"]
    checks += [
        ("variants: 3 of 5 pairs are within one cent, 2 within a tenth of a cent, 4 within ten cents",
         (everyone["tolerance_0.01"]["share"], everyone["tolerance_0.001"]["share"], everyone["tolerance_0.10"]["share"]) == (0.6, 0.4, 0.8)),
        ("variants: the mean of the account shares is (2/3 + 1/2) / 2", everyone["mean_of_account_shares"]["share"] == round((2 / 3 + 1 / 2) / 2, 6)),
        ("variants: neg-risk markets 2 of 3 on 2 accounts", (everyone["neg_risk_markets"]["share"], everyone["neg_risk_markets"]["pairs"],
                                                               everyone["neg_risk_markets"]["accounts"]) == (round(2 / 3, 6), 3, 2)),
        ("variants: markets no development account holds, 1 of 3", everyone["markets_no_development_account_holds"]["share"] == round(1 / 3, 6)),
        ("variants: a stratum keeps its own accounts only", first["tolerance_0.01"]["pairs"] == 3 and "exposed" in got),
        ("variants: of the 2 pairs the chain transfers do not settle alone 1 is exact; of the 3 pairs without a published result, 2",
         (everyone["pairs_the_chain_transfers_do_not_settle_alone"]["share"], everyone["pairs_the_chain_transfers_do_not_settle_alone"]["pairs"],
          everyone["pairs_without_a_published_per_market_result"]["share"], everyone["pairs_without_a_published_per_market_result"]["pairs"])
         == (0.5, 2, round(2 / 3, 6), 3)),
        ("strata: a primary account an audit names is left out of one variant only, an exposed or development account is never in it",
         strata_of({PRIMARY: {"0xaa1": {"stratum": "primary"}, "0xbb2": {"stratum": "primary"}, "0xcc3": {"stratum": "exposed"},
                              "0xdd4": {"stratum": "dev"}}}, named={"0xbb": "named"}) == {
             "0xaa1": ["primary", "all_held_out", "primary_without_the_accounts_an_audit_names"], "0xbb2": ["primary", "all_held_out"],
             "0xcc3": ["exposed", "all_held_out"], "0xdd4": ["dev"]}),
        ("variants: the resolved pairs are counted by the flag the package set on them, with what it scored there",
         everyone["resolved_pairs_by_package_flag"] == {"(no flag)": {"EXACT": 2, "NOT_VALUED": 1, "OFF": 1}, "CHAIN_TRANSACTION_WITHOUT_API_ROW": {"EXACT": 1}}),
        ("variants: an empty denominator gives no share and no pass, never zero",
         all_shared["primary"]["markets_no_development_account_holds"] == {"share": None, "pairs": 0, "accounts": 0, "holds_0.995": None}),
    ]
    for label, good in checks:
        print(f"{'ok  ' if good else 'FAIL'} verdict: {label}")
    print(f"{sum(good for _, good in checks)}/{len(checks)} verdict controls pass")
    return 0 if all(good for _, good in checks) else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        sys.exit(selftest())
    folder = Path(sys.argv[1])
    final = (folder / "summary.json").exists() and json.loads((folder / "summary.json").read_text())["split"] == "TEST"
    if final and not (folder / "flows_links.json").exists():
        sys.exit("run_20 has not written flows_links.json: the verdict of the held-out accounts is computed after both runs, once")
    if final and (folder / "verdict.json").exists():
        sys.exit("the verdict of the held-out accounts is already written: it is computed and registered once")
    summary, result = run(folder)
    (folder / "verdict.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    if final:   # one registry line per declared check, after the output exists
        from registre import enregistrer
        for name, h in sorted(result["checks"].items()):
            enregistrer(str(STUDY), test=name, declare=True, n=h["denominator"] or 0, n_effectif=round(h["effective_accounts"] or 0), agent="benchmark",
                        params={"statement": h["statement"], "holds": h["holds"], "numerator": h["numerator"], "in_verdict": h["in_verdict"]},
                        stat=(h["numerator"] / h["denominator"]) if h["denominator"] else None, sortie=f"{folder.name}/verdict.json"
                        if folder.parent.name != "derived" else f"derived/{folder.name}/verdict.json")
    print(json.dumps({k: v for k, v in result.items() if k != "variants"}, indent=1, sort_keys=True))
    print("variants below the H1 threshold:", result["variants_below_the_H1_threshold"] or "none")
