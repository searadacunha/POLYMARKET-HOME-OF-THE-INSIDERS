#!/usr/bin/env python3
"""Second half of the adversarial review of the frozen plan: the rows of another system that are lower than this
repository's row for the same sub-capability, in a category that system claims, are handed to a reviewer who looks
for evidence of a higher tier.

First applies the refutations of the first half to this repository's two snapshots (self/review/refute-<k>/result.json)
and writes self/scores/<snapshot>_reviewed.json. Then writes external/<id>/review_input.json for every system that
has a complete source review. Nothing is scored here.

usage: review_inputs.py
"""
import glob
import json
import re
from pathlib import Path

MISSION = Path(__file__).resolve().parents[1]
STUDY = Path.home() / "Projects" / "Polymarket-capability-matrix-study-20261127"
RUBRIC = json.loads((STUDY / "rubric.json").read_text())
TEXT = {s["id"]: s["text"] for c in RUBRIC["categories"] for s in c["subs"]}
DATASET_CATS = set(RUBRIC["dataset_categories"])

# 1. this repository after refutation
changes = {}
for path in sorted(glob.glob(str(MISSION / "self" / "review" / "refute-*" / "result.json"))):
    done = json.loads(Path(path).read_text())
    for r in done["rows"]:
        if r["tier_after"] > r["tier_before"]:
            raise SystemExit(f"{path}: a refutation cannot raise {r['snapshot']} {r['sub']}")
        changes[(r["snapshot"], r["sub"])] = (done["reviewer"], r)
ours, counts = {}, {}
for snapshot in ("baseline", "final"):
    merged = json.loads((MISSION / "self" / "scores" / f"{snapshot}_merged.json").read_text())
    lowered = 0
    for row in merged["rows"]:
        reviewer, r = changes.get((snapshot, row["sub"]), (None, None))
        if r is not None and r["tier_before"] != row["tier"]:
            raise SystemExit(f"{snapshot} {row['sub']}: the reviewer read tier {r['tier_before']}, the scorer gave {row['tier']}")
        if r is not None and r["tier_after"] < row["tier"]:
            row.update(tier_before=row["tier"], tier=r["tier_after"], reviewer=reviewer, reason=r["reason"])
            lowered += 1
        ours[row["sub"]] = max(ours.get(row["sub"], 0), row["tier"])
    (MISSION / "self" / "scores" / f"{snapshot}_reviewed.json").write_text(json.dumps(merged, indent=1) + "\n")
    counts[snapshot] = {"rows": len(merged["rows"]), "reviewed": sum(1 for s, _ in changes if s == snapshot), "lowered": lowered}
print(json.dumps({"this_repository": counts}))

# 2. the rows of the other systems that a reviewer must try to raise
total = 0
for path in sorted(glob.glob(str(MISSION / "external" / "*" / "result.json"))):
    result = json.loads(Path(path).read_text())
    if result.get("exists") is False or not result.get("rows"):
        continue
    folder = Path(path).parent
    claimed = {c[:3] for c in result.get("claimed_categories") or [] if re.fullmatch(r"C\d\d[a-e]?", c)}
    rows = [{"sub": r["sub"], "text": TEXT[r["sub"]], "tier": r["tier"], "evidence": r.get("evidence") or []}
            for r in result["rows"] if r["sub"][:3] in claimed and r["tier"] < 4]   # every row below the top tier: valid whatever this repository later scores
    (folder / "review_input.json").write_text(json.dumps({"id": folder.name, "system": result.get("system"), "url": result.get("url"),
                                                           "head_sha": result.get("head_sha"), "claimed_categories": sorted(claimed), "rows": rows}, indent=1) + "\n")
    total += len(rows)
    print(f"{folder.name}: {len(rows)} rows to review in {len(claimed)} claimed categories")
print("rows to review in all:", total)
