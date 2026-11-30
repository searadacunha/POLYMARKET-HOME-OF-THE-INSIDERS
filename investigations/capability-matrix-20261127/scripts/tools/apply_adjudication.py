#!/usr/bin/env python3
"""Apply the paired adjudication of amendment 003 to this repository's two reviewed snapshots.

Reads self/scores/<snapshot>_reviewed.json (after the adversarial review), self/review/paired/paired_report.json (the
sub-capabilities whose higher row cites evidence byte-identical in the other commit) and the blind adjudicators'
results. Rule (b): only where the two snapshots still differ after the adversarial review, both rows take
min(adjudicated tier, the higher of the two tiers the review left standing). Writes <snapshot>_adjudicated.json and a
table of every sub-capability of the set. Nothing is scored here.

usage: apply_adjudication.py
"""
import glob
import json
from pathlib import Path

MISSION = Path(__file__).resolve().parents[1]
paired = {r["sub"] for r in json.loads((MISSION / "self/review/paired/paired_report.json").read_text())
          if r["higher_evidence_identical_in_other_commit"]}
adjudicated = {}
for path in sorted(glob.glob(str(MISSION / "self/review/paired/adjudicate-*/result.json"))):
    for r in json.loads(Path(path).read_text())["rows"]:
        if r["sub"] in adjudicated:
            raise SystemExit(f"{r['sub']} adjudicated twice")
        adjudicated[r["sub"]] = r
missing = sorted(paired - set(adjudicated))
if missing:
    raise SystemExit(f"not adjudicated yet: {missing}")
snaps = {s: json.loads((MISSION / f"self/scores/{s}_reviewed.json").read_text()) for s in ("baseline", "final")}
rows = {s: {r["sub"]: r for r in d["rows"]} for s, d in snaps.items()}
table = []
for sub in sorted(paired):
    b, f, a = rows["baseline"][sub], rows["final"][sub], adjudicated[sub]
    entry = {"sub": sub, "scored": [b.get("tier_before", b["tier"]), f.get("tier_before", f["tier"])],
             "after_review": [b["tier"], f["tier"]], "adjudicated": a["tier"], "applied": False}
    if b["tier"] != f["tier"]:
        target = min(a["tier"], max(b["tier"], f["tier"]))
        pointers_ok = bool(a.get("evidence")) or target == 0
        if target >= 3 and not a.get("test_or_run"):
            pointers_ok = False
        if target == 4 and not a.get("validation"):
            pointers_ok = False
        if not pointers_ok:   # the aggregation refuses a tier without its pointers: fall back to the lower row
            target = min(b["tier"], f["tier"])
            entry["note"] = "adjudicator gave no pointer for that tier: the lower of the two rows is kept"
        for row in (b, f):
            if row["tier"] != target:
                row.setdefault("history", []).append({"tier": row["tier"], "reviewer": row.get("reviewer"), "reason": row.get("reason")})
                row.update(tier_before=row["tier"], tier=target, reviewer="paired-adjudication",
                           reason=f"amendment 003: evidence byte-identical in both commits; blind adjudicator gave tier {a['tier']}: {a['reason']}")
                if target > row["tier_before"]:   # a raised row carries the adjudicator's pointers
                    row["evidence"] = a["evidence"]
                    row["test_or_run"] = a.get("test_or_run") or ""
                    row["validation"] = a.get("validation") or ""
        entry.update(applied=True, both_now=target)
    table.append(entry)
for s, d in snaps.items():
    (MISSION / f"self/scores/{s}_adjudicated.json").write_text(json.dumps(d, indent=1) + "\n")
(MISSION / "self/review/paired/applied.json").write_text(json.dumps(table, indent=1) + "\n")
for e in table:
    print(f"{e['sub']}: scored {e['scored']} | after review {e['after_review']} | blind adjudicator {e['adjudicated']} | "
          + (f"both now {e['both_now']}" if e["applied"] else "unchanged (rows already equal)") + (f" [{e['note']}]" if e.get("note") else ""))
