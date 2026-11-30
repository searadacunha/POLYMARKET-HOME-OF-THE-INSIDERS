---
id: ledger-benchmark-20261128
title: Ledger benchmark, phi_forensics against the on-chain ledger on held-out accounts
state: DONE
updated_utc: 2026-11-29T10:40:00Z
origin: ~/Projects/Polymarket-benchmark-study-20261127
version: no git; protocol frozen 2026-11-28T14:32:27Z, freeze fingerprint 6607272d6790c5e0
---

## Objective

Measure on accounts never used to develop it whether `phi_forensics` at commit `ef18117` rebuilds the trading result and the holdings of a Polymarket wallet, market by market, as the on-chain ledger of `data-completion-20261123` records them, with a protocol frozen before any held-out row was scored.

## Actual state

Done. The protocol was frozen on 2026-11-28 at 14:32:27 UTC (989 files). The held-out accounts were scored once, by three frozen commands, and the run was reproduced twice from fresh copies with identical outputs. An independent audit recounted every figure of the results from the run's outputs. Since 2026-11-29 the inputs of the held-out accounts are published and `scripts/recheck.py` runs the three frozen commands again offline: the six outputs are identical byte for byte (Python 3.11, 3.12 and 3.14), and continuous integration repeats it.

## Conclusions

See `FINDINGS.md`. The frozen verdict is `EXACT_MODE_VALIDATED_OUT_OF_SAMPLE`: on the 93 primary accounts with resolved pairs the exact mode is within one cent on 47,503 of 47,504 resolved pairs. Two strict checks fail, as the plan predicted. The verdict is an acceptance check on these accounts and is not a statement about other wallets.

## Limits

One cohort of small accounts selected by one payment route, one period (89 % of the primary markets end between April and July 2026). The pooled share weighs a few large accounts: the largest holds 33.8 % of the resolved pairs and the effective number of accounts is 6.5. Counted by account, 92 of 93 are exact on every pair, which excludes a failure rate per account above 5.0 % (one-sided 95 %, accounts taken as independent). The pairs that test the ledger's arithmetic are held at 82.8 % by one account. On about 62 % of the pairs the exact mode adds the same chain transfers the truth adds, so agreement there tests the list of transactions and the payout, not the ledger's arithmetic. The truth was built by the same author with separate code. The inputs of the held-out accounts are published, 17 of their 648 archives with a display-name field emptied; the other inputs of the development accounts are not. A reproduction shows that the outputs follow from the inputs, not that the inputs are what the sources returned. The corrections made to the package after the run are not validated by this benchmark.

## Links

Truth and cohort: investigation `data-completion-20261123`. Package under test: [pull request 121](https://github.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/pull/121).
