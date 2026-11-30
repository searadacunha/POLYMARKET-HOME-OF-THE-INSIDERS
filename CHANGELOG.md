# Changelog

Changes to the toolkit, to the checks and to the way the evidence is published. Dates are UTC. The findings of each
investigation have their own history in its folder; this file does not restate them.

## Unreleased: pull requests 121 to 124, November 2026

Nothing below is on the default branch until those pull requests are merged.

### Added

- **`phi_forensics` 0.1.0**, a read-only toolkit with a command line and an MCP server over stdio (21 tools):
  positions and trading results of a wallet from its activity rows or with exact amounts from the chain, funding and
  withdrawal tracing with classified counterparties, graded links between wallets, comparison of traders, behaviour
  profile, verification of a transfer or a fill on two public nodes, reading of the published archives. Standard
  library only, Python 3.11 to 3.14.
- **Ledger benchmark** (`investigations/ledger-benchmark-20261128`): a protocol frozen before the held-out accounts
  were scored, one run, two closing audits. The inputs of the 108 held-out accounts are published and
  `scripts/recheck.py` runs the three frozen commands again offline.
- **Capability study** (`investigations/capability-matrix-20261127`): a rubric of 28 categories and 121
  sub-capabilities frozen before any other project was read, an adversarial review in both directions, and its
  verdict: the reference claim is not supported.
- **Toolkit validation** (`research_notes/toolkit-validation-20261129`): maker and taker roles against on-chain logs,
  recycled funds among the benchmark accounts, one run with an empty environment, cash flows set next to the trading
  result on the 108 held-out accounts, deposit-address classification against earlier case work, and time-shifted
  controls of the co-timing test. The last three were added after the capability study had been scored.
- **`phi_forensics.reconcile`**, **`phi_forensics.addresses`** and **`phi_forensics.calibration`**, with offline unit
  tests, and a generated register of this repository's own corrections (`docs/corrections.md`).
- In the toolkit: maker and taker roles of a wallet (`behaviour.roles`), its place in a reference population
  (`behaviour.standing`), recycled funds between wallets (`funding.recycling`).
- In the monitor: a crossed or locked book is flagged and logged; `quantitative_engine.book_integrity` counts the
  books a scoring run refuses and gives the age of the book each print is scored on.
- A wallet index of the published tables (`datasets/wallet_index.csv.gz`) and a catalogue of every tracked table
  (`datasets/catalog.json`).
- An offline graph viewer of money relations and its container image.
- Checks: every action, requirement, build backend and base image pinned and verified by `scripts/check_pins.py`;
  index use of the SQLite lookups asserted with `EXPLAIN QUERY PLAN`; footprint bounds (`docs/performance.md`); the
  architecture document tied to the tree (`docs/architecture.md`); operation with an empty environment; a weekly
  live smoke test without any secret.

### Fixed

- Capability-study public pages: the adversarial review can only lower this repository's rows, but the paired
  adjudication of amendment 003 raised five of them at `dc96e27` (which made that commit FIRST in 5 categories
  rather than 3). FIRST at 3.25 requires two validated rows in a five-sub-capability category, not one. The
  exploratory overall ranking is labelled as such on `docs/benchmarks.md`.


### Fixed

- `compare_traders` counted two wallets' buys in one transaction as co-timing and passed them to its null test: on
  a pair that only shares transactions it reported two co-timed outcomes with p = 0.005. Such buys are now set aside
  and counted in the answer.
- The monitor wrote an alert emitted half a second before its trade as a delay of 0 seconds, which also lifted the
  radar's refusal to assess it. The delay is floored.
- The live collector kept an order book as synchronized when only a deeper level differed, and logged nothing.
- A high-water mark ahead of the local clock was written as no gap.
- Lookups by market, by candidate state and by alert time read whole tables in the two monitor stores: the missing
  indexes are in the schemas.

### Changed

- The benchmark's truth is described as what it is: a ledger rebuilt from Polygon logs by the same author with
  separate code, not an independent truth. Its page states what the run can and cannot exclude.

### Not included

- A licence for the datasets. It is proposed in a separate pull request and waits for the owner's decision.
- Publication on a package index.
