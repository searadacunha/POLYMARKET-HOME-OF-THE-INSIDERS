# Cash flows against trading P&L, 108 benchmark accounts

**Question.** For each of the 108 accounts of `investigations/ledger-benchmark-20261128`, do the deposits and withdrawals plus what trading produced equal the collateral the account holds? And does the result the ledger reports equal the result implied by cash alone?

**Result.**

- The cash identity closes within one cent on **107 of 108** accounts. The one that does not, `0xe725c941…cf6c`, is 10.000000 short.
- The result identity was evaluated on 107 accounts and closes on **73**. Of the 34 that do not, 32 differ only by the rebates, rewards and yield the ledger reports apart (`other_income`) and by the net of pass-through transactions, which the trading result excludes by definition. Two differ for another reason: `0xe725c941…cf6c` (the 10.00 above) and `0xafd88b3e…24e7` (74.42).
- Against the on-chain ledger of `investigations/data-completion-20261123`, the package's trading cash agrees within one cent on 108 of 108 accounts and its non-trading cash on 107 of 108.

## Method

`verify.py` reads the published inputs and does not copy them. `inputs.json` lists the 542 files read, each with its SHA-256:

- the five archive families of the benchmark under `sources/data/`;
- for the 17 accounts whose frozen activity rows are not published, the copies under `results/redacted_inputs/api_rows/`, in which only the display-name field is emptied;
- the two tables of the on-chain ledger.

For each account, the script uses the working-tree package, through a replay of the archives that touches no network:

1. **Cash flows.** `funding.cash_flows` runs over the whole collateral window (blocks 33605403 to 97836049), with each counterparty classified from its archived state. The trading transactions are those of the activity rows, plus every transaction that moved the account's outcome tokens, as in `../recycling/verify.py`.
2. **Ledger.** `investigate.wallet_ledger` runs in exact mode, with every market priced from the archived catalogue, as the benchmark's `methods.phi_exact` does.
3. **Observed balance.** This is the sum of the archived collateral transfers in, minus those out, over the window, every collateral token at par.
4. **Value held.** The account's outcome-token balances come from the archived token transfers. They are valued at the catalogue prices the ledger uses, and stay unknown when one held token has no price.
5. **Reconciliation.** The script runs `reconcile.reconcile`. Every amount is in raw units, the tolerance is 0.010000, and the two identities are:

```
cash:    observed balance == deposited - withdrawn + pass-through net + trading cash + other income
result:  withdrawn + observed balance + value held - deposited == trading cash + inventory value
```

The function splits each residual into parts that it measures exactly:

- the cash residual is the collateral the scanned transfers do not explain, plus the collateral of non-funding transactions that the ledger does not book;
- the result difference is the cash residual, plus other income, plus the pass-through net, plus the holdings difference (value held minus the ledger's inventory value).

Every part that is not zero comes with what the inputs show that can make it.

**Independent figures.** The benchmark's check H6 reads `wallet_summary.csv` of the data-completion investigation for non-trading cash, in and out. `wallet_position_summary.csv.gz` gives each market's `cash_pnl` and `net_position_pnl` (cash plus inventory value). That ledger was rebuilt from the investigation's own Polygon logs, and its collateral was checked against `balanceOf` at both ends of the same window (`collateral_reconciled` is `PASS` for all 108 accounts). Per account, the table sets four pairs side by side:

- the package's trading cash and the sum of `cash_pnl`;
- deposited minus withdrawn, plus pass-through net and other income, against non-trading cash in plus out;
- the observed balance and the balance that ledger implies;
- the ledger result and the sum of `net_position_pnl`.

## Results (`summary.json`, `table.csv`)

| | accounts | within one cent | otherwise |
|---|---|---|---|
| cash identity | 108 | 107 | 1, residual -10.000000 |
| result identity | 107 evaluated, 1 not (2 held tokens without a catalogue price) | 73 | 34: 32 only other income and pass-through net, 2 other |
| trading cash vs on-chain ledger | 108 | 108 | 0 |
| non-trading cash vs on-chain ledger | 108 | 107 | 1, 10.000000 |
| observed balance vs on-chain ledger | 108 | 108 | 0 |
| ledger result vs on-chain cash plus inventory value | 107 | 102 | 5, largest 74.419822 |

Among the 34 result differences, the median absolute value is 4.0795, the 90th percentile 117.485246 and the largest 553.980086 (`0x8491a9ac…9260`). That largest one is 518.49 of pass-through net and 35.49 of maker rebates.

### Accounts opened

- **`0xe725c941…cf6c`, cash residual -10.000000.** Two transactions paid 5.000000 each to an exchange contract: one to the V1 CTF Exchange (block 86043513), one to the CTF Exchange (2026) (block 86043536). Neither has an activity row, and neither moved an outcome token of the account. `funding.cash_flows` keeps them out of funding, because they move collateral with trading contracts only. The ledger books nothing for them, because no row and no token moved. The on-chain ledger counts them as non-trading cash out, which is why the non-trading comparison differs by the same 10.000000. The residual is made of those two transfers exactly. A later inspection of the same published archives (2026-11-29) found no support for a pagination, incomplete-activity, decimal, fee, USDC/USDC.e, split/merge/redemption, migration or smart-wallet explanation: the activity and trades feeds are each one complete page with only the later 2.929 fill; `chain_deltas` for both payments are cash out with an empty token map; the account is an EOA; data-completion records one chain fill, none missing from the API, and books the same 10.00 as non-trading cash out (`ledger_build.py` treats a cash-only transaction as non-trading). The archives do not include the full receipts, so they do not show whether the 5.00 stayed in the exchange or moved to another address. The residual is therefore unexplained ground truth in the inputs, not a forced close and not a change of the booking rule (see `test_collateral_from_a_trading_contract_without_activity_row_is_left_unbooked_and_named`).
- **`0xafd88b3e…24e7`, holdings difference -74.420000.** The ledger still holds 74.42 "No" shares of "US x Iran permanent peace deal by May 31, 2026?", worth 1 each at resolution, and 33.53 "No" shares of the June 30 market, worth 0. The chain shows both lots sent to `0x57e3726d…` without payment, in transactions at blocks 86506976 and 86507002. Those blocks come after the last block the exact ledger read: the account had been silent for more than 30 days, so `wallet_ledger` stopped at block 86502547, 400,000 blocks after its last activity row. The ledger states this limit, and the reconciliation measures it: 74.42. The cash identity closes. Once the pass-through net (-0.026949) is set aside, the on-chain ledger's net result agrees with the cash-implied result within 0.0002. Outcome tokens that leave the account outside a trade make a ledger result that is too high by their value.
- **Four accounts whose ledger result differs from the on-chain ledger while the result identity agrees** (`0xadd9ab62…`, -8.8375; `0xbcc4c697…`, 13.8174; `0xf35bb28e…`, 5.3470; `0xda899638…`, -0.0739). Trading cash agrees, and the holdings agree with the chain. The whole difference is in the valuation of open positions:
  - the package prices from the archived catalogue, which marks some markets resolved and others at its own mark;
  - the on-chain ledger uses the last CLOB price at the end of the window.

## Limits

- The observed balance is computed from the same archived transfers that `funding.cash_flows` reads, so the part "collateral the scanned transfers do not explain" is zero by construction here. It is checked apart against the on-chain ledger, whose logs were collected independently and reconciled with `balanceOf`. That check agrees on all 108 accounts. It equals the balance held only if the account held no collateral before block 33605403.
- The value held uses token transfers from the start of each account's archived token scan, not from the start of the collateral window. Tokens moved before that start are not counted.
- The value held and the ledger use the same catalogue prices. The result identity therefore tests quantities, not prices.
- A closure shows that two reconstructions agree. It does not show where the deposits came from, who controls an account, or that no two errors offset.
- The exact ledger books a gift of outcome tokens as an acquisition at no cost, and both sides of the result identity then move alike. Such a gift is visible only through the `CHAIN_TRANSACTION_WITHOUT_API_ROW` flag (see the test `test_exact_ledger_books_the_gift_at_no_cost_and_neither_identity_sees_it`).
- By design, other income and pass-through net make the result identity differ. They are reported as parts and are not folded into the ledger result.
- `verify.py` reproduces the table from the inputs. It does not show that the inputs are what the chain holds.

Run `python3 -B verify.py` from anywhere (about 11 seconds). It exits 1 if an input hash or an output differs. `python3 -B verify.py --write` rewrites the outputs.
