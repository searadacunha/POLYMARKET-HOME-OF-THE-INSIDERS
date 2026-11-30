"""Write the results of one split as Markdown, in the order fixed by analysis_plan.md ("Reporting, fixed now").

Every figure is copied from the files run_10, run_20 and ana_90 wrote; nothing is computed here but sums, shares
and the bound 1 - 0.05^(1/G). The text around the figures is fixed in this file, written before any held-out result.

usage: rep_10_results.py SPLIT_DIR > results_body.md       (derived/test, or derived/dev to try the template)
"""
import gzip
import json
import statistics
import sys
from pathlib import Path

folder = Path(sys.argv[1])
STUDY = Path(__file__).resolve().parent.parent
summary = json.loads((folder / "summary.json").read_text())
verdict = json.loads((folder / "verdict.json").read_text())
timing = json.loads((folder / "timing.json").read_text())
flows = json.loads((folder / "flows_links.json").read_text())["summary"]
named = json.loads((STUDY / "code" / "exposed_accounts.json").read_text())
stratum = verdict["stratum"]
methods = {name: blocks[stratum] for name, blocks in summary["methods"].items() if stratum in blocks}
exact = methods["phi_exact"]
D1 = ("0xfca218f9", "0x7dd600d1", "0xe227610a", "0xadd9ab62")   # the accounts the audit named for defect D1, plan section on defects
D2 = ("0xafd88b3e", "0x57517ab6")                               # and for defect D2


def pct(k, n):
    return "n/a" if not n else f"{k / n:.6f}"


def row(*cells):
    return "| " + " | ".join("n/a" if c is None else str(c) for c in cells) + " |"


out = [f"## Results of the split {summary['split']}, stratum `{stratum}`, package commit `{summary['package_commit'][:12]}`", ""]

# 1. The verdict sentence
by = exact["not_exact_by_account"]
g, n, k = by["accounts_with_resolved_pairs"], exact["resolved"], by["accounts_with_at_least_one"]
below = verdict["variants_below_the_H1_threshold"]
out += ["### 1. Verdict", "",
        f"On {g} accounts with resolved pairs ({n:,} resolved pairs, Kish effective number {exact['kish_accounts_resolved']}), the exact mode is within one "
        f"cent on {exact['EXACT']:,} pairs ({pct(exact['EXACT'], n)}); {k} of the {g} accounts have at least one pair that is not (exact two-sided 95 % "
        f"interval of that share: {by['share_of_accounts_exact_interval_95']}); {exact['silent_error']} wrong figures carry no warning, in "
        f"{exact['silent_error_by_account']['accounts_with_at_least_one']} accounts. "
        f"Verdict: `{verdict['verdict']}`. Variants below 0.995: {', '.join(below) if below else 'none'}.", ""]
if g and not k:
    out += [f"No wrong figure is observed: 0 of {n:,} pairs on {g} accounts. At 95 %, one-sided, fewer than {1 - 0.05 ** (1 / g):.4f} of accounts like these "
            "would show an error (the two-sided interval above ends higher). The bound per pair, 3/N, assumes independent pairs and is not claimed.", ""]
guard = verdict["coverage_guard"]
out += [f"Coverage guard: {guard['accounts_with_pairs']} accounts with pairs (needs {guard['needs_accounts']}), {guard['resolved']:,} resolved pairs "
        f"(needs {guard['needs_resolved']:,}).", ""]

# 2. The checks
out += ["### 2. Checks", "", row("check", "statement", "numerator", "denominator", "share", "holds", "in the verdict"), row(*["---"] * 7)]
for name in ("H1", "H1a", "H2", "H3", "H4", "H5", "H6", "H7", "S1", "S2", "S2a", "S4"):
    c = verdict["checks"].get(name)
    if c is None:
        out.append(row(name, "not computed: its inputs are absent", None, None, None, None, None))
        continue
    out.append(row(name, c["statement"], c["numerator"], c["denominator"], pct(c["numerator"], c["denominator"]), c["holds"], "yes" if c["in_verdict"] else "no"))
h4, h5 = verdict["checks"].get("H4", {}), verdict["checks"].get("H5", {})
floor = h4.get("a_method_that_lists_no_holding_scores")
out += ["", f"Floor of H4: a method that lists no holding matches {floor[0]:,} of {floor[1]:,} pairs ({pct(*floor)})." if floor else "Floor of H4: not available.",
        f"H5: best reference `{h5.get('best_reference')}` ({h5.get('best_reference_exact')} pairs exact); pairs it has and the package has not: "
        f"{h5.get('pairs_the_reference_has_and_the_package_has_not')}; reference methods that raised: {h5.get('reference_methods_that_raised') or 'none'}.", "",
        "The same count against each reference method (resolved pairs the reference does not have within one cent, those of them the exact mode has, and "
        "the pairs the reference has and the exact mode has not):", "", row("reference", "pairs it misses", "of which the exact mode has", "pairs only the reference has"),
        row(*["---"] * 4)]
for ref, j in (h5.get("against_each_reference") or {}).items():
    out.append(row(ref, j.get("reference_not_exact"), j.get("package_exact_where_reference_is_not"), j.get("reference_exact_where_package_is_not")))
cash, links = (flows.get("cash_flows") or {}).get(stratum), (flows.get("links") or {}).get(stratum)
if cash and links:
    out += ["", f"Cash flows (H6): {cash['accounts']} accounts with a truth row, deposits within one cent for {cash['in_within_one_cent']}, withdrawals for "
            f"{cash['out_within_one_cent']}, both for {cash['both_within_one_cent']}; accounts without a truth row {cash['accounts_without_truth_row']}; accounts on "
            f"which the package raised {cash['accounts_on_which_the_package_raised']}.",
            f"Links (H7): {links['wallets']} wallets, {links['pairs']:,} pairs; the naive rule links {links['naive_common_payer_pairs']:,}; the package joins "
            f"{links['shipped']['pairs_joined']} with its labels and {links['without_labels']['pairs_joined']} without any, "
            f"{links['without_labels']['pairs_joined_through_an_address_the_registry_names_a_service']} of them through a named service; "
            f"{links['counterparties_not_in_the_archive']} counterparties were not in the archive and were answered as unknown, which can only hide a join."]
out.append("")


# 3. The methods
out += ["### 3. Methods on this stratum", "",
        row("method", "resolved", "EXACT", "OFF", "NOT_VALUED", "MISSING", "silent", "warned wrong", "warned and exact", "holdings equal / pairs",
            "holdings equal / pairs the chain holds", "accounts where it raised", "extra markets (with a result)"), row(*["---"] * 13)]
for name, b in methods.items():
    out.append(row(name, b["resolved"], f"{b['EXACT']} ({b['EXACT_share']})", b["OFF"], b["NOT_VALUED"], b["MISSING"], b["silent_error"], b["warned_error"],
                   b["warned_exact"], f"{b['inventory_match']} / {b['pairs']}", f"{b['inventory_match_when_holding']} / {b['pairs_holding_something']}",
                   b["exceptions"], f"{b['extra_markets']} ({b['extra_markets_with_a_result']})"))
out += ["", f"Exact mode, resampled range of the share within one cent (not a confidence interval): {exact['EXACT_share_resampled_range']}; with each account "
        f"left out in turn: {by['correct_share_leaving_each_account_out']}; "
        + (f"the account with most wrong figures holds {by['largest_holder_share_of_them']} of them, the two largest {by['two_largest_holders_share_of_them']}."
           if k else "no account holds a wrong figure."), ""]

# 4. The other sets, the variants, the pairs by flag
out += ["### 4. Other sets and variants (exact mode, resolved pairs)", "",
        row("set", "tolerance 0.001", "tolerance 0.01", "tolerance 0.10", "mean of account shares", "neg-risk markets", "markets no development account holds",
            "pairs the chain transfers do not settle alone", "pairs without a published per-market result"),
        row(*["---"] * 9)]


def cell(v):
    return f"{v['share']} ({v.get('pairs', '')} pairs, {v['accounts']} accounts)" if "pairs" in v else f"{v['share']} ({v['accounts']} accounts)"


for label, block in verdict["variants"].items():
    out.append(row(label, *[cell(block[key]) for key in ("tolerance_0.001", "tolerance_0.01", "tolerance_0.10", "mean_of_account_shares", "neg_risk_markets",
                                                              "markets_no_development_account_holds", "pairs_the_chain_transfers_do_not_settle_alone",
                                                              "pairs_without_a_published_per_market_result")]))
out += ["", "Resolved pairs by flag set by the package (one pair is counted under each of its flags):", "", row("set", "flag", "labels"), row(*["---"] * 3)]
for label, block in verdict["variants"].items():
    for flag, kinds in block["resolved_pairs_by_package_flag"].items():
        out.append(row(label, flag, ", ".join(f"{kind} {count}" for kind, count in kinds.items())))
for name, blocks in summary["methods"].items():
    for label, b in blocks.items():
        if label != stratum and name == "phi_exact":
            out += ["", f"Stratum `{label}`, exact mode: {b['accounts_with_resolved_pairs']} accounts with resolved pairs, {b['EXACT']} of {b['resolved']} within one cent, "
                    f"{b['silent_error']} wrong without a warning, holdings equal on {b['inventory_match']} of {b['pairs']} pairs "
                    f"({b['inventory_match_when_holding']} of the {b['pairs_holding_something']} the chain holds)."]
out.append("")

# 5. Predictions of the audits against what is observed
wrong_holdings, wrong_pnl = {}, {}
with gzip.open(folder / "pairs.jsonl.gz", "rt") as f:
    for line in f:
        r = json.loads(line)
        if r["method"] != "phi_exact":
            continue
        if r.get("inventory_match") is False:
            wrong_holdings[r["account"]] = wrong_holdings.get(r["account"], 0) + 1
        if r.get("kind") not in (None, "EXACT"):
            wrong_pnl[r["account"]] = wrong_pnl.get(r["account"], 0) + 1


def among(counts, prefixes):
    return sum(v for a, v in counts.items() if a.startswith(prefixes))


out += ["### 5. Predictions written before the run, and what is observed (exact mode, every stratum of this split)", "",
        row("defect", "predicted", "observed"), row(*["---"] * 3),
        row("D1, redemptions that leave a balance", "147 pairs with wrong holdings in four named accounts (143, 2, 1, 1); no P&L effect",
            f"{among(wrong_holdings, D1)} pairs with wrong holdings and {among(wrong_pnl, D1)} resolved pairs not within one cent in those accounts"),
        row("D2, transfers after the quiet cut", "3 pairs with wrong holdings in two named accounts, P&L wrong if the token paid",
            f"{among(wrong_holdings, D2)} pairs with wrong holdings and {among(wrong_pnl, D2)} resolved pairs not within one cent in those accounts"),
        row("everything else", "no prediction", f"{sum(wrong_holdings.values()) - among(wrong_holdings, D1 + D2)} pairs with wrong holdings in "
            f"{sum(1 for a in wrong_holdings if not a.startswith(D1 + D2))} other accounts; {sum(wrong_pnl.values()) - among(wrong_pnl, D1 + D2)} resolved pairs "
            f"not within one cent in {sum(1 for a in wrong_pnl if not a.startswith(D1 + D2))} other accounts"), ""]

# 6. Coverage and anomalies
out += ["### 6. Coverage and anomalies", "",
        f"- Accounts of the split: {summary['accounts']}; without any truth row: {len(summary['accounts_without_truth_rows'])}; accounts of the truth without "
        f"archived inputs: {len(summary['truth_accounts_without_inputs'])}; duplicate truth rows: {summary['duplicate_truth_rows']}.",
        f"- Resolved truth rows without a figure: {exact['resolved_without_a_truth_figure']}; tokens the truth could not attach to a market: {exact['unknown_market']}.",
        f"- Accounts kept out of the primary set: {len(named['accounts'])}; accounts a pre-freeze audit report names, kept in the primary set and left out by one "
        f"variant: {len(named['named_in_a_pre_freeze_audit'])} (both lists in `code/exposed_accounts.json`).", ""]

# 7. Compute time
out += ["### 7. Compute time on the machine of the run, from the archived inputs", "", row("method", "accounts", "total seconds", "median per account", "slowest account"),
        row(*["---"] * 5)]
for name, per in timing.items():
    values = sorted(per.values())
    out.append(row(name, len(values), round(sum(values), 1), round(statistics.median(values), 4), round(values[-1], 2)))
out.append("")

# 8. Deviations
amendments = sorted(p.name for p in (STUDY / "amendements").glob("*.md"))
out += ["### 8. Deviations from the plan", "", "Amendments: " + (", ".join(f"`amendements/{a}`" for a in amendments) if amendments else "none.")]
print("\n".join(out))
