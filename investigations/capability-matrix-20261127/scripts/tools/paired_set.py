#!/usr/bin/env python3
"""Rows of this repository whose two snapshots were scored at different tiers on evidence that is byte-identical in both
commits. Deterministic: compares git blob ids of every cited path at the two commits. Writes the candidate list and the
blind inputs of the paired adjudication (amendment 003): rubric text and evidence pointers only, no tier, no snapshot.

usage: paired_set.py CLONE BASE_COMMIT FINAL_COMMIT OUT_DIR
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

MISSION = Path(__file__).resolve().parent.parent
RUBRIC = json.loads((Path.home() / "Projects/Polymarket-capability-matrix-study-20261127/rubric.json").read_text())
TEXT = {s["id"]: s["text"] for c in RUBRIC["categories"] for s in c["subs"]}


def blob(clone, commit, path):
    r = subprocess.run(["git", "-C", clone, "rev-parse", "--verify", "-q", f"{commit}:{path}"], capture_output=True, text=True)
    return r.stdout.strip() or None


def pointers(row):
    out = [(e["path"].strip(), (e.get("lines") or "").strip()) for e in row.get("evidence") or [] if e.get("path")]
    for key in ("test_or_run", "validation"):
        for token in (row.get(key) or "").replace(",", " ").replace(";", " ").split():
            token = token.strip("`'\"()").split("::")[0].split(":")[0]
            if "/" in token and "." in token.rsplit("/", 1)[-1]:
                out.append((token, ""))
    return out


def main(clone, base_commit, final_commit, out_dir):
    snaps = {"baseline": (base_commit, json.loads((MISSION / "self/scores/baseline_merged.json").read_text())["rows"]),
             "final": (final_commit, json.loads((MISSION / "self/scores/final_merged.json").read_text())["rows"])}
    rows = {name: {r["sub"]: r for r in data} for name, (_, data) in snaps.items()}
    refuted = {}
    for p in sorted((MISSION / "self/review").glob("refute-*/result.json")):
        for r in json.loads(p.read_text())["rows"]:
            refuted[(r["snapshot"], r["sub"])] = r
    report, blind = [], []
    for sub in TEXT:
        b, f = rows["baseline"][sub], rows["final"][sub]
        if b["tier"] == f["tier"]:
            continue
        higher, other = ("baseline", "final") if b["tier"] > f["tier"] else ("final", "baseline")
        cited = pointers(rows[higher][sub])
        status = []
        for path, _ in cited:
            ids = blob(clone, snaps[higher][0], path), blob(clone, snaps[other][0], path)
            status.append({"path": path, "same": ids[0] is not None and ids[0] == ids[1], "in_higher": ids[0] is not None, "in_other": ids[1] is not None})
        present = [s for s in status if s["in_higher"]]
        identical = bool(present) and all(s["same"] for s in present)
        report.append({"sub": sub, "baseline": b["tier"], "final": f["tier"], "higher": higher,
                       "refuted_baseline": (refuted.get(("baseline", sub)) or {}).get("tier_after"),
                       "refuted_final": (refuted.get(("final", sub)) or {}).get("tier_after"),
                       "higher_evidence_identical_in_other_commit": identical, "paths": status})
        if identical:
            union = sorted({p for name in rows for p in pointers(rows[name][sub])}
                           | {(c.strip(), "") for name in ("baseline", "final") for c in ((refuted.get((name, sub)) or {}).get("checked") or "").replace(";", ",").split(",")
                              if "/" in c and " " not in c.strip()},
                           key=lambda x: hashlib.sha256(("|".join(x) + sub).encode()).hexdigest())
            blind.append({"sub": sub, "text": TEXT[sub], "candidate_evidence": [{"path": p, "lines": l} for p, l in union]})
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "paired_report.json").write_text(json.dumps(report, indent=1) + "\n")
    half = (len(blind) + 1) // 2
    for k, part in enumerate((blind[:half], blind[half:]), 1):
        (out / f"input-{k}.json").write_text(json.dumps({"rows": part}, indent=1) + "\n")
    for r in report:
        print(f"{r['sub']} baseline {r['baseline']} final {r['final']} | after refutation {r['refuted_baseline']} / {r['refuted_final']} | "
              f"evidence of the higher row identical in the other commit: {r['higher_evidence_identical_in_other_commit']} "
              f"({sum(s['same'] for s in r['paths'])}/{len(r['paths'])} paths same, {sum(not s['in_higher'] for s in r['paths'])} unresolved)")
    print(len(blind), "rows for the paired adjudication:", " ".join(x["sub"] for x in blind))


if __name__ == "__main__":
    main(*sys.argv[1:5])
