"""How often a pair detector flags wallets that did not coordinate, and how often it finds a synchronisation put there on purpose.

Negative control: the real activity rows of two wallets, with every row of the second wallet moved in time by one offset
drawn from a seeded generator, more than 2 x WINDOW seconds in either direction. Each wallet keeps its own markets,
sizes, prices, transactions and the gaps between its own rows. Two buys g seconds apart before the shift are at least
|offset| - g apart after it, so no pair within WINDOW seconds stays within it, and what co-timing remains is the chance
meeting of the two rhythms. Co-timing over a longer span than the offset (a wallet buying again minutes later) can
survive a short shift. It measures the calibration of a test, not its power against real coordination.

Positive control: a negative control to which k buys of the second wallet are added, each a copy of one buy of the first
wallet on a different outcome, 0 to `spread` seconds later and in a new transaction. It bounds the power of a test for
that injected pattern only.

A detector is any function of a pair that returns (statistic, p-value); a pair is flagged when its p-value is at most
the threshold. compare_test is the null test of compare.compare_traders.
"""
import hashlib
import random

from . import compare
from .ledger import units
from .stats import binomial_tail

WINDOW = compare.NULL_WINDOW  # the window of the null test that compare.py reports


def clopper_pearson(k, n, level=0.95):
    """Exact (Clopper-Pearson) interval of a proportion of k in n, found by bisection on the binomial tail."""
    if not 0 <= k <= n or n < 1:
        raise ValueError("need 0 <= k <= n and n >= 1")
    alpha = (1 - level) / 2

    def solve(above):
        low, high = 0.0, 1.0
        for _ in range(60):
            mid = (low + high) / 2
            low, high = (mid, high) if above(mid) else (low, mid)
        return (low + high) / 2

    lower = 0.0 if k == 0 else solve(lambda p: binomial_tail(k, n, p) < alpha)
    upper = 1.0 if k == n else solve(lambda p: 1 - binomial_tail(k + 1, n, p) > alpha)
    return lower, upper


def shifted(rows, offset):
    """Copies of the rows with every timestamp moved by offset seconds."""
    return [{**row, "timestamp": row["timestamp"] + offset} for row in rows]


def negative_controls(rows, pairs, seed, low, high):
    """For each (a, b) of pairs, a control pair whose b rows are shifted by a seeded offset of low to high seconds, either sign."""
    if not 2 * WINDOW < low <= high:
        raise ValueError(f"the shift must exceed twice the {WINDOW}-second window: need {2 * WINDOW} < low <= high")
    rng, out = random.Random(seed), []
    for a, b in pairs:
        offset = rng.randint(low, high) * rng.choice((-1, 1))
        out.append({"a": a, "b": b, "seed": seed, "offset_s": offset, "rows": {a: rows[a], b: shifted(rows[b], offset)}})
    return out


def anchors(pair):
    """Buys of a, one per outcome, that compare.py's null test would use: priced in (0, 1] and in no transaction of b."""
    theirs = {row["transaction_hash"].lower() for row in pair["rows"][pair["b"]] if row.get("transaction_hash")}
    found = {}
    for row in pair["rows"][pair["a"]]:
        key = (row.get("condition_id"), row.get("outcome_index"))
        if (row.get("type") == "TRADE" and row.get("side") == "BUY" and key not in found
                and row["transaction_hash"].lower() not in theirs and 0 < units(row.get("usdc_size") or 0) <= units(row.get("size") or 0)):
            found[key] = row
    return [found[key] for key in sorted(found, key=lambda k: (k[0], str(k[1])))]


def inject(pair, k, spread, seed):
    """The pair with k buys added to b, each copying a's buy of a different outcome 0 to spread seconds later, in a new transaction."""
    usable, rng = anchors(pair), random.Random(seed)
    if k > len(usable):
        raise ValueError(f"{pair['a']} has {len(usable)} outcomes to synchronise on, {k} asked")
    added = []
    for n, row in enumerate(rng.sample(usable, k)):
        tx = "0x" + hashlib.sha256(f"{seed}:{pair['a']}:{pair['b']}:{n}".encode()).hexdigest()
        added.append({**row, "proxy_wallet": pair["b"], "timestamp": row["timestamp"] + rng.randint(0, spread), "transaction_hash": tx})
    return {**pair, "injected": k, "spread_s": spread, "injection_seed": seed,
            "rows": {**pair["rows"], pair["b"]: pair["rows"][pair["b"]] + added}}


def measure(detector, pairs, threshold):
    """Statistic, p-value and flag of every pair, and the number flagged at p <= threshold with its rate and exact 95% interval."""
    results = []
    for pair in pairs:
        statistic, p = detector(pair)
        results.append({**{key: value for key, value in pair.items() if key != "rows"}, "statistic": statistic, "p_value": p,
                        "flagged": p <= threshold})
    flagged = sum(r["flagged"] for r in results)
    return {"threshold": threshold, "pairs": len(results), "flagged": flagged, "rate": flagged / len(results) if results else None,
            "interval_95": list(clopper_pearson(flagged, len(results))) if results else None, "results": results}


class _Archive:
    """The smallest reader compare_traders accepts: the rows of a pair, read to the end."""

    def __init__(self, rows):
        self.rows = rows

    def activity(self, wallet, max_rows):
        return {"rows": self.rows[wallet], "complete": True, "pages": 1}


def compare_test(pair):
    """(co-timed wallet pairs, p-value) of the null test that compare.compare_traders runs on the pair's rows."""
    null = compare.compare_traders(_Archive(pair["rows"]), [pair["a"], pair["b"]])["co_timing_null"]
    if not null["available"]:
        raise RuntimeError(null["reason"])
    return null["observed_pairs"], null["p_value"]
