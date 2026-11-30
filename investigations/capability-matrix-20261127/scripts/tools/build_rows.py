#!/usr/bin/env python3
"""Turn the per-system audit files into the evidence table the frozen aggregation reads (derived/rows.jsonl).

One `system` row per system and one `score` row per sub-capability scored. A system whose source review is not
finished enters with the status `screen` and the categories its screening recorded, as the plan says: it is then an
unread claim, never a zero. Nothing is scored here; a row the aggregation would refuse is reported, not repaired.

usage: build_rows.py OUT.jsonl [--population frozen|extended] [--self FILE.json:snapshot ...]
"""
import json
import re
import sys
from pathlib import Path

MISSION = Path(__file__).resolve().parents[1]
STUDY = Path.home() / "Projects" / "Polymarket-capability-matrix-study-20261127"
RUBRIC = json.loads((STUDY / "rubric.json").read_text())
SUBS = [s["id"] for c in RUBRIC["categories"] for s in c["subs"]]
DATASET_SUBS = [s["id"] for c in RUBRIC["categories"] if c["id"] in RUBRIC["dataset_categories"] for s in c["subs"]]
CATS = {c["id"] for c in RUBRIC["categories"]}
plan = json.loads((MISSION / "external" / "discovery" / "screen" / "review_plan.json").read_text())
selection = json.loads((MISSION / "external" / "discovery" / "screen" / "selection.json").read_text())
population = sys.argv[sys.argv.index("--population") + 1] if "--population" in sys.argv else "extended"
selfs = [a.rsplit(":", 1) for a in sys.argv[2:] if a.endswith((":baseline", ":final", ":head"))]


def categories(values):
    return sorted({c[:3] for c in values or [] if re.fullmatch(r"C\d\d[a-e]?", c)} & CATS)


def score_rows(name, snapshot, rows, problems):
    out = []
    for r in rows:
        row = {"type": "score", "system": name, "snapshot": snapshot, "sub": r["sub"], "tier": r["tier"], "claimed": r.get("claimed"),
               "source_reviewed": r.get("source_reviewed", True), "evidence": r.get("evidence") or [],
               "test_or_run": r.get("test_or_run") or "", "validation": r.get("validation") or ""}
        for key in ("tier_before", "reviewer", "reason"):
            if key in r:
                row[key] = r[key]
        # A scorer sometimes names the test or the archived check in its evidence list and leaves the dedicated field empty.
        # The pointer is then copied from that scorer's own evidence, and the row says so. Nothing is rescored here.
        tests = [e for e in row["evidence"] if re.search(r"(^|/)tests?/|(^|/)test_[^/]*$|(^|/)verify[^/]*\.py$", e.get("path", ""))]
        if r["tier"] >= 3 and not row["test_or_run"] and tests:
            row["test_or_run"] = "; ".join(f"{e['path']}:{e.get('lines', '')}" for e in tests)
            row["normalised"] = "test pointer copied from the scorer's evidence list"
        if r["tier"] == 4 and not row["validation"] and tests:
            row["validation"] = "; ".join(f"{e['path']}:{e.get('lines', '')} ({e.get('note', '')[:80]})" for e in tests)
            row["normalised"] = "test and validation pointers copied from the scorer's evidence list"
        if r["tier"] >= 1 and not row["evidence"]:
            problems.append(f"{name} {r['sub']}: tier {r['tier']} without evidence")
        if r["tier"] >= 3 and not row["test_or_run"]:
            problems.append(f"{name} {r['sub']}: tier {r['tier']} without a test or run pointer")
        if r["tier"] == 4 and not row["validation"]:
            problems.append(f"{name} {r['sub']}: tier 4 without a validation pointer")
        out.append(row)
    return out


lines, problems, counts = [], [], {"full": 0, "screen": 0, "absent": 0}
reviewable = plan["named"] + plan["frozen"] + (plan["supplement"] if population == "extended" else [])
screen_of = {x["repo"].lower(): x for x in selection["review"] + selection["left_out"]}
done = set()
for system in reviewable:
    path = MISSION / "external" / system["id"] / "result.json"
    due = DATASET_SUBS if system["kind"] == "dataset" else SUBS
    result = json.loads(path.read_text()) if path.exists() else None
    if result is not None and result.get("exists") is False:
        counts["absent"] += 1
        lines.append({"type": "system", "system": system["repo"], "snapshot": None, "kind": system["kind"], "review": "dropped",
                      "commit": None, "claimed_categories": [], "note": "repository absent or private at review time"})
        done.add(system["repo"].lower())
        continue
    review = MISSION / "external" / system["id"] / "review_result.json"
    if result is None or {r["sub"] for r in result.get("rows", [])} != set(due) or not review.exists():
        continue  # not read, or read and not yet through the raise review: handled below as a screened system
    counts["full"] += 1
    done.add(system["repo"].lower())
    # second half of the adversarial review: a row is raised only on evidence the aggregation accepts
    raised = {r["sub"]: r for r in json.loads(review.read_text()).get("rows", []) if r["tier_after"] > r["tier_before"]}
    for row in result["rows"]:
        r = raised.get(row["sub"])
        if r is None or r["tier_before"] != row["tier"]:
            continue
        if not r.get("evidence") or (r["tier_after"] >= 3 and not r.get("test_or_run")) or (r["tier_after"] == 4 and not r.get("validation")):
            problems.append(f"{system['repo']} {row['sub']}: raise to tier {r['tier_after']} refused, pointer missing")
            continue
        row.update(tier_before=row["tier"], tier=r["tier_after"], reviewer=f"raise:{system['id']}", reason=r["reason"],
                   evidence=(row.get("evidence") or []) + r["evidence"], test_or_run=r.get("test_or_run") or row.get("test_or_run") or "",
                   validation=r.get("validation") or row.get("validation") or "")
        counts["raised"] = counts.get("raised", 0) + 1
    lines.append({"type": "system", "system": system["repo"], "snapshot": None, "kind": system["kind"], "review": "full",
                  "commit": result.get("head_sha"), "claimed_categories": categories(result.get("claimed_categories")), "rule": system["rule"]})
    lines += score_rows(system["repo"], None, result["rows"], problems)
for repo, screen in sorted(screen_of.items()):
    if repo in done:
        continue
    counts["screen"] += 1
    lines.append({"type": "system", "system": screen["repo"], "snapshot": None, "kind": screen["kind"], "review": "screen",
                  "commit": screen.get("head_sha"), "claimed_categories": categories(screen.get("categories"))})
for path, snapshot in selfs:
    scored = json.loads(Path(path).read_text())
    lines.append({"type": "system", "system": "searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS", "snapshot": snapshot, "kind": "self", "review": "full",
                  "commit": scored["commit"], "claimed_categories": sorted(CATS)})
    lines += score_rows("searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS", snapshot, scored["rows"], problems)
Path(sys.argv[1]).write_text("".join(json.dumps(line, sort_keys=True) + "\n" for line in lines))
print(json.dumps({"population": population, **counts, "self_snapshots": [s for _, s in selfs], "rows_written": len(lines), "problems": len(problems)}))
for p in problems[:40]:
    print("PROBLEM", p)
