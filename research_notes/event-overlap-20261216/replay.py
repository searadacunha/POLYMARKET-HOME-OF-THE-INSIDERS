"""Sensitivity of the historical alert recount to event weights and decision time.

Run directly from any directory. Reads one hash-pinned public file, emits JSON,
and never writes to the original study or registry.
"""
import hashlib
import json
import math
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean

SOURCE = Path(__file__).resolve().parents[2] / "edge_research/data/historical_alerts.jsonl"
EXPECTED = "f2a9462f1ed16c0a69d103aeaba221920b6083dd541339804bd8a29b956a6949"
C2 = "C2_DORMANT_REACTIVATION"
SEED = 20261216
DRAWS = 10000


def validate(rows):
    seen = set()
    for r in rows:
        key = r["event"], r["class"]
        if not all(isinstance(s, str) and s for s in key) or key in seen:
            raise ValueError("missing or repeated event within class")
        seen.add(key)
        if r["population"] not in {"discovery_info", "validation_info", "validation_public_process"}:
            raise ValueError("unknown cohort")
        if type(r["win"]) is not int or r["win"] not in (0, 1) or type(r["t"]) is not int or r["t"] < 0:
            raise ValueError("bad outcome or clock")
        for field in ("price", "hours_before_real_close"):
            v = r[field]
            if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
                raise ValueError(field)
        if r["price"] > 1:
            raise ValueError("bad probability")


def partition(rows):
    validate(rows)
    discovery = [r for r in rows if r["population"] == "discovery_info"]
    val = [r for r in rows if r["population"].startswith("validation_")]
    if not discovery or not val:
        raise ValueError("missing cohort")
    if {r["event"] for r in discovery} & {r["event"] for r in val}:
        raise ValueError("event in both cohorts")
    # Conservative rounding plus a whole-day embargo. The close is a proxy
    # inferred from rounded archived hours, not the label's arrival time.
    cutoff = math.ceil(max(r["t"] + 3600 * r["hours_before_real_close"] for r in discovery)) + 86400
    early = {r["event"] for r in val if r["t"] <= cutoff}
    late = [r for r in val if r["event"] not in early]
    return val, late, cutoff


def upper_tail(prices, wins):
    """Pr(sum >= wins) under independent Bernoulli draws at the quoted prices."""
    pmf = [1.0]
    for p in prices:
        pmf.append(0.0)
        for k in range(len(pmf) - 1, 0, -1):
            pmf[k] = pmf[k] * (1 - p) + pmf[k - 1] * p
        pmf[0] *= 1 - p
    return min(1.0, math.fsum(pmf[wins:]))


def adjust(cells):
    running = 0.0
    for rank, cell in enumerate(sorted(cells, key=lambda x: x["p"])):
        running = max(running, (len(cells) - rank) * cell["p"])
        cell["holm"] = min(1.0, running)


def means(groups):
    return sum(g[0] for g in groups) / sum(g[1] for g in groups), fmean(g[2] for g in groups)


def summarize(rows, draws=DRAWS):
    by_event = grouped_rows(rows)
    groups = []
    for _, records in sorted(by_event.items()):
        total = math.fsum(r["win"] - r["price"] for r in records)
        groups.append((total, len(records), total / len(records)))
    if not groups:
        return {"rows": 0, "events": 0}
    out = {"rows": len(rows), "events": len(groups),
           "mixed_outcome_events": sum(len({r["win"] for r in g}) > 1 for g in by_event.values())}
    rng = random.Random(SEED)
    boot = [means(rng.choices(groups, k=len(groups))) for _ in range(draws)]
    for i, (name, value) in enumerate(zip(("per_alert", "per_event"), means(groups))):
        vals = sorted(pair[i] for pair in boot)
        ci = [vals[int(.025 * draws)], vals[math.ceil(.975 * draws) - 1]] if len(groups) > 1 else None
        out[name] = {"excess": value, "event_bootstrap_95": ci}
    return out


def grouped_rows(rows):
    out = defaultdict(list)
    for r in rows:
        out[r["event"]].append(r)
    return out


def diagnostics(rows, draws=DRAWS):
    val, late, cutoff = partition(rows)
    classes = sorted({r["class"] for r in val})
    cells = []
    panels = {}
    for panel, sample in (("original", val), ("embargo", late)):
        panels[panel] = summarize(sample, draws)
        for name in classes:
            items = [r for r in sample if r["class"] == name]
            prices = [r["price"] for r in items]
            wins = sum(r["win"] for r in items)
            # Empty cells stay in the multiplicity family with no rejection.
            cells.append({"sample": panel, "class": name, "n": len(items), "wins": wins,
                          "excess": wins / len(items) - fmean(prices) if items else None,
                          "p": upper_tail(prices, wins) if items else 1.0})
            if name == C2:
                panels[panel]["C2"] = summarize(items, draws)
    adjust(cells)
    return {"source_rows": len(rows), "cutoff_utc": datetime.fromtimestamp(cutoff, timezone.utc).isoformat(),
            "validation_rows_at_or_before_cutoff": sum(r["t"] <= cutoff for r in val),
            "validation_rows_later_in_excluded_events": sum(r["t"] > cutoff for r in val) - len(late),
            "panels": panels, "comparisons": len(cells), "cells": cells,
            "bootstrap_draws": draws, "seed": SEED}


def main():
    data = SOURCE.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("archived alert input changed")
    result = diagnostics([json.loads(line) for line in data.splitlines()])
    print(json.dumps(result, indent=2, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
