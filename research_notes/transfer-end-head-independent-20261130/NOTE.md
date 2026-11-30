# Independent check of `transfer_end="head"`, 2026-11-30

The review on PR #124 asked that head mode, until now only fixture-validated, be
tested on a new archived account outside the 108, and that the $10 unbooked cash
residual of account 108 be reported without forcing closure. The default remains
`transfer_end="activity"` so the frozen reconciliation table is not rewritten.

No account was invented. Nothing from the archive below was added to git: the
logs are third-party chain and platform records, kept on the original machine
under the documented origin of `investigations/data-completion-20261123`, and
this repository has no demonstrated right to redistribute them.

## Accounts considered and refused

The data-completion main cohort (`ledger/plan.json`, 153 accounts from
`changenow-polymarket` `pm_traders.csv`) is exactly the 108 held-out accounts
plus the 45 development accounts of the ledger benchmark. Those 153 are not
used: the 108 are the scored sample, and the 45 were used to develop the
ledger. `0xafd88b3e…` and `0x57517ab6…` are inside the 108 (defect D2) and are
not used.

## Accounts used

Two of the four wallets of the PR 111 regression cohort, archived at
`~/.cache/phi-work/data-completion-raw-20261123` (manifest origin of
`investigations/data-completion-20261123`), have both activity rows and Polygon
logs, and are in neither the 108 nor the 45:

| wallet | role in this check |
| --- | --- |
| `0x569c5f3850c31bcb8590ef1926fb69e0f42f741d` | quiet cut applies; no later official-stable or position transfer in the archive |
| `0xd74d2d3a4016079ff49743f831d1a31b668cccf3` | quiet cut applies; one later official pUSD transfer in the archive |

The other two PR 111 wallets (`0x9fed84d862…`, `0xadd9ab62b2…`) are in the 108
and were not used. These two wallets were selected for the f2020 bet
reconstruction (PR 111), not to adjust the `phi_forensics` window. Collection
cut: plan `end_block` 97,836,457 at 2026-11-23 18:55:55 UTC (same instant in
Europe/Lisbon, WET). Provider recorded in the plan:
`https://gateway.tenderly.co/public/polygon`. SHA-256 of
`ledger_pr111/plan.json`:
`1da13aa954b0ef389029003e1166aba04f2c6e9aeaadcd977179781918951545`. SHA-256 of
`sources_pr111/activity.json.gz`:
`59842242b46714c025f58764505802edf5b51552b386a6329688993d867520da`. Only official
stables (USDC, USDC.e, pUSD) and the two position contracts of
`phi_forensics.sources` were counted.

`wallet_ledger` was run offline against a stub that serves those archives, with
`exact=True`, `valuation_cap=0` (markets were not priced; this is a window and
cash/holdings-transfer check, not a mark-to-market). `block_at` for the last
activity row is the block of that row's transaction in the archived logs.

## Results (times in Europe/Lisbon, WET, UTC+0)

### `0x569c5f3850c31bcb8590ef1926fb69e0f42f741d`

- 2,631 activity rows, last 2026-10-17 00:20:09, last tx block 95,660,710.
- Quiet 37.775 days at the archive head: the activity cut is block 96,060,710
  (last + 400,000). Head is 97,836,457. Gap: 1,775,747 blocks.
- Official collateral and position transfers in the gap: **0 and 0**.
- `wallet_ledger` totals are identical in both modes (`trading_cash`
  `-31.574177`, `realised` `1877.538596`, 1,664 markets, 755 not valued).
- The only difference is the silent-wallet limit text, which activity mode
  prints and head mode does not.
- This is an independent account on which the quiet cut applies, but it is
  **not** a confirmation of defect D2 (later outcome-token transfers missed):
  the archive contains none in the gap.

### `0xd74d2d3a4016079ff49743f831d1a31b668cccf3`

- 454 activity rows, last 2026-10-21 22:34:14, last tx block 95,944,457.
- Quiet 32.848 days: activity cut 96,344,457, head 97,836,457, gap 1,492,000
  blocks.
- Position-token transfers in the gap: **0**. Holdings of outcome tokens in
  the archive do not change between the two modes.
- Official collateral transfers in the gap: **1**. At block 97,317,330,
  2026-11-14 18:37:44 Europe/Lisbon (WET), tx
  `0x15436b5ff0eec1f56ac77ef6b6b92384fb092dcaffdfeab03b06240189b264e4`, the
  wallet sent **0.244074 pUSD** (`0xc011a7e1…`) to
  `0xac63fab9cad8aed5769447901805120de98dc47d`. Activity mode does not read
  this transfer; head mode does.
- `wallet_ledger` trading totals are nevertheless identical (`trading_cash`
  `-48.764474`, `realised` `-48.762511`, 157 markets, 1 not valued). That is
  expected: those totals are the trading result, not the cash-on-hand after a
  later collateral withdrawal. The cash difference is the 0.244074 pUSD
  outflow, unforced; no equality was imposed.
- This is an **independent confirmation that the window difference is real**
  on an archived account outside the 108: a later official-stable transfer
  sits past the activity cut. It is **not** a same-pattern confirmation of
  D2, which was about outcome-token transfers after the cut (those are absent
  here).

## Default and residual of account 108

The default is unchanged (`activity`). Frozen `table.csv` / `summary.json`
were not rewritten. The −10.00 USDC.e cash residual of held-out account 108
(`0xe725c941…`) remains unbooked: two direct 5.00 USDC.e transfers to the
exchange contracts, archived under
`research_notes/account-108-usdc-e-residuals-20261130/`. No closure was
forced.

## What this is not

It is not a live fetch to the current chain head: the head used is the
archived collection cut of 2026-11-23. A transfer after that cut would not be
in this check. The two wallets are a previously published PR 111 selection,
not a random sample, and they are not a held-out confirmation of a trading
claim.
