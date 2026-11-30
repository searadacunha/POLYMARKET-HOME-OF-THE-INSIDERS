#!/usr/bin/env python3
"""Adversarial review of the `head` snapshot (amendment 003, change 2).

  head_review.py inputs   writes self/review/head-input-<k>.json: every head row that rests on evidence added or changed
                          since dc96e27 and stands at tier 2 or more, split in two halves by category.
  head_review.py apply    applies self/review/head-refute-<k>/result.json (tiers can only be kept or lowered) and writes
                          self/scores/head_reviewed.json.
Nothing is scored here.
"""
import glob
import json
import sys
from pathlib import Path

MISSION = Path(__file__).resolve().parents[1]
RUBRIC = json.loads((Path.home() / "Projects/Polymarket-capability-matrix-study-20261127/rubric.json").read_text())
TEXT = {s["id"]: s["text"] for c in RUBRIC["categories"] for s in c["subs"]}


def inputs():
    merged = json.loads((MISSION / "self/scores/head_merged.json").read_text())
    rows = [{"sub": r["sub"], "text": TEXT[r["sub"]], "tier": r["tier"], "tier_reviewed_at_dc96e27": r["tier_at_dc96e27_reviewed"],
             "evidence": r.get("evidence") or [], "test_or_run": r.get("test_or_run") or "", "validation": r.get("validation") or "",
             "why_not_higher": r.get("why_not_higher") or "", "new_evidence_files": r.get("new_evidence_files") or []}
            for r in merged["rows"] if r["basis"].startswith("scored at head") and r["tier"] >= 2]
    half = (len(rows) + 1) // 2
    for k, part in enumerate((rows[:half], rows[half:]), 1):
        (MISSION / f"self/review/head-input-{k}.json").write_text(json.dumps({"commit": merged["commit"], "rows": part}, indent=1) + "\n")
        print(f"head-input-{k}: {len(part)} rows, {sum(1 for r in part if r['tier'] > r['tier_reviewed_at_dc96e27'])} above their reviewed tier of dc96e27")


def apply():
    merged = json.loads((MISSION / "self/scores/head_merged.json").read_text())
    rows = {r["sub"]: r for r in merged["rows"]}
    due = {r["sub"] for r in merged["rows"] if r["basis"].startswith("scored at head") and r["tier"] >= 2}
    seen, lowered = set(), []
    for path in sorted(glob.glob(str(MISSION / "self/review/head-refute-*/result.json"))):
        done = json.loads(Path(path).read_text())
        for r in done["rows"]:
            row = rows[r["sub"]]
            if r["tier_after"] > r["tier_before"] or r["tier_before"] != row["tier"]:
                raise SystemExit(f"{path}: bad review of {r['sub']} ({r['tier_before']} -> {r['tier_after']}, row at {row['tier']})")
            seen.add(r["sub"])
            if r["tier_after"] < row["tier"]:
                lowered.append((r["sub"], row["tier"], r["tier_after"]))
                row.update(tier_before=row["tier"], tier=r["tier_after"], reviewer=done["reviewer"], reason=r["reason"])
    missing = sorted(due - seen)
    if missing:
        raise SystemExit(f"rows not reviewed: {missing}")
    (MISSION / "self/scores/head_reviewed.json").write_text(json.dumps(merged, indent=1) + "\n")
    print(f"{len(seen)} head rows reviewed, {len(lowered)} lowered:", " ".join(f"{s}:{a}->{b}" for s, a, b in lowered))


if __name__ == "__main__":
    {"inputs": inputs, "apply": apply}[sys.argv[1]]()
