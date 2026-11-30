# Toolkit validation, 29 November 2026: checks of `phi_forensics` on real data

Each folder asks one question of the toolkit, archives what was read and ships a `verify.py` that re-checks the
result offline. The first three compare a toolkit output with a source the toolkit did not produce. The later three
were written after the capability study had been scored, as iterative improvements of four sub-capabilities the
review had left at tier 2; they are not an independent confirmatory validation. None of these notes is a study with
a frozen protocol: they are acceptance or calibration checks on named samples, and their limits are written in each
note. The continuous integration runs the main (non-`--uncapped`) verifiers.

| Folder | Question | Compared with | Result |
|---|---|---|---|
| [`roles/`](roles/README.md) | Does the maker or taker label the toolkit derives from the two lists of the data API match the role recorded on chain? | The `OrderFilled` log of each transaction, read from two public Polygon nodes | 40 of 40 fills agree (14 taker, 26 maker); 22 receipts confirmed by two nodes, 18 by one |
| [`recycling/`](recycling/README.md) | Among the 108 held-out accounts of the ledger benchmark, does money withdrawn from one account fund another? | The published transfer logs of the benchmark, every input pinned by hash | 0 cases; a control with the service rule removed finds 43 paths, all through contracts |
| [`keyless/`](keyless/README.md) | Does the exact mode of the ledger answer from the live public sources with an empty environment, and is the answer right? | The published on-chain truth table of `data-completion-20261123` | 6 of 6 resolved markets equal to the micro-unit, 6 of 6 holdings equal, one small account |
| [`reconciliation/`](reconciliation/README.md) | For the 108 held-out accounts of the ledger benchmark, do cash flows and the trading result add up? | The published benchmark archives and the on-chain ledger of `data-completion-20261123` | Cash identity closes within one cent on 107 of 108; the residual of 10.00 on `0xe725c941…cf6c` is two payments to exchange contracts with no fill, left unbooked |
| [`deposit_addresses/`](deposit_addresses/README.md) | Does the classifier distinguish a single-customer deposit address from a shared collector? | Address kinds already established by earlier case work of this repository (not an independent external source) | 13 of 13 ChangeNOW P14 deposit addresses agree; 0 of 4 expected Solana single-customer addresses are classified as such; 9 of 108 trading accounts are labelled otherwise than `NOT_SHOWN` |
| [`false_positives/`](false_positives/README.md) | How often does the co-timing test flag wallets that did not coordinate, on time-shifted negative controls? | Placebo shifts of the same published activity rows (a calibration of the test, not a comparison with an external source) | 0 of 252 far-shifted pairs flagged at 0.05, but the statistic was 0 in all 252; where chance meetings occur the test can be too permissive (see the note) |

What these checks do not show: that the toolkit is right on other wallets, other periods or other exchange
generations; that a wallet is an insider; or that any signal predicts an outcome. The out-of-sample measure of the
ledger is the frozen benchmark, [`investigations/ledger-benchmark-20261128`](../../investigations/ledger-benchmark-20261128/README.md).
The standing verdict on predictive value is `NO_EDGE_VALIDATED` ([`EDGE_VERDICT.md`](../../EDGE_VERDICT.md)).

## Reproduce

```
python3 -B research_notes/toolkit-validation-20261129/roles/verify.py
python3 -B research_notes/toolkit-validation-20261129/recycling/verify.py
python3 -B research_notes/toolkit-validation-20261129/keyless/verify.py
python3 -B research_notes/toolkit-validation-20261129/reconciliation/verify.py
python3 -B research_notes/toolkit-validation-20261129/deposit_addresses/verify.py
python3 -B research_notes/toolkit-validation-20261129/false_positives/verify.py
```

`false_positives/verify.py --uncapped` is a longer recheck (about 13 minutes) and is not run in continuous integration.

Each exits non-zero when an archived file no longer has its hash or when a recomputed figure differs.
