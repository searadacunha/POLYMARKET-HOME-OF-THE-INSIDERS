# Analysis plan, written before any competitor source is read and before any score is given

Question: in each of 28 capability categories, which publicly available Polymarket investigation project provides
the capability at the highest verified level, and where does this repository stand?

The plan tries to destroy the hypothesis "this repository is first", not to confirm it. It is fixed here, before
the evidence table exists. Any later change is an amendment (`amendements/NNN-*.md`) and is listed at the end of
`results.md` as a deviation.

State of knowledge at the time of writing (2026-11-27, about 08:10 UTC). The author has read this repository's
top-level tree, README, contribution rules and CI workflow at commit `f1bdbbc`, the titles and descriptions of the
five open pull requests, and the names of the five repositories listed in the mission brief. No source file of any
other project has been read in this session. Earlier notes of this repository scored other projects on different
grids; those scores are not reused and are not comparable with this rubric.

## Data

- Systems are public source repositories, MCP servers, datasets and commercial platforms concerned with
  Polymarket investigation. Evidence is read from each project's default branch at a commit recorded in the table.
- Search protocol, fixed now. Sources: GitHub (repository and code search), GitLab, Hugging Face (datasets,
  models, spaces), Dune (dashboards and queries), arXiv, SSRN and general scholarly search, MCP server registries,
  and the public publications of Chainalysis, Inca Digital, Arkham, Nansen, TRM Labs, Elliptic and Bubblemaps.
  Queries: "Polymarket forensic investigation", "Polymarket insider detection", "Polymarket wallet clustering",
  "prediction market informed trading", "prediction market market manipulation", "Polymarket wallet
  intelligence", "Polymarket anomaly detection", "Polymarket cross-chain tracking", "Polymarket smart money
  analysis", "Polymarket historical datasets", "Polymarket MCP server". Raw result lists are archived with the
  search date.
- Collection accounting, reported in results: candidates found, duplicates, passing the relevance filter,
  screened, source-reviewed, dropped by the cap, inaccessible. An inaccessible project is never counted as a
  project without the capability.
- Known traps checked before scoring: a README describing features the code does not contain; mock or sample data
  presented as live results; forks and mirrors of one code base counted twice; repositories whose "insider"
  module is a trading bot; archived or deleted projects; licence absent from the repository although stated in a
  listing.
- The evidence table is `derived/rows.jsonl`. It is written by the scoring procedure below and aggregated only by
  `code/ana_10_aggregate.py`.

## Unit of analysis and effective n

- Unit: one sub-capability of one system at one commit. The rubric has 28 categories and 121 sub-capabilities
  (`rubric.json`).
- Rows are not independent: forks and derivatives of one code base are one system; the most complete copy is
  scored and the others are listed as derivatives.
- No inferential statistic is computed. Scores are ordinal judgements with published evidence; category scores
  are means of ordinal tiers and are read with a resolution of 0.25.

## Population

- Inclusion, fixed now: (a) the five repositories named in the mission brief; (b) every project found by the
  search protocol whose stated purpose includes investigating, detecting, tracking, clustering or analysing
  Polymarket wallets or markets; (c) every project scored in this repository's earlier benchmark notes,
  re-checked for existence and activity.
- Exclusion, fixed now: trading, arbitrage, market-making or copy-trading executors without a wallet or market
  analysis module; pure price tickers; projects with no accessible source, data or documentation. Each excluded
  candidate is listed with its reason. No system is removed after it has been scored.
- Depth of review. Every included system is screened (README, file tree, key entry points) and the categories it
  claims are recorded. A system is source-reviewed in full when it is one of the five named repositories or claims
  at least six categories. A system claiming fewer is source-reviewed in the categories it claims. If more than
  30 systems qualify for a source review, they are ordered by number of claimed categories, then by stars, and
  the review stops at 30; every system left out is listed and keeps the status `screen` or `dropped`.
- Datasets are scored on C17 and C18 only. Commercial closed platforms are scored on public evidence only, are
  shown in a separate table and are never ranked: their capabilities cannot be verified from outside.
- Papers, vendor reports and dashboards are not systems. They are recorded in a methods table and are not scored.
- Survivorship: a project deleted or archived since an earlier note stays in the table with that status.

## Labels

- Primary label: the evidence tier of a sub-capability, 0 to 4, as defined in `rubric.json` (ABSENT, CLAIMED,
  IMPLEMENTED, TESTED, VALIDATED). No half tiers. In doubt between two tiers, the lower one.
- Every tier of 1 or more carries a pointer to its evidence: file path and line range at the recorded commit, or
  a command with the hash of its output. A tier of 3 or more also names the test or the run; a tier of 4 also
  names the archived comparison with an independent source. The aggregation code refuses rows without them.
- A missing row would count 0 without anyone having looked. The aggregation code therefore refuses a review that
  lacks a row it owes: every sub-capability for a full review and for this repository, every sub-capability of a
  claimed category for a category review.
- A capability claimed but not found in the code is tier 1 and never more.
- Tier 4 may rest on the project's own published and re-runnable validation artefacts. The evaluator does not
  need to have executed the project.
- Secondary label: breadth, the number of sub-capabilities of a category at tier 2 or more. Reported, never used
  to choose a leader.

## Features and point-in-time rule

- Each system is scored at one recorded commit, the head of its default branch on the day of its review.
- This repository is scored twice by the same rubric: `baseline` at commit `f1bdbbc` (before any change made by
  this mission) and `final` at the head of the candidate branch after the improvements. Other systems are scored
  once. Improving this repository after seeing the other systems' scores is the purpose of the mission and is
  declared here; the rubric, the tiers and the verdict rules do not change between the two snapshots.

## Splits

Not applicable: there is no model fitted and no outcome variable. The separation that matters is between the
rubric, frozen now, and the evidence, collected afterwards.

## Tests

- No statistical test. Declared number of tests: 0. The registry (`registre.py`) is therefore not used; if any
  test is computed after all, it goes through the registry and is exploratory.
- Scoring procedure, fixed now:
  1. A scorer reads the source of one system and writes one row per sub-capability with its evidence.
  2. This repository is scored by scorers that did not write the code under review.
  3. Adversarial review, asymmetric against this repository. Every row of this repository at tier 2 or more is
     given to a reviewer instructed to refute it; if the reviewer shows the evidence does not support the tier,
     the tier is lowered. Every row of another system that is lower than this repository's row for the same
     sub-capability, in a category that system claims, is given to a reviewer instructed to find evidence for a
     higher tier; if valid evidence is produced, the tier is raised.
  4. Every change made by a reviewer is recorded in the row (tier before, reviewer, reason).
- Optimistic score of another system. A row at tier 2 counts 3 (executing the code could have shown it works). A
  claim whose source was not read counts 3. A claim whose source was read and not found stays at 1. Tiers 0, 3
  and 4 are unchanged. This repository never receives an optimistic adjustment.

## Positive controls (before freezing)

- `code/ana_10_aggregate.py selftest` runs the aggregation and the verdict rules on synthetic tables: every
  verdict, the tie resolution, the exclusion of closed platforms, the restriction of datasets to C17 and C18,
  the optimistic adjustment, two snapshots, the overall rule at its thresholds, and the refusal of rows without
  evidence. Report: `controles/synthetic.md`. Freezing is allowed only if all controls pass.
- Power is not applicable. The instrument's resolution is stated instead: one sub-capability moving by one tier
  moves a category score by 0.20 to 0.33, so differences under 0.25 are reported as ties.

## Robustness variants (fixed now)

- Verdicts recomputed (a) with the five named repositories only, (b) without the optimistic adjustment, (c) with
  tier 4 counted as 3 for every system (execution evidence ignored). Reported, never used to pick.

## Verdict

Computed by `code/ana_10_aggregate.py` from `derived/rows.jsonl`. With S the category score of this repository,
B the best score among ranked systems and O the best optimistic score among ranked systems:

- `FIRST` if S − O ≥ 0.25.
- `LEAD_NOT_ROBUST` if S − B ≥ 0.25 and S − O < 0.25.
- `BEHIND` if B − S ≥ 0.25.
- `TIED` otherwise.

Overall, per snapshot: `REFERENCE_CLAIM_SUPPORTED` if at least 20 categories are `FIRST` and none is `BEHIND`;
otherwise `REFERENCE_CLAIM_NOT_SUPPORTED`, with the list of categories that are not `FIRST`.

What the verdict does not cover: measured accuracy on common tasks (the executable benchmark is a separate
protocol with its own freeze), commercial platforms, private or unpublished tools, and the quality of
investigations as journalism. A capability matrix measures what exists and how well it is evidenced, not
whether a tool finds insiders.

Known limit, stated before scoring: the evaluator works for the owner of this repository and is not independent.
The asymmetric review, the lower tier in doubt, the optimistic scores of other systems and the publication of
every evidence row are mitigations, not independence. A third party can re-score any row from its pointer.

## What this plan must not do

- No category, sub-capability, tier definition, threshold or verdict rule changed after a score is seen.
- No system removed after it has been scored.
- No tier raised for this repository on the strength of a claim, a plan or unmerged work outside the scored
  commit.

## Amendments

None at freeze. Later changes: `amendements/NNN-<date>.md`, each with the date, the reason and the line
`resultats_vus: oui|non`.
