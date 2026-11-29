# Capability study: where this repository stands among public Polymarket investigation projects

A comparison scored from source code at pinned commits. The rubric (28 categories, 121 sub-capabilities, five tiers of
evidence), the plan and the aggregation code were frozen on 2026-11-27, before the source of any other project was
read. **Under the rule fixed in that plan, the claim that this repository is the reference is not supported.**
Results: [`results/results.md`](results/results.md). Findings and their limits: [`FINDINGS.md`](FINDINGS.md).

## Objective

Find, in each of 28 capability categories, which public project provides the capability at the highest verified
level, and where this repository stands. The plan tries to destroy the hypothesis "this repository is first", not to
confirm it: the adversarial review can only lower this repository's rows and can only raise the other projects' rows,
and a project that was screened and not read is counted as good as it claims. Amendment 003 later added a paired
adjudication that raised five rows of this repository at `dc96e27` and lowered none (C01b 3 to 4, C03d 2 to 3,
C11d 2 to 3, C24b 2 to 3, C24e 3 to 4). Without those raises, that commit would have been FIRST in 3 categories, not
5, in the extended population. Those rows were scored again at `ecbc685`, so the latest-commit counts do not depend
on the raises.

## Verdict

The rule supports a reference claim when this repository is FIRST in at least 20 of the 28 categories and BEHIND in
none. FIRST means ahead by a quarter of a tier of the best other project, read or not. Amendment 001 makes the
population extended by its supplementary set the primary one: 49 projects are read in full so far (the 30 of the
plan and the first 19 of the 38 supplementary ones) and 385 stay at screen level.

| Snapshot of this repository | Population | FIRST | Ahead of the projects read, not of the unread ones | TIED | BEHIND | Overall |
|---|---|---:|---:|---:|---:|---|
| `f1bdbbc`, before the work that this study triggered | extended | 5 | 6 | 6 | 11 | not supported |
| `dc96e27`, scored on 2026-11-28 | extended | 5 | 6 | 11 | 6 | not supported |
| `ecbc685`, scored on 2026-11-29 | extended | 5 | 8 | 12 | 3 | not supported |
| `ecbc685`, scored on 2026-11-29 | the 30 projects of the plan | 5 | 9 | 12 | 2 | not supported |

At the latest scored commit the five categories are withdrawal tracing, cross-chain analysis, bridge identification,
behavioural analysis and quality of evidence. Another project is ahead in anomaly detection, in false-positive
control and in security and maintainability. `results/results.md` gives every category for both populations, the
three robustness variants of the plan, and what blocks each category.

Two readings that the plan reports and never uses to decide: against the five repositories named in the brief alone
this repository is first in 23 categories, and without the allowance for unread projects it leads in 13, ties in 12
and is behind in 3. Among the projects read it has the highest overall score under every weighting tried; that
ranking is exploratory and says nothing about the projects that were not read.

Commits made after `ecbc685` are not scored by this study.

## Method

- **Population.** A scripted search of GitHub, GitLab, Hugging Face, arXiv, npm and MCP registries with the eleven
  queries of the plan. The published evidence table contains 434 systems: 49 read in full and 385 at screen level in
  the extended population (30 and 404 in the plan population). A collection funnel of 565 candidates screened and
  430 included is also stated in `results/results.md`; those two figures are not the table's denominators. The five
  repositories named in the brief and the 25 first of the plan's ordering were read in full; amendment 001 adds a
  supplementary set of 38, among them the most used projects, read in a fixed order (`results/results.md` says how
  many so far). Every other project stays at screen level and is never counted as lacking a capability.
- **Tiers.** 0 absent, 1 claimed, 2 implemented, 3 tested, 4 validated on real data against an independent source
  with archived inputs. In doubt, the lower tier. Every row above 0 carries a file and a line range at a recorded
  commit; a tier of 3 names the test, a tier of 4 the archived comparison. No project was executed.
- **Who scored.** This repository was scored by readers who did not write it. A second reader then tried to refute
  every one of its rows at tier 2 or more; another looked, for each other project, for evidence of a higher tier on
  every claimed row.
- **Amendments.** Three, each written after some results had been seen and saying so: the supplementary set; an
  exploratory overall score; a blind adjudication of 13 rows that two scorers had scored differently on identical
  evidence, and the scoring of a later commit.

## Files

| Path | Content |
|---|---|
| `sources/analysis_plan.md`, `sources/rubric.json` | The frozen plan and rubric |
| `sources/PROTOCOL.lock` | The freeze: four files with their SHA-256, 2026-11-27 08:03:17 UTC |
| `sources/code/ana_10_aggregate.py`, `sources/controles/synthetic.md` | The frozen aggregation and its controls |
| `sources/amendements/` | The three amendments |
| `sources/derived/frozen/`, `sources/derived/extended/` | The evidence table (`rows.jsonl`: one line per project and per scored sub-capability, with its pointers), the verdicts, the variants and the exploratory outputs, for each population |
| `results/results.md` | Generated results |
| `results/self/` | The scoring of this repository at the three commits, the refutations, the blind adjudication |
| `results/collection/` | Search accounting and the order of review |
| `scripts/verify.py` | Offline re-check |
| `scripts/tools/` | The scripts that built the table and the results from the audit files |

Not published: the audit notes on each other project (descriptions, strengths, weaknesses). Their scored rows are in
the evidence table with the file and lines each one rests on.

## How to reproduce

```
python3 -I investigations/capability-matrix-20261127/scripts/verify.py
```

It checks the four frozen files against the lock, runs the controls of the frozen aggregation, recomputes the verdicts
of both populations from the evidence table and compares them with the published ones, and recomputes the three
variants. It shows that the verdicts follow from the rows. It does not check the rows: a tier is a reader's judgement,
and anyone can open the file and lines of a row and judge it again.

## Limits

- The evaluator works for the owner of this repository. The asymmetric review, the lower tier in doubt and the
  allowance for unread projects are mitigations, not independence.
- A capability matrix measures what exists and how well it is evidenced. It does not measure whether a tool finds
  insiders, and it says nothing about commercial platforms, private tools or the quality of an investigation.
- Readers disagree: two scorers gave different tiers to identical evidence on 13 sub-capabilities, and one tier on
  one row moves a category by 0.20 to 0.33.
- Projects change. Each one was read at one commit, recorded in the evidence table.
