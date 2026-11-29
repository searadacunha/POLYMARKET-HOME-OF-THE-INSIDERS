# Ledger benchmark: does `phi_forensics` rebuild a wallet's results as the chain records them?

A pre-registered benchmark of the wallet ledger of `phi_forensics` (commit `ef18117`) on accounts never used to
develop it. The plan was frozen before any held-out row was scored, the held-out accounts were scored once, and
the run was reproduced twice from fresh copies. It can be run again offline from this repository with one command
(see "How to reproduce"). Results: [`sources/results.md`](sources/results.md). Findings and their limits:
[`FINDINGS.md`](FINDINGS.md).

## What the verdict covers

The benchmark measures accounting accuracy: whether the result and the holdings rebuilt for a wallet equal what the
chain records. It says nothing about whether a wallet is an insider, whether an alert of this repository is right,
or whether any signal predicts an outcome. Those are separate questions with their own frozen studies. The standing
verdict of this repository on predictive value is `NO_EDGE_VALIDATED` ([`EDGE_VERDICT.md`](../../EDGE_VERDICT.md)),
and this benchmark does not change it.

## What the run can exclude, and what it cannot

Two closing audits, made on 2026-11-29 after the run, recounted every published figure from the outputs and found
none wrong. One of them measured what "validated" can mean here
([`results/closure_audit_20261129.md`](results/closure_audit_20261129.md)):

- The 47,504 resolved pairs are not 47,504 independent trials. They belong to 93 accounts, the largest account
  holds 33.8 % of them and the five largest 69.0 %; the effective number of accounts behind the pooled share is 6.5.
- Counted by account, 92 of 93 are exact on every pair. With one failing account in 93, the run excludes a failure
  rate per account above 5.0 % (exact one-sided 95 % bound, accounts taken as independent). The per-account check
  of the verdict would still have held with four failing accounts.
- On 62.2 % of the resolved primary pairs the exact mode adds the same chain transfers the truth adds: agreement
  there tests the list of transactions and the payout, not the ledger's arithmetic. The 17,964 pairs that do test
  it are held mostly by one account (82.8 %), an effective number of 1.4 accounts.
- Three unfavourable figures were computed by the run and are not in `sources/results.md`: the resampled range of
  the holdings share goes down to 0.987, under the 0.995 threshold; with API amounts only the package has a wrong
  figure in 17 of the 93 accounts; among the five accounts scored apart, cash flows agree for three.
- One variant row of `sources/results.md` is mislabelled and cannot be corrected there, because the frozen results
  are not rewritten: "pairs without a published per-market result" counts 944 pairs of two accounts whose results
  an earlier note of this repository publishes. The row should read 10,474 pairs for the accounts scored apart and
  56,225 for all held-out accounts; its share stays 1.0 and it is not part of the verdict.

## Objective

Measure, market by market, whether the package rebuilds the trading result and the holdings of a Polymarket wallet
as a ledger rebuilt from Polygon logs records them, how often it is wrong without saying so, and what its exact
amounts add over what a simple tracker computes. The plan tries to destroy the claim, not to confirm it. That
ledger is the one of `data-completion-20261123`: it was built by the same author with separate code, so it is not
an independent truth, and the plan says what is and is not independent between the two.

## Method

- Cohort: the 153 trading addresses of the archived f2020 cohort, the one that
  [`data-completion-20261123`](../data-completion-20261123/) rebuilt from Polygon logs. Truth: that investigation's
  `results/wallet_position_summary.csv.gz` and `results/wallet_summary.csv`, pinned by SHA-256 in the two
  evaluation scripts.
- Split by address hash, fixed before the package's ledger was written: 45 development accounts, 108 held out.
  Five held-out accounts are scored apart because one of their results had been displayed before the freeze;
  the primary set has 103 accounts.
- Every method runs on the same archived inputs through a replay of the readers the package calls: the package
  with API amounts and with exact amounts, and four reference methods written from their one-line definition.
- Unit: one account and one market. A figure is exact when it is within 0.01 collateral unit of the truth. Twelve
  threshold checks are declared; three of them make the verdict. Thresholds are compared on whole counts.
- Blind audits read the code, the plan and the inputs before the freeze, never a result (five reports:
  statistics, conformity, silent failures, then leakage and a final conformity check). Five defects they found in
  the package were left in it for the run and written into the plan as predictions.
- Everything is in [`sources/analysis_plan.md`](sources/analysis_plan.md): data, exposure, what is and is not
  independent of the truth, labels, checks, variants, what the verdict does not cover, and the history of the plan
  before the freeze.

## Files

| Path | Content |
|---|---|
| `sources/analysis_plan.md` | The frozen plan |
| `sources/PROTOCOL.lock` | The freeze: 989 files with their SHA-256, 2026-11-28 14:32:27 UTC |
| `sources/code/` | Evaluation code, controls, collectors, and `pkg/`, the pinned copy of the package |
| `sources/controles/synthetic.md` | Output of the 56 and 31 positive controls and of the input check |
| `sources/derived/test/` | Outputs of the single held-out run: one line per account, market and method, counters, verdict |
| `sources/derived/dev/` | The same for the development accounts, which are not a validation |
| `sources/registre/` | The registry: one line per declared check, written by the frozen code |
| `sources/results.md` | Generated results, then the reading, the limits and the deviations |
| `sources/data/MANIFEST.json` | Size and SHA-256 of the 918 archived input files |
| `sources/data/` | The frozen inputs of the 108 held-out accounts (six families of archives) and the catalogue records of the 45 development accounts |
| `scripts/recheck.py` | Runs the three frozen commands again offline and compares their outputs with the published ones |
| `results/redacted_inputs/`, `results/REDACTIONS.json` | Publication copies of 17 held-out API-row archives, with both hashes of each |

Not archived here (`data_manifest.json` lists each file with its hash, marked `local_only`): the other inputs of
the 45 development accounts, which the run on the held-out accounts does not read; 17 held-out API-row archives in
their frozen form, because one field of their rows holds the display name the account chose on the platform (they
are published under `results/redacted_inputs/` with that field emptied); the development copies of the truth; the exposure
scans of the session transcripts and the five audit reports, which quote local paths. A `local_only` file exists on
the original machine only.

## How to reproduce

From the root of a clone, with Python 3.11 or later and no network:

```
python3 -I investigations/ledger-benchmark-20261128/scripts/recheck.py
```

The script checks every published frozen file against `sources/PROTOCOL.lock`, checks the inputs of the 108 held-out
accounts, runs the three frozen commands unchanged in a temporary folder and compares their six outputs with
`sources/derived/test/` byte for byte. It prints `REPRODUCED` and exits 0 only when all of that holds. It takes
under a minute and the continuous integration of this repository runs it on every change. Run on 2026-11-29 with
Python 3.11, 3.12 and 3.14: reproduced each time.

The three commands it runs, in a fresh folder that holds `code/` and `data/` and no `derived/`, with `REPO` the root
of this repository:

```
python3 -B -I code/run_10_pnl_positions.py REPO TEST FINAL
python3 -B -I code/run_20_flows_links.py REPO TEST FINAL
python3 -B -I code/ana_90_verdict.py derived/test
```

Two things differ from the run of 2026-11-28, and the script reports both. The freeze guard of the frozen scripts
looks for all 989 frozen files; here it is answered by the script's own check of the lock, because 250 frozen files
are not published. And 17 of the 648 held-out input archives are publication copies: the input manifest handed to
the frozen run carries their hashes, and `results/REDACTIONS.json` gives the frozen and the published hash of each.
The ledger does not read the emptied field; the identical outputs show it.

What this does not show: that the frozen inputs are what the public sources returned. The collectors are published
(`sources/code/col_*.py`) and can be run again, cut at the truth's end block; a new collection can differ from the
archived one if a source changed. Nor is a reproduction a new test: the held-out accounts were scored once, on
2026-11-28, and the script writes no registry line.

### What the activity API lists of what the chain records

`python3 -I investigations/ledger-benchmark-20261128/scripts/coverage.py` recounts it from the published inputs of the
108 held-out accounts and compares the result with `results/coverage.json`. The chain records 172,765 transactions
in which an outcome token enters or leaves one of these accounts; the activity API lists 172,645 of them (99.93 %)
and does not list 120, in 7 accounts. The package counted 117 of those 120 during the frozen run. The 3 others, in
two accounts, happen 9 and 25 days after the account's last activity row, outside the block window the evaluated
version read: that is defect D2 of the frozen plan, with its predicted count. In the other direction, 717 of the
173,362 transactions the API lists move no outcome token on chain (rewards and cash-only rows). This is a measure
on one cohort of small accounts, not a property of the API.

Without running the methods, every figure of `sources/results.md` can be recounted from `sources/derived/test/`:
`python3 sources/code/rep_10_results.py sources/derived/test` prints the generated part again. The positive controls
run from `sources/`: `python3 -B -I code/ctl_10_synthetic.py` (56 controls) and
`python3 -B -I code/ana_90_verdict.py selftest` (31 controls).
