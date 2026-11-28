# Ledger benchmark: does `phi_forensics` rebuild a wallet's results as the chain records them?

A pre-registered benchmark of the wallet ledger of `phi_forensics` (commit `ef18117`) on accounts never used to
develop it. The plan was frozen before any held-out row was scored, the held-out accounts were scored once, and
the run was reproduced twice from fresh copies. Results: [`sources/results.md`](sources/results.md). Findings and
their limits: [`FINDINGS.md`](FINDINGS.md).

## Objective

Measure, market by market, whether the package rebuilds the trading result and the holdings of a Polymarket wallet
as an independent on-chain ledger records them, how often it is wrong without saying so, and what its exact
amounts add over what a simple tracker computes. The plan tries to destroy the claim, not to confirm it.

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

Not archived here (`data_manifest.json` lists each file with its hash, marked `local_only`): the 918 input
archives (167 MB), the development copies of the truth, the exposure scans of the session transcripts and the five
audit reports, which quote local paths. A `local_only` file exists on the original machine only.

## How to reproduce

The outputs can be recounted without the inputs: every figure of `sources/results.md` comes from
`sources/derived/test/`, and `python3 sources/code/rep_10_results.py sources/derived/test` prints the generated
part again.

Running the methods again needs the 918 input archives under `sources/data/`. They are not published. They can be
collected again from the public sources with the frozen collectors (`sources/code/col_*.py`), cut at the truth's
end block; a new collection can differ from the archived one if a source changed, and `sources/code/chk_10_inputs.py`
says whether the files are those of the manifest. With the inputs in place, from `sources/`, with `REPO` the root
of this repository:

```
python3.12 -B -I code/ctl_10_synthetic.py
python3.12 -B -I code/ana_90_verdict.py selftest
python3.12 -B -I code/run_10_pnl_positions.py REPO TEST FINAL
python3.12 -B -I code/run_20_flows_links.py REPO TEST FINAL
python3.12 -B -I code/ana_90_verdict.py derived/test
```

The two evaluation scripts refuse to run when a frozen file differs from `PROTOCOL.lock` or when their output
already exists: move `derived/test` aside to run them again.
