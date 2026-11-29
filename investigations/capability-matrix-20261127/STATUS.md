---
id: capability-matrix-20261127
title: Capability study, this repository among public Polymarket investigation projects on a frozen rubric
state: IN_PROGRESS
updated_utc: 2026-11-29T20:30:00Z
origin: ~/Projects/Polymarket-capability-matrix-study-20261127
version: no git; protocol frozen 2026-11-27T08:03:17Z, freeze fingerprint 7d77d5f9097e65ff
---

## Objective

Find, in each of 28 capability categories, which public project provides the capability at the highest verified level, and where this repository stands, with a rubric, a plan and an aggregation rule frozen before the source of any other project was read. The plan tries to refute the hypothesis that this repository is the reference.

## Actual state

The 30 projects of the plan are read in full, each at a recorded commit, and the review ran in both directions: reviewers who could only lower the rows of this repository, reviewers who could only raise the rows of the other projects. This repository was scored at three commits. Of the 38 projects of the supplementary set of amendment 001, the first 19 are read and reviewed (its whole first group: the projects with at least 20 stars and 6 claimed categories that the cap of the plan had left out); the other 19 are still at screen level, which is why the state is not DONE. `scripts/verify.py` recomputes every verdict offline from the published evidence table.

## Conclusions

See `FINDINGS.md`. The frozen rule does not support the claim that this repository is the reference: at its latest scored commit it is first with a robust margin in 5 of the 28 categories, where the rule asks for 20, and another project is ahead in 3. The verdict is the same at the three commits and in both populations.

## Limits

The evaluator works for the owner of this repository and is not independent: the asymmetric review, the lower tier in doubt and the optimistic score of unread projects are mitigations. A tier is a reader's judgement on source read at one commit; no project was executed. Readers disagree: two scorers gave different tiers to identical evidence on 13 sub-capabilities, and one tier on one row moves a category by 0.20 to 0.33. No step of the plan lowers a row of another project that a first reader scored too high. A capability matrix measures what exists and how well it is evidenced, not whether a tool finds insiders. Commits made after the latest scored commit are not scored.

## Links

The ledger benchmark offered as validation for the position and P&L rows: investigation `ledger-benchmark-20261128`. Branch under review: [pull request 124](https://github.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/pull/124).
