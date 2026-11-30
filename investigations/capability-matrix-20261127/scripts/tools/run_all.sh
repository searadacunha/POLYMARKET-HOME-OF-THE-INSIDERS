#!/bin/zsh
# Rebuild every output of the capability study from the files on disk, for both populations. Deterministic; scores nothing.
# usage: matrix/run_all.sh   (from the mission folder)
set -e
cd ~/.cache/phi-work/mission-20261127
STUDY=~/Projects/Polymarket-capability-matrix-study-20261127
python3 matrix/review_inputs.py > logs/run_all_review_inputs.log        # applies the refutations of our rows (and rewrites the review inputs)
python3 matrix/apply_adjudication.py > logs/run_all_adjudication.log   # amendment 003, change 1
python3 matrix/head_review.py apply > logs/run_all_head_review.log     # amendment 003, change 2
for pop in frozen extended; do
  out=matrix/final/$pop; mkdir -p $out
  python3 matrix/build_rows.py $out/rows.jsonl --population $pop --self self/scores/baseline_adjudicated.json:baseline \
    --self self/scores/final_adjudicated.json:final --self self/scores/head_reviewed.json:head | head -1
  python3 $STUDY/code/ana_10_aggregate.py aggregate $out/rows.jsonl $out > /dev/null
  python3 matrix/variants.py $out/rows.jsonl $out > /dev/null
  python3 matrix/explore_overall.py $out/rows.jsonl $out/explore.json > /dev/null
done
python3 matrix/write_results.py matrix/final/frozen matrix/final/extended matrix/final/results.md
python3 - <<'PY'
import json
for pop in ("frozen", "extended"):
    v = json.load(open(f"matrix/final/{pop}/verdict.json"))
    print(pop, {s: [v[s]["counts"][k] for k in ("FIRST", "LEAD_NOT_ROBUST", "TIED", "BEHIND")] for s in v})
PY
