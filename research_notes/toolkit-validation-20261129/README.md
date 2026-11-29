# Toolkit validation, 29 November 2026: three checks of `phi_forensics` on real data

Each folder asks one question of the toolkit, answers it on real Polymarket data against a source the toolkit did
not produce, archives what was read with its SHA-256 and ships a `verify.py` that re-checks the result offline. The
continuous integration runs the three verifiers. None of them is a study with a frozen protocol: they are acceptance
checks on small, named samples, and their limits are written in each note.

| Folder | Question | Compared with | Result |
|---|---|---|---|
| [`roles/`](roles/README.md) | Does the maker or taker label the toolkit derives from the two lists of the data API match the role recorded on chain? | The `OrderFilled` log of each transaction, read from two public Polygon nodes | 40 of 40 fills agree (14 taker, 26 maker); 22 receipts confirmed by two nodes, 18 by one |
| [`recycling/`](recycling/README.md) | Among the 108 held-out accounts of the ledger benchmark, does money withdrawn from one account fund another? | The published transfer logs of the benchmark, every input pinned by hash | 0 cases; a control with the service rule removed finds 43 paths, all through contracts |
| [`keyless/`](keyless/README.md) | Does the exact mode of the ledger answer from the live public sources with an empty environment, and is the answer right? | The published on-chain truth table of `data-completion-20261123` | 6 of 6 resolved markets equal to the micro-unit, 6 of 6 holdings equal, one small account |

What these checks do not show: that the toolkit is right on other wallets, other periods or other exchange
generations; that a wallet is an insider; or that any signal predicts an outcome. The out-of-sample measure of the
ledger is the frozen benchmark, [`investigations/ledger-benchmark-20261128`](../../investigations/ledger-benchmark-20261128/README.md).
The standing verdict on predictive value is `NO_EDGE_VALIDATED` ([`EDGE_VERDICT.md`](../../EDGE_VERDICT.md)).

## Reproduce

```
python3 -B research_notes/toolkit-validation-20261129/roles/verify.py
python3 -B research_notes/toolkit-validation-20261129/recycling/verify.py
python3 -B research_notes/toolkit-validation-20261129/keyless/verify.py
```

Each exits non-zero when an archived file no longer has its hash or when a recomputed figure differs.
