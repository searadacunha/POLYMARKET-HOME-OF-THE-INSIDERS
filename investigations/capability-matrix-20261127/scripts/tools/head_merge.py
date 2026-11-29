#!/usr/bin/env python3
"""The `head` snapshot of amendment 003 (change 2): rows re-scored at the later commit replace the reviewed rows of
dc96e27 only where they rest on evidence added or changed since dc96e27; every other row keeps its reviewed tier.

A row of the head scoring counts as resting on new evidence when one of the files it cites (evidence, test, validation)
is in `git diff --name-only dc96e27 HEAD_COMMIT`. The rule is mechanical: nobody picks the rows.

Writes self/scores/head_merged.json (before the adversarial review of the head rows) and prints what changed.

usage: head_merge.py CLONE HEAD_COMMIT
"""
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

MISSION = Path(__file__).resolve().parents[1]
BASE = "dc96e27"


def cited(row):
    paths = {e["path"].strip().lstrip("./") for e in row.get("evidence") or [] if e.get("path")}
    for key in ("test_or_run", "validation"):
        paths |= {m.strip("`'\"(),;").split("::")[0].split(":")[0].lstrip("./") for m in re.findall(r"[\w./-]+/[\w./-]+\.\w+", row.get(key) or "")}
    return paths


def main(clone, head):
    changed = set(subprocess.run(["git", "-C", clone, "diff", "--name-only", BASE, head], capture_output=True, text=True, check=True).stdout.split("\n")) - {""}
    commit = subprocess.run(["git", "-C", clone, "rev-parse", head], capture_output=True, text=True, check=True).stdout.strip()
    kept = {r["sub"]: r for r in json.loads((MISSION / "self/scores/final_adjudicated.json").read_text())["rows"]}
    scored = {}
    for path in sorted(glob.glob(str(MISSION / "self/scores/head-[0-9]/result.json"))):
        for r in json.loads(Path(path).read_text())["rows"]:
            scored[r["sub"]] = r
    missing = sorted(set(kept) - set(scored))
    if missing:
        raise SystemExit(f"head scoring incomplete: {len(missing)} rows missing, first {missing[0]}")
    rows, table = [], []
    for sub, old in kept.items():
        new = scored[sub]
        on_new_evidence = sorted(cited(new) & changed)
        if on_new_evidence:
            rows.append({**new, "basis": "scored at head on evidence added or changed since dc96e27", "new_evidence_files": on_new_evidence[:8],
                         "tier_at_dc96e27_reviewed": old["tier"]})
        else:
            rows.append({**old, "basis": "reviewed tier of dc96e27 kept: the head scorer cites no file changed since dc96e27",
                         "tier_given_by_the_head_scorer_and_not_used": new["tier"]})
        table.append((sub, old["tier"], new["tier"], bool(on_new_evidence), rows[-1]["tier"]))
    (MISSION / "self/scores/head_merged.json").write_text(json.dumps({"commit": commit, "base": BASE, "files_changed_since_base": len(changed), "rows": rows}, indent=1) + "\n")
    used = [t for t in table if t[3]]
    print(f"head {commit[:7]}: {len(changed)} files changed since {BASE}; {len(used)} rows rest on new evidence, {len(table) - len(used)} keep their reviewed tier")
    for sub, old, new, _, final in used:
        print(f"  {sub}: reviewed at dc96e27 {old} -> scored at head {new}")
    drift = [(s, o, n) for s, o, n, u, _ in table if not u and o != n]
    print(f"rows where the head scorer disagrees with the reviewed tier on unchanged evidence (not used): {len(drift)}")
    for s, o, n in drift:
        print(f"  {s}: reviewed {o}, head scorer {n}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
