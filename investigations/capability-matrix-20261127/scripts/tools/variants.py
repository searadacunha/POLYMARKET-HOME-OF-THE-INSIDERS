#!/usr/bin/env python3
"""Robustness variants of the frozen capability plan, computed outside the frozen files (amendment 003, change 3).

Feeds transformed rows to the frozen aggregation code and reports, for every snapshot of this repository:
  plan      the verdicts of the plan, unchanged;
  (a)       the five repositories named in the mission brief only;
  (b)       without the optimistic adjustment (O = B, so LEAD_NOT_ROBUST cannot occur);
  (c)       tier 4 counted as 3 for every system (execution evidence ignored);
and, per category, the score this repository would need for FIRST. Reported, never used to pick.

usage: variants.py ROWS.jsonl OUT_DIR
"""
import importlib.util
import json
import sys
from pathlib import Path

STUDY = Path.home() / "Projects" / "Polymarket-capability-matrix-study-20261127"
MISSION = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ana_10_aggregate", STUDY / "code" / "ana_10_aggregate.py")
agg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agg)
NAMED = {x["repo"] for x in json.loads((MISSION / "external/discovery/screen/review_plan.json").read_text())["named"]}
ORDER = ("FIRST", "LEAD_NOT_ROBUST", "TIED", "BEHIND")


def verdicts(lines):
    return agg.aggregate(*agg.load(lines))[1]


def counts(v):
    return {k: v["counts"][k] for k in ORDER} | {"overall": v["overall"]}


def main(rows_path, out_dir):
    lines = [l for l in Path(rows_path).read_text().splitlines() if l.strip()]
    rows = [json.loads(l) for l in lines]
    plan = verdicts(lines)
    named = verdicts([json.dumps(r) for r in rows if r["system"] in NAMED or "POLYMARKET-HOME" in r["system"]])
    capped = verdicts([json.dumps({**r, "tier": min(r["tier"], 3)} if r["type"] == "score" else r) for r in rows])
    out = {"systems": {"full": sum(1 for r in rows if r["type"] == "system" and r["review"] == "full" and r["kind"] != "self"),
                       "screen": sum(1 for r in rows if r["type"] == "system" and r["review"] == "screen"),
                       "dropped": sum(1 for r in rows if r["type"] == "system" and r["review"] == "dropped")}, "snapshots": {}}
    for snap, v in plan.items():
        no_opt = {k: 0 for k in ORDER}
        need = {}
        for cat, c in v["categories"].items():
            d = c["self"] - c["best_rival_base"]
            no_opt["FIRST" if d >= agg.DELTA else "BEHIND" if -d >= agg.DELTA else "TIED"] += 1
            n = len(agg.CATS[cat])
            target = c["best_rival_optimistic"] + agg.DELTA
            need[cat] = {"name": c["name"], "self": c["self"], "best_as_scored": c["best_rival_base"], "best_optimistic": c["best_rival_optimistic"],
                         "verdict": c["verdict"], "score_needed_for_FIRST": round(target, 4),
                         "tier_points_missing": max(0, -(-round((target - c["self"]) * n, 6) // 1)) if c["verdict"] != "FIRST" else 0,
                         "unread_or_optimistic_leaders": len(c["leaders_optimistic"])}
        supported = no_opt["FIRST"] >= agg.RUBRIC["overall_rule"]["first_min"] and no_opt["BEHIND"] <= agg.RUBRIC["overall_rule"]["behind_max"]
        out["snapshots"][snap] = {
            "plan": counts(v),
            "a_named_five_only": counts(named[snap]),
            "b_no_optimistic_adjustment": {**no_opt, "overall": "REFERENCE_CLAIM_SUPPORTED" if supported else "REFERENCE_CLAIM_NOT_SUPPORTED"},
            "c_tier4_counted_as_3": counts(capped[snap]),
            "categories": need,
        }
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    (out_path / "variants.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    md = [f"Systems with a full source review: {out['systems']['full']}; left at screen level: {out['systems']['screen']}; absent: {out['systems']['dropped']}.", ""]
    md += ["| Snapshot | Reading | FIRST | LEAD_NOT_ROBUST | TIED | BEHIND | Overall |", "|---|---|---:|---:|---:|---:|---|"]
    for snap, s in out["snapshots"].items():
        for key, label in (("plan", "plan (frozen rules)"), ("a_named_five_only", "(a) five named repositories only"),
                           ("b_no_optimistic_adjustment", "(b) no optimistic adjustment"), ("c_tier4_counted_as_3", "(c) tier 4 counted as 3")):
            c = s[key]
            md.append(f"| {snap} | {label} | {c['FIRST']} | {c['LEAD_NOT_ROBUST']} | {c['TIED']} | {c['BEHIND']} | {c['overall']} |")
    (out_path / "variants.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
