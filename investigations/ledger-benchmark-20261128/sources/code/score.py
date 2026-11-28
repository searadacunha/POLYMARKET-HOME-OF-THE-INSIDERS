"""Scoring rules of the benchmark, shared by the evaluation and by its synthetic controls.

A pair is one account and one market of the truth table. A method's result for a pair is
{"net": Fraction or None, "flags": [...], "inventory": {outcome name: units of 1e-6}, "sets": units} or None.

Two kinds of figures come out, and they do not carry the same weight of evidence:
  - pooled shares weigh an account by its pairs. A few accounts hold most pairs, so these shares describe those
    accounts above all. The range given with them is a resampling range, not a confidence interval.
  - per-account figures (how many accounts have at least one wrong figure) weigh every account once. Their interval
    is an exact binomial interval, and it is the only one here that keeps its level when errors cluster by account.
"""
import collections
import math
import random
from fractions import Fraction

CENT = Fraction(1, 100)
SEED, DRAWS = 20261127, 10_000
KINDS = ("EXACT", "OFF", "NOT_VALUED", "MISSING")
# Flags that tell the reader the figure of the market may be wrong. The other flags only say what was done (a conversion
# placed, a transaction booked from the chain): a wrong figure that carries only those is counted as a silent error.
WARNINGS = {"API_AMOUNTS_MAY_BE_GROSS_OF_FEES", "CONVERSION_INVENTORY_NOT_RECONSTRUCTED", "IN_A_CONVERTED_NEG_RISK_EVENT",
            "MERGE_OF_SHARES_NOT_SEEN_IN_ROWS", "CONVERTED_MORE_THAN_HELD", "OUTCOME_NOT_IN_CATALOGUE", "TRADE_ROW_WITHOUT_SIDE_OR_TOKEN"}


def outcome_key(name):
    """An outcome name reduced to its letters and digits: the two public sources do not write apostrophes alike."""
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def inventory_of(text):
    """'Yes:1.500000;No:0.250000' of the truth table as {outcome key: units}."""
    out = {}
    for item in filter(None, text.split(";")):
        name, value = item.rsplit(":", 1)
        out[outcome_key(name)] = round(float(value) * 1_000_000)
    return out


def same_inventory(want, got):
    """True when the method holds exactly what the chain holds, outcome by outcome. A complete set counts on every
    outcome the truth names and the method does not list."""
    if got is None:
        return not any(want.values())
    held = {outcome_key(n): q for n, q in got["inventory"].items()}
    if got["sets"] and len(set(want) | set(held)) < 2:   # a set is one share of each outcome: with one name it cannot be compared
        return False
    names = set(want) | {n for n, q in held.items() if q}
    return all(want.get(n, 0) == held.get(n, got["sets"] if n in want else 0) for n in names)


def classify(truth_net, got):
    """(kind, warned, absolute difference or None) of one resolved pair. The tolerance is one cent, inclusive."""
    if got is None:
        return "MISSING", False, None
    warned = bool(set(got["flags"]) & WARNINGS)
    if got["net"] is None:
        return "NOT_VALUED", warned, None
    diff = abs(Fraction(got["net"]) - Fraction(truth_net))
    return ("EXACT" if diff <= CENT else "OFF"), warned, diff


def account_counts(truth_rows, results, failed=False):
    """Counters of one method on one account, and one line per pair. truth_rows: {market: row of the truth table}.
    `failed`: the method raised on this account; it then matches no holding, not even an empty one."""
    c, lines, error = collections.Counter(), [], Fraction(0)
    for market, t in truth_rows.items():
        got = results.get(market)
        line = {"market": market, "status": t["status"], "neg_risk": t.get("neg_risk")}
        if t["status"] == "UNKNOWN_MARKET":   # the truth holds a token it could not attach to a market: there is no pair to compare
            c["unknown_market"] += 1
        else:
            want = inventory_of(t["remaining_inventory"])
            match = not failed and same_inventory(want, got)
            c["pairs"] += 1
            c["inventory_match"] += match
            c["pairs_holding_something"] += any(want.values())
            c["inventory_match_when_holding"] += match and any(want.values())
            line["inventory_match"] = match
        try:
            stated = t["status"] == "RESOLVED" and Fraction(t["net_position_pnl"]) is not None
        except (TypeError, ValueError, ZeroDivisionError):
            stated = False
            c["resolved_without_a_truth_figure"] += 1   # the truth itself states no result for this market: nothing to compare
        if stated:
            kind, warned, diff = classify(t["net_position_pnl"], got)
            c["resolved"] += 1
            c[kind] += 1
            c["warned"] += warned
            c["warned_exact"] += warned and kind == "EXACT"
            c["silent_error"] += kind == "OFF" and not warned
            c["warned_error"] += kind == "OFF" and warned
            error += diff or 0
            line.update(kind=kind, flags=got["flags"] if got else None, truth_flags=t["flags"],
                        abs_diff=None if diff is None else str(diff.limit_denominator(10 ** 9)))
        lines.append(line)
    extra = [m for m in results if m not in truth_rows]
    c["extra_markets"] = len(extra)
    c["extra_markets_with_a_result"] = sum(1 for m in extra if results[m]["net"] not in (None, 0))
    return {**c, "abs_error_on_valued": f"{float(error):.6f}"}, lines


def share(rows, key, base="resolved"):
    total = sum(r.get(base, 0) for r in rows)
    return (sum(r.get(key, 0) for r in rows) / total) if total else None


def resampled_range(rows, key, base="resolved", draws=DRAWS, seed=SEED):
    """2.5th and 97.5th percentiles of a pooled share when accounts are redrawn with replacement.

    It shows how much the share depends on which accounts are in the set. It is not a 95 % confidence interval: when a
    few accounts hold the pairs or the errors it is too narrow, and when no error is observed it is a single point.
    """
    rows = [r for r in rows if r.get(base)]
    if not rows:
        return None
    rng = random.Random(seed)
    found = sorted(x for x in (share([rows[rng.randrange(len(rows))] for _ in rows], key, base) for _ in range(draws)) if x is not None)
    if not found:
        return None
    return [round(found[int(0.025 * len(found))], 6), round(found[int(0.975 * len(found)) - 1], 6)]


def binomial_interval(k, n, level=0.95):
    """Exact (Clopper-Pearson) interval of a proportion k of n, by bisection on the binomial tail. None when n is 0."""
    if not n:
        return None
    alpha = (1 - level) / 2

    def tail(p, low):   # P(X <= low) for X binomial(n, p)
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(low + 1))

    def solve(target, low):   # p at which tail(p, low) == target; tail decreases with p
        a, b = 0.0, 1.0
        for _ in range(60):
            mid = (a + b) / 2
            a, b = (mid, b) if tail(mid, low) > target else (a, mid)
        return (a + b) / 2

    lower = 0.0 if k == 0 else solve(1 - alpha, k - 1)
    upper = 1.0 if k == n else solve(alpha, k)
    return [round(lower, 6), round(upper, 6)]


def kish(rows, base="resolved"):
    """Effective number of accounts behind a share weighted by `base`: (sum n)^2 / sum n^2."""
    sizes = [r.get(base, 0) for r in rows if r.get(base)]
    return round(sum(sizes) ** 2 / sum(n * n for n in sizes), 1) if sizes else None


def per_account(rows, wrong):
    """Accounts with at least one wrong figure, their exact interval, who holds the errors, and what a share becomes
    when each account is left out in turn. `wrong` maps a row of counters to its number of wrong figures."""
    rows = [r for r in rows if r.get("resolved")]
    errors = sorted((wrong(r) for r in rows), reverse=True)
    total, pairs = sum(errors), sum(r["resolved"] for r in rows)
    with_error = sum(1 for e in errors if e)
    left_out = [1 - (total - wrong(r)) / (pairs - r["resolved"]) for r in rows if pairs - r["resolved"]]
    return {"accounts_with_resolved_pairs": len(rows), "accounts_with_at_least_one": with_error,
            "share_of_accounts": round(with_error / len(rows), 6) if rows else None,
            "share_of_accounts_exact_interval_95": binomial_interval(with_error, len(rows)),
            "largest_holder_share_of_them": round(errors[0] / total, 4) if total else None,
            "two_largest_holders_share_of_them": round(sum(errors[:2]) / total, 4) if total else None,
            "correct_share_leaving_each_account_out": [round(min(left_out), 6), round(max(left_out), 6)] if left_out else None}


def block(rows):
    """Figures of one method on one stratum, from its per-account counters."""
    held = [r for r in rows if r.get("pairs")]
    out = {"accounts": len(rows), "accounts_with_pairs": len(held), "accounts_with_resolved_pairs": sum(1 for r in held if r.get("resolved")),
           "pairs": sum(r["pairs"] for r in held), "resolved": sum(r.get("resolved", 0) for r in held),
           "kish_accounts_resolved": kish(held), "kish_accounts_pairs": kish(held, "pairs")}
    for key in KINDS + ("silent_error", "warned_error", "warned", "warned_exact"):
        out[key] = sum(r.get(key, 0) for r in held)
        out[key + "_share"] = None if share(held, key) is None else round(share(held, key), 6)
    out["EXACT_share_resampled_range"] = resampled_range(held, "EXACT")
    out["silent_error_share_resampled_range"] = resampled_range(held, "silent_error")
    out["not_exact_by_account"] = per_account(held, lambda r: r["resolved"] - r.get("EXACT", 0))
    out["silent_error_by_account"] = per_account(held, lambda r: r.get("silent_error", 0))
    for key, base in (("inventory_match", "pairs"), ("inventory_match_when_holding", "pairs_holding_something")):
        out[key] = sum(r.get(key, 0) for r in held)
        out[base] = sum(r.get(base, 0) for r in held)
        out[key + "_share"] = None if share(held, key, base) is None else round(share(held, key, base), 6)
    out["inventory_match_share_resampled_range"] = resampled_range(held, "inventory_match", "pairs")
    out["abs_error_on_valued_total"] = f"{sum(float(r.get('abs_error_on_valued', 0)) for r in held):.6f}"
    for key in ("extra_markets", "extra_markets_with_a_result", "unknown_market", "resolved_without_a_truth_figure", "exceptions"):   # every account
        out[key] = sum(r.get(key, 0) for r in rows)
    return out
