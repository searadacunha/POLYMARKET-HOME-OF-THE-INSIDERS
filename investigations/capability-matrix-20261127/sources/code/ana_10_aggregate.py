#!/usr/bin/env python3
"""Aggregate capability-matrix evidence rows into category scores and verdicts.

Reads the frozen rubric and a JSON Lines file of rows, writes matrix.json, verdict.json and matrix.md.
The rules are those of analysis_plan.md; nothing here is tuned after scoring. Standard library only.

usage: ana_10_aggregate.py aggregate ROWS.jsonl OUT_DIR
       ana_10_aggregate.py selftest
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUBRIC = json.loads((HERE.parent / "rubric.json").read_text(encoding="utf-8"))
SUBS = {s["id"]: c["id"] for c in RUBRIC["categories"] for s in c["subs"]}
CATS = {c["id"]: [s["id"] for s in c["subs"]] for c in RUBRIC["categories"]}
NAMES = {c["id"]: c["name"] for c in RUBRIC["categories"]}
DELTA = RUBRIC["tie_resolution"]
RANKED_KINDS = {"repository", "mcp_server"}
KINDS = RANKED_KINDS | {"dataset", "closed_platform", "self"}
REVIEWS = {"full", "category", "screen", "dropped"}


class RowError(ValueError):
    pass


def load(lines):
    """Validate rows. Returns (systems, scores) keyed by (system, snapshot)."""
    systems, scores = {}, {}
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        row = json.loads(line)
        key = (row.get("system"), row.get("snapshot"))
        if not key[0]:
            raise RowError(f"line {n}: missing system")
        if row.get("type") == "system":
            if row.get("kind") not in KINDS or row.get("review") not in REVIEWS:
                raise RowError(f"line {n}: bad kind or review for {key}")
            if key in systems:
                raise RowError(f"line {n}: system declared twice: {key}")
            unknown = set(row.get("claimed_categories", [])) - set(CATS)
            if unknown:
                raise RowError(f"line {n}: unknown categories {sorted(unknown)}")
            systems[key] = row
        elif row.get("type") == "score":
            sub, tier = row.get("sub"), row.get("tier")
            if sub not in SUBS or tier not in (0, 1, 2, 3, 4):
                raise RowError(f"line {n}: bad sub or tier for {key}")
            if tier >= 1 and not row.get("evidence"):
                raise RowError(f"line {n}: tier {tier} without evidence ({key}, {sub})")
            if tier >= 3 and not row.get("test_or_run"):
                raise RowError(f"line {n}: tier {tier} without a test or run pointer ({key}, {sub})")
            if tier == 4 and not row.get("validation"):
                raise RowError(f"line {n}: tier 4 without a validation pointer ({key}, {sub})")
            if (key, sub) in scores:
                raise RowError(f"line {n}: duplicate score ({key}, {sub})")
            scores[(key, sub)] = row
        else:
            raise RowError(f"line {n}: unknown row type")
    for (key, sub) in scores:
        if key not in systems:
            raise RowError(f"score for undeclared system {key}")
    # A missing row would count 0 without anyone having looked: a source review must cover what it says it covers.
    for key, system in systems.items():
        if system["kind"] == "self" or system["review"] == "full":
            due = list(SUBS) if system["kind"] != "dataset" else [s for c in RUBRIC["dataset_categories"] for s in CATS[c]]
        elif system["review"] == "category":
            due = [s for c in system.get("claimed_categories", []) for s in CATS[c]]
        else:
            due = []
        missing = [s for s in due if (key, s) not in scores]
        if missing:
            raise RowError(f"{key}: {len(missing)} sub-capabilities of the declared review have no row, first {missing[0]}")
    return systems, scores


def tiers(system, key, sub, scores):
    """(base, optimistic) tier of one sub-capability for one system."""
    row = scores.get((key, sub))
    if system["kind"] == "self":
        base = row["tier"] if row else 0
        return base, base
    if row is None:
        unread_claim = SUBS[sub] in system.get("claimed_categories", []) and system["review"] in ("screen", "dropped")
        return (1, 3) if unread_claim else (0, 0)
    base = row["tier"]
    if base == 2 or (base == 1 and not row.get("source_reviewed")):
        return base, 3
    return base, base


def aggregate(systems, scores):
    matrix = {}
    for key, system in systems.items():
        cells = {}
        for cat, subs in CATS.items():
            pairs = [tiers(system, key, sub, scores) for sub in subs]
            cells[cat] = {
                "base": round(sum(p[0] for p in pairs) / len(pairs), 4),
                "optimistic": round(sum(p[1] for p in pairs) / len(pairs), 4),
                "breadth": sum(1 for p in pairs if p[0] >= 2),
                "subs": len(pairs),
            }
        matrix["|".join(str(k) for k in key)] = {"kind": system["kind"], "review": system["review"],
                                                 "commit": system.get("commit"), "cells": cells}
    verdicts = {}
    for key, system in systems.items():
        if system["kind"] != "self":
            continue
        own = matrix["|".join(str(k) for k in key)]["cells"]
        cats = {}
        for cat in CATS:
            rivals = [(name, m["cells"][cat]) for name, m in matrix.items()
                      if m["kind"] in RANKED_KINDS or (m["kind"] == "dataset" and cat in RUBRIC["dataset_categories"])]
            best = max((c["base"] for _, c in rivals), default=0.0)
            optimistic = max((c["optimistic"] for _, c in rivals), default=0.0)
            score = own[cat]["base"]
            if score - optimistic >= DELTA:
                verdict = "FIRST"
            elif score - best >= DELTA:
                verdict = "LEAD_NOT_ROBUST"
            elif best - score >= DELTA:
                verdict = "BEHIND"
            else:
                verdict = "TIED"
            cats[cat] = {
                "name": NAMES[cat], "self": score, "best_rival_base": best, "best_rival_optimistic": optimistic,
                "leaders_base": sorted(n for n, c in rivals if c["base"] == best and best > 0),
                "leaders_optimistic": sorted(n for n, c in rivals if c["optimistic"] == optimistic and optimistic > 0),
                "verdict": verdict,
            }
        counts = {v: sum(1 for c in cats.values() if c["verdict"] == v)
                  for v in ("FIRST", "LEAD_NOT_ROBUST", "TIED", "BEHIND")}
        rule = RUBRIC["overall_rule"]
        supported = counts["FIRST"] >= rule["first_min"] and counts["BEHIND"] <= rule["behind_max"]
        verdicts[str(key[1])] = {"categories": cats, "counts": counts,
                                 "overall": "REFERENCE_CLAIM_SUPPORTED" if supported else "REFERENCE_CLAIM_NOT_SUPPORTED"}
    return matrix, verdicts


def markdown(matrix, verdicts):
    out = []
    for snapshot, v in verdicts.items():
        out += [f"## Snapshot `{snapshot}`: {v['overall']}", "",
                f"FIRST {v['counts']['FIRST']} · LEAD_NOT_ROBUST {v['counts']['LEAD_NOT_ROBUST']} · "
                f"TIED {v['counts']['TIED']} · BEHIND {v['counts']['BEHIND']}", "",
                "| Category | This repository | Best other (as scored) | Best other (optimistic) | Verdict | Leader(s) as scored |",
                "|---|---:|---:|---:|---|---|"]
        for cat, c in v["categories"].items():
            out.append(f"| {cat} {c['name']} | {c['self']:.2f} | {c['best_rival_base']:.2f} | "
                       f"{c['best_rival_optimistic']:.2f} | {c['verdict']} | {', '.join(c['leaders_base']) or 'none'} |")
        out.append("")
    return "\n".join(out)


def run(rows_path, out_dir):
    systems, scores = load(Path(rows_path).read_text(encoding="utf-8").splitlines())
    matrix, verdicts = aggregate(systems, scores)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "matrix.json").write_text(json.dumps(matrix, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (out / "verdict.json").write_text(json.dumps(verdicts, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (out / "matrix.md").write_text(markdown(matrix, verdicts) + "\n", encoding="utf-8")
    return matrix, verdicts


def _sys(name, kind, review="full", snapshot=None, claimed=()):
    return json.dumps({"type": "system", "system": name, "kind": kind, "review": review, "snapshot": snapshot,
                       "commit": "0" * 40, "claimed_categories": list(claimed)})


def _score(name, sub, tier, snapshot=None, reviewed=True):
    row = {"type": "score", "system": name, "snapshot": snapshot, "sub": sub, "tier": tier, "source_reviewed": reviewed}
    if tier >= 1:
        row["evidence"] = [{"path": "x.py", "lines": "1-2"}]
    if tier >= 3:
        row["test_or_run"] = "tests/test_x.py"
    if tier == 4:
        row["validation"] = "verify.py"
    return json.dumps(row)


def _fill(name, cat, tier, snapshot=None, kind="repository"):
    """Rows for every sub-capability a full review owes: `tier` in `cat`, 0 elsewhere."""
    due = CATS if kind != "dataset" else {c: CATS[c] for c in RUBRIC["dataset_categories"]}
    return [_score(name, sub, tier if c == cat else 0, snapshot) for c, subs in due.items() for sub in subs]


def selftest():
    """Synthetic controls: every verdict, every exclusion and every refusal the plan defines."""
    checks = []

    def verdict_of(lines, cat="C02", snapshot="final"):
        _, v = aggregate(*load(lines))
        return v[snapshot]["categories"][cat]["verdict"]

    me = [_sys("self", "self", snapshot="final")]
    rival = [_sys("a/b", "repository")]
    checks.append(("FIRST: self 4.00 against a rival tested at 3.00",
                   verdict_of(me + _fill("self", "C02", 4, "final") + rival + _fill("a/b", "C02", 3)) == "FIRST"))
    checks.append(("LEAD_NOT_ROBUST: self 3.00 against a rival implemented at 2.00 (optimistic 3.00)",
                   verdict_of(me + _fill("self", "C02", 3, "final") + rival + _fill("a/b", "C02", 2)) == "LEAD_NOT_ROBUST"))
    checks.append(("LEAD_NOT_ROBUST: self 3.00 against an unread README claim (base 1.00, optimistic 3.00)",
                   verdict_of(me + _fill("self", "C02", 3, "final") + [_sys("a/b", "repository", "screen", claimed=["C02"])]) == "LEAD_NOT_ROBUST"))
    checks.append(("FIRST: an unread system that does not claim the category counts 0",
                   verdict_of(me + _fill("self", "C02", 3, "final") + [_sys("a/b", "repository", "screen", claimed=["C05"])]) == "FIRST"))
    checks.append(("TIED: self 3.00 against a rival at 3.00",
                   verdict_of(me + _fill("self", "C02", 3, "final") + rival + _fill("a/b", "C02", 3)) == "TIED"))
    near = [r for r in _fill("a/b", "C02", 3) if json.loads(r)["sub"] != CATS["C02"][-1]] + [_score("a/b", CATS["C02"][-1], 4)]
    checks.append(("TIED: a difference of 0.20 is below the resolution of 0.25",
                   verdict_of(me + _fill("self", "C02", 3, "final") + rival + near) == "TIED"))
    checks.append(("BEHIND: self 2.00 against a rival at 3.00",
                   verdict_of(me + _fill("self", "C02", 2, "final") + rival + _fill("a/b", "C02", 3)) == "BEHIND"))
    checks.append(("a closed platform never enters the ranking",
                   verdict_of(me + _fill("self", "C02", 2, "final") + [_sys("vendor", "closed_platform")] + _fill("vendor", "C02", 4)) == "FIRST"))
    checks.append(("a dataset is ranked in C18",
                   verdict_of(me + _fill("self", "C18", 2, "final") + [_sys("hf/x", "dataset")] + _fill("hf/x", "C18", 4, kind="dataset"), "C18") == "BEHIND"))
    checks.append(("a dataset is not ranked outside C17 and C18",
                   verdict_of(me + _fill("self", "C02", 2, "final") + [_sys("hf/x", "dataset")] + _fill("hf/x", "C18", 4, kind="dataset")
                              + [_score("hf/x", s, 4) for s in CATS["C02"]]) == "FIRST"))
    checks.append(("a claimed tier whose source was read stays at 1 in the optimistic score",
                   verdict_of(me + _fill("self", "C02", 2, "final") + rival + _fill("a/b", "C02", 1)) == "FIRST"))
    unread = [_sys("a/b", "repository", "category", claimed=["C02"])] + [_score("a/b", s, 1, reviewed=False) for s in CATS["C02"]]
    checks.append(("a claimed tier whose source was not read counts 3 in the optimistic score",
                   verdict_of(me + _fill("self", "C02", 3, "final") + unread) == "LEAD_NOT_ROBUST"))
    checks.append(("an MCP server is ranked like a repository",
                   verdict_of(me + _fill("self", "C26", 2, "final") + [_sys("m/s", "mcp_server")] + _fill("m/s", "C26", 3), "C26") == "BEHIND"))
    partial = [_sys("a/b", "repository", "category", claimed=["C02"])] + [_score("a/b", s, 3) for s in CATS["C02"]]
    checks.append(("a category review owes rows only for the categories it claims",
                   verdict_of(me + _fill("self", "C02", 2, "final") + partial) == "BEHIND"))

    def refused(label, lines):
        try:
            load(lines)
            checks.append((label, False))
        except RowError:
            checks.append((label, True))

    for label, bad in (("tier 2 without evidence is refused", {"sub": "C02a", "tier": 2}),
                       ("tier 3 without a test or run pointer is refused", {"sub": "C02a", "tier": 3, "evidence": [1]}),
                       ("tier 4 without a validation pointer is refused", {"sub": "C02a", "tier": 4, "evidence": [1], "test_or_run": "t"}),
                       ("an unknown sub-capability is refused", {"sub": "C99z", "tier": 0})):
        refused(label, [_sys("a/b", "repository", "screen"), json.dumps({"type": "score", "system": "a/b", "snapshot": None, **bad})])
    refused("a score for an undeclared system is refused", [_score("ghost/x", "C02a", 0)])
    refused("a full review with a missing row is refused", rival + _fill("a/b", "C02", 3)[:-1])
    refused("this repository with a missing row is refused", me + _fill("self", "C02", 3, "final")[1:])
    refused("a category review missing a claimed sub-capability is refused",
            [_sys("a/b", "repository", "category", claimed=["C02"])] + [_score("a/b", s, 3) for s in CATS["C02"][1:]])

    def overall(first, behind):
        own, other = [], []
        for i, (cat, subs) in enumerate(CATS.items()):
            tier = 4 if i < first else 2 if i < first + behind else 3
            own += [_score("self", s, tier, "final") for s in subs]
            other += [_score("a/b", s, 3) for s in subs]
        return aggregate(*load(me + rival + own + other))[1]["final"]["overall"]

    checks.append(("overall: 20 FIRST and 0 BEHIND is SUPPORTED", overall(20, 0) == "REFERENCE_CLAIM_SUPPORTED"))
    checks.append(("overall: 19 FIRST and 0 BEHIND is NOT_SUPPORTED", overall(19, 0) == "REFERENCE_CLAIM_NOT_SUPPORTED"))
    checks.append(("overall: 27 FIRST and 1 BEHIND is NOT_SUPPORTED", overall(27, 1) == "REFERENCE_CLAIM_NOT_SUPPORTED"))
    checks.append(("overall: nothing above the rival is NOT_SUPPORTED", overall(0, 0) == "REFERENCE_CLAIM_NOT_SUPPORTED"))
    two = [_sys("self", "self", snapshot="baseline"), _sys("self", "self", snapshot="final")] + rival \
        + _fill("self", "C02", 1, "baseline") + _fill("self", "C02", 4, "final") + _fill("a/b", "C02", 3)
    checks.append(("two snapshots of this repository are judged separately",
                   verdict_of(two, snapshot="baseline") == "BEHIND" and verdict_of(two, snapshot="final") == "FIRST"))
    checks.append(("the rubric has 28 categories and 121 sub-capabilities", len(CATS) == 28 and len(SUBS) == 121))
    for label, ok in checks:
        print(f"{'ok  ' if ok else 'FAIL'} {label}")
    print(f"{sum(ok for _, ok in checks)}/{len(checks)} controls pass")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "selftest":
        sys.exit(selftest())
    if len(sys.argv) == 4 and sys.argv[1] == "aggregate":
        _, result = run(sys.argv[2], sys.argv[3])
        print(json.dumps({k: {"overall": v["overall"], **v["counts"]} for k, v in result.items()}, indent=1))
        sys.exit(0)
    print(__doc__)
    sys.exit(2)
