#!/usr/bin/env python3
"""Re-check the capability study offline, from the files of this repository.

1. The four frozen files (plan, rubric, aggregation code, control report) still have the hashes of sources/PROTOCOL.lock.
2. The controls of the frozen aggregation code pass.
3. For both populations, the frozen aggregation code run on the published evidence table gives the published verdicts.
4. The three robustness variants of the plan, recomputed here, give the published counts.
5. The verdict table of results/results.md shows the same counts.

It checks that the published verdicts follow from the published rows by the frozen rules. It does not check the rows:
a tier is a reader's judgement, and each row carries the pointer from which it can be judged again.

usage: verify.py     (exit 0 only when every check holds; standard library only, no network)
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
INVESTIGATION = HERE.parent
SOURCES = INVESTIGATION / "sources"
ORDER = ("FIRST", "LEAD_NOT_ROBUST", "TIED", "BEHIND")
COMMITS = {"baseline": "f1bdbbc", "final": "dc96e27", "head": "ecbc685"}


def frozen_module():
    spec = importlib.util.spec_from_file_location("ana_10_aggregate", SOURCES / "code" / "ana_10_aggregate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def counts(verdict):
    return [verdict["counts"][k] for k in ORDER]


def variants(agg, lines, named):
    """{snapshot: {variant: [FIRST, LEAD_NOT_ROBUST, TIED, BEHIND]}} for the three variants of the plan."""
    rows = [json.loads(line) for line in lines]
    plan = agg.aggregate(*agg.load(lines))[1]
    five = agg.aggregate(*agg.load([json.dumps(r) for r in rows if r["system"] in named or r.get("kind") == "self"
                                    or (r["type"] == "score" and r["snapshot"] is not None)]))[1]
    capped = agg.aggregate(*agg.load([json.dumps({**r, "tier": min(r["tier"], 3)} if r["type"] == "score" else r) for r in rows]))[1]
    out = {}
    for snap, v in plan.items():
        no_optimistic = dict.fromkeys(ORDER, 0)
        for c in v["categories"].values():
            gap = c["self"] - c["best_rival_base"]
            no_optimistic["FIRST" if gap >= agg.DELTA else "BEHIND" if -gap >= agg.DELTA else "TIED"] += 1
        out[snap] = {"plan": counts(v), "a_named_five_only": counts(five[snap]), "b_no_optimistic_adjustment": [no_optimistic[k] for k in ORDER],
                     "c_tier4_counted_as_3": counts(capped[snap])}
    return out


def main():
    problems, report = [], {}
    lock = json.loads((SOURCES / "PROTOCOL.lock").read_text())
    for rel, expected in lock["fichiers"].items():
        if hashlib.sha256((SOURCES / rel).read_bytes()).hexdigest() != expected:
            problems.append(f"{rel} differs from the lock")
    report["frozen_files_identical_to_the_lock"] = len(lock["fichiers"]) - len(problems)
    agg = frozen_module()
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        failed = agg.selftest()
    report["controls_of_the_aggregation"] = printed.getvalue().strip().splitlines()[-1]
    if failed:
        problems.append("a control of the frozen aggregation fails")
    named = {x["repo"] for x in json.loads((INVESTIGATION / "results" / "collection" / "review_plan.json").read_text())["named"]}
    results = (INVESTIGATION / "results" / "results.md").read_text()
    for population, label in (("frozen", "the 30 systems of the plan"), ("extended", "extended population")):
        folder = SOURCES / "derived" / population
        lines = [line for line in (folder / "rows.jsonl").read_text().splitlines() if line.strip()]
        systems, scores = agg.load(lines)
        verdicts = json.loads(json.dumps(agg.aggregate(systems, scores)[1], sort_keys=True))
        if verdicts != json.loads((folder / "verdict.json").read_text()):
            problems.append(f"{population}: the verdicts recomputed from rows.jsonl differ from verdict.json")
        published = json.loads((folder / "variants.json").read_text())["snapshots"]
        recomputed = variants(agg, lines, named)
        for snap, block in recomputed.items():
            for key, value in block.items():
                if [published[snap][key][k] for k in ORDER] != value:
                    problems.append(f"{population} {snap} {key}: recomputed {value}, published {[published[snap][key][k] for k in ORDER]}")
            row = f"| {snap}, {label} | `{COMMITS[snap]}` | " + " | ".join(str(n) for n in block["plan"]) + f" | {verdicts[snap]['overall']} |"
            if row not in results:
                problems.append(f"results.md does not show the row: {row}")
        report[population] = {"systems_read_in_full": sum(1 for s in systems.values() if s["review"] == "full" and s["kind"] != "self"),
                              "systems_at_screen_level": sum(1 for s in systems.values() if s["review"] == "screen"),
                              "score_rows": len(scores), "verdicts": {snap: {"counts_first_lead_tied_behind": block["plan"], "overall": verdicts[snap]["overall"]}
                                                                      for snap, block in recomputed.items()}}
    report["problems"] = problems
    print(json.dumps(report, indent=1))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
