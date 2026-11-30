# Benchmarks: what was measured, how to repeat it, and what it does not show

Two studies with a protocol frozen before their results, and three acceptance checks. Each can be re-checked offline
from a checkout, and continuous integration repeats every one of them. This repository is a forensic archive and a
read-only toolkit: nothing here is a trading system, and no result below is a claim that a signal makes money.

| | What it measures | Headline | Verdict | Re-check |
|---|---|---|---|---|
| [Ledger benchmark](../investigations/ledger-benchmark-20261128/README.md) | Whether `phi_forensics` rebuilds the result and the holdings of a wallet, market by market, as a ledger rebuilt from Polygon logs records them, on 108 accounts never used to develop it | 47,503 of 47,504 resolved pairs within one cent with exact amounts; 92 of 93 accounts exact on every pair | `EXACT_MODE_VALIDATED_OUT_OF_SAMPLE` | `python3 -I investigations/ledger-benchmark-20261128/scripts/recheck.py` |
| [Capability study](../investigations/capability-matrix-20261127/README.md) | Where this repository stands among public Polymarket investigation projects, on 28 categories and 121 sub-capabilities scored from source at pinned commits | First with a robust margin in 5 of 28 categories, where the rule asks for 20; another project ahead in 3; the reference claim is not supported. An exploratory overall score (amendment 002) ranks it first among the 47 projects read; that ranking is not the frozen rule | `REFERENCE_CLAIM_NOT_SUPPORTED` | `python3 -I investigations/capability-matrix-20261127/scripts/verify.py` |
| [Toolkit validation](../research_notes/toolkit-validation-20261129/README.md) | Functions of the toolkit on real data; the first three against a source it did not produce, the later three added after the capability study had been scored | Maker and taker roles: 40 of 40 fills agree with the chain; recycled funds: none among 108 accounts; a run with no key: 6 of 6 markets equal; cash identity: 107 of 108 accounts within one cent | acceptance and calibration checks, no verdict | the `verify.py` of each note (the uncapped co-timing recheck is not run in CI) |
| [Edge research](../EDGE_VERDICT.md) | Whether any pattern tested in this repository has a positive expectancy after costs | none | `NO_EDGE_VALIDATED` | see `EDGE_VERDICT.md` |

## How to read them

- **Accounting accuracy is not detection, and detection is not prediction.** The ledger benchmark says the toolkit
  counts what a wallet did. It says nothing about why the wallet did it, and nothing about what happens next.
- **The ledger benchmark is an acceptance check on one cohort.** Its pairs belong to 93 accounts selected by one
  payment route; the truth was built by the same author with separate code; the run excludes a failure rate per
  account above 5 %. Two audits made after the run recounted every figure and list what stands uncorrected.
- **The capability study does not support a reference claim.** Its rule asks for 20 categories in which this
  repository leads even if every project that was screened and not read is as good as it claims. It leads so in 5.
  Without that allowance it leads in 13, ties in 12 and is behind in 3 (anomaly detection, false-positive control,
  security and maintainability).
  The reviewers refused the ledger benchmark as validation of the position and P&L rows, because the raw chain logs
  behind its truth are not in the repository.
- **The evaluator is not independent.** The capability study was run for the owner of this repository. Every row of
  its evidence table carries the file and lines it rests on, at a pinned commit, so that a third party can score it
  again.

## Repeat everything offline

How to read the ledger re-check, including what the run can and cannot exclude: [HOWTO_RECHECK.md](../investigations/ledger-benchmark-20261128/HOWTO_RECHECK.md).

```
python3 -I investigations/ledger-benchmark-20261128/scripts/recheck.py
python3 -I investigations/ledger-benchmark-20261128/scripts/coverage.py
python3 -I investigations/capability-matrix-20261127/scripts/verify.py
python3 -B research_notes/toolkit-validation-20261129/roles/verify.py
python3 -B research_notes/toolkit-validation-20261129/recycling/verify.py
python3 -B research_notes/toolkit-validation-20261129/keyless/verify.py
```

Standard library only, Python 3.11 or later, no network and no key.
