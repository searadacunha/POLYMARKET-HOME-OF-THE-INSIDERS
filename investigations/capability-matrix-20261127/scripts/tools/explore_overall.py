#!/usr/bin/env python3
"""EXPLORATORY analyses of amendment 002 of the capability study: overall score, sensitivity to weights, and three
readings of missing data. Reads the same rows as the frozen aggregation and uses its tier rules; changes no verdict.

usage: explore_overall.py ROWS.jsonl OUT.json
"""
import importlib.util
import json
import random
import sys
from pathlib import Path

STUDY = Path.home() / "Projects" / "Polymarket-capability-matrix-study-20261127"
spec = importlib.util.spec_from_file_location("ana_10_aggregate", STUDY / "code" / "ana_10_aggregate.py")
agg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agg)
SEED, DRAWS = 20261127, 10_000
CORE = {f"C{n:02d}" for n in list(range(1, 11)) + [12, 19, 20, 21, 22]}

systems, scores = agg.load(Path(sys.argv[1]).read_text(encoding="utf-8").splitlines())


def cells(key, system, reading):
    """{category: score} of one system under one reading of missing data: as_scored, optimistic or ceiling."""
    out = {}
    for cat, subs in agg.CATS.items():
        pairs = [agg.tiers(system, key, sub, scores) for sub in subs]
        values = [p[0] if reading == "as_scored" else p[1] for p in pairs]
        unread = system["kind"] != "self" and system["review"] in ("screen", "dropped") and cat in system.get("claimed_categories", [])
        if reading == "ceiling" and unread:
            values = [4] * len(subs)   # not an estimate: what a perfect unread system would score
        out[cat] = sum(values) / len(values)
    return out


def overall(by_cat, weights):
    total = sum(weights.values())
    return sum(by_cat[c] * w for c, w in weights.items()) / total


equal = {c: 1.0 for c in agg.CATS}
by_sub = {c: float(len(subs)) for c, subs in agg.CATS.items()}          # equal weight per sub-capability
core = {c: (2.0 if c in CORE else 1.0) for c in agg.CATS}
ranked = {k: s for k, s in systems.items() if s["kind"] in agg.RANKED_KINDS}
reviewed = {k: s for k, s in ranked.items() if s["review"] == "full"}
selves = {k: s for k, s in systems.items() if s["kind"] == "self"}
result = {"exploratory": True, "amendment": "002-20261127.md", "systems_ranked_overall": len(reviewed), "systems_at_screen_level": len(ranked) - len(reviewed),
          "unread_systems_claiming_each_category": {c: sum(1 for s in ranked.values() if s["review"] != "full" and c in s.get("claimed_categories", [])) for c in agg.CATS},
          "snapshots": {}}
for key, me in selves.items():
    mine = cells(key, me, "as_scored")
    block = {"category_scores": {c: round(v, 4) for c, v in mine.items()}, "readings": {}, "weights": {}, "leave_one_category_out": {}}
    for reading in ("as_scored", "optimistic", "ceiling"):
        pool = reviewed if reading == "as_scored" else ranked
        rivals = {k: cells(k, s, reading) for k, s in pool.items()}
        table = sorted(((overall(v, equal), k[0]) for k, v in rivals.items()), reverse=True)
        score = overall(mine, equal)
        block["readings"][reading] = {
            "self_overall": round(score, 4), "rank_of_self": 1 + sum(1 for v, _ in table if v > score), "systems": len(table) + 1,
            "top5": [{"system": n, "overall": round(v, 4)} for v, n in table[:5]],
            "categories_where_a_rival_is_at_or_above_self": sorted(c for c in agg.CATS if any(v[c] >= mine[c] for v in rivals.values())),
            "categories_where_self_leads_by_0.25": sum(1 for c in agg.CATS if all(mine[c] - v[c] >= agg.DELTA for v in rivals.values()))}
    rivals = {k: cells(k, s, "as_scored") for k, s in reviewed.items()}
    for name, weights in (("equal_per_category", equal), ("equal_per_sub_capability", by_sub), ("investigation_categories_twice", core)):
        score = overall(mine, weights)
        block["weights"][name] = {"self_overall": round(score, 4), "rank_of_self": 1 + sum(1 for v in rivals.values() if overall(v, weights) > score),
                                  "best_rival": max(((round(overall(v, weights), 4), k[0]) for k, v in rivals.items()), default=None)}
    rng, ranks = random.Random(SEED), []
    for _ in range(DRAWS):
        draw = [rng.expovariate(1.0) for _ in agg.CATS]   # normalised exponentials are uniform on the simplex
        weights = dict(zip(agg.CATS, draw))
        score = overall(mine, weights)
        ranks.append(1 + sum(1 for v in rivals.values() if overall(v, weights) > score))
    block["weights"]["random_10000"] = {"share_first": round(sum(r == 1 for r in ranks) / DRAWS, 4), "worst_rank": max(ranks),
                                        "median_rank": sorted(ranks)[DRAWS // 2]}
    for cat in agg.CATS:
        weights = {c: (0.0 if c == cat else 1.0) for c in agg.CATS}
        score = overall(mine, weights)
        block["leave_one_category_out"][cat] = 1 + sum(1 for v in rivals.values() if overall(v, weights) > score)
    result["snapshots"][str(key[1])] = block
Path(sys.argv[2]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
print(json.dumps({s: {"overall": b["readings"]["as_scored"]["self_overall"], "rank": b["readings"]["as_scored"]["rank_of_self"],
                      "rank_optimistic": b["readings"]["optimistic"]["rank_of_self"], "rank_ceiling": b["readings"]["ceiling"]["rank_of_self"],
                      "first_under_random_weights": b["weights"]["random_10000"]["share_first"]} for s, b in result["snapshots"].items()}, indent=1))
