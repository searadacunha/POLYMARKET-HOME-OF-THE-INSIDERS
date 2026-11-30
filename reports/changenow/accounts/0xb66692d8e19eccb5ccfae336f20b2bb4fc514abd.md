# celia-un

- Trading wallet: `0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd` (Deposit Wallet), [public profile](https://polymarket.com/profile/0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd)
- Public name published by Polymarket: celia-un. A public name is a pseudonym, not a person.
- Keys read on-chain for this wallet: `0x4440421933dcecd423dc60baac7ac9a2242500a7`. ERC-1967 beacon proxy; official factory or beacon in its code: True; owner() = 0x4440421933dcecd423dc60baac7ac9a2242500a7. A key is not a person either.
- First trade ever: 2026-11-08 05:20:16 UTC. Last trade: 2026-11-12 05:33:45 UTC.

## Totals by week

| Week | Inflow tx | Inflows USD | Outflow tx | Outflows USD | Gross USD | Net flow USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-W46 | 1 | 87.68 | 1 | 43.98 | 131.66 | 43.70 |

## Retained transactions

| UTC | Direction | Network | Block | ChangeNOW-side tx | From | To | Token contract | Quantity | USD | Level |
| --- | --- | --- | ---: | --- | --- | --- | --- | ---: | ---: | --- |
| 2026-11-11 23:29:07 | FUNDING | Polygon | 97156194 | [0xb76d…04ab](https://polygonscan.com/tx/0xb76d80cdb0c62f05504544836afb1408e15b8cb32b55471110f33ab5619204ab) | `0xf2020cbfc13fd5d4cb2da0ff8ae2d2c093c1c423` | `0xa67e60236d18b5f90970974f9c1e8819b4f99eb7` | `0x3c499c542cef5e3811e1192ce70d8cc03d5c3359` | 87.721516 USDC | 87.68 | CONFIRMED |
| 2026-11-11 23:47:39 | WITHDRAWAL | Polygon | 97156935 | [0xbc8b…4dac](https://polygonscan.com/tx/0xbc8b5e4bffcc16de35c4923fd9c60c7bd17151b000ef169e5a5aae2bec0d4dac) | `0xb91bd38e2d09bc1e628cdc97f400445aef5dd5a2` | `0xf0119f6692ee21da913984113384bcde1e672f84` | `0x2791bca1f2de4661ed88a30c99a7a9449aa84174` | 44.000000 USDC.e | 43.98 | CONFIRMED |

USD is the quantity times the DeFiLlama price of that token nearest to the transaction, within one hour. Each price and its own timestamp are in `transactions.csv`.

## Fund paths, hop by hop

### 1. FUNDING of 87.721516 USDC (87.68 USD), 2026-11-11 23:29:07 UTC

1. **CHANGENOW_PAYOUT** on Polygon, block 97156194, 2026-11-11 23:29:07 UTC: `0xf2020cbfc13fd5d4cb2da0ff8ae2d2c093c1c423` to `0xa67e60236d18b5f90970974f9c1e8819b4f99eb7`, 87721516 raw units of `0x3c499c542cef5e3811e1192ce70d8cc03d5c3359`, tx [0xb76d…04ab](https://polygonscan.com/tx/0xb76d80cdb0c62f05504544836afb1408e15b8cb32b55471110f33ab5619204ab), log 18. A payout wallet attributed to ChangeNOW sends the asset. Attributed part: 87721516 of 87721516 raw units.
2. **RELAY_ORDER** on Polygon, block 97156198, 2026-11-11 23:29:13 UTC: `0xa67e60236d18b5f90970974f9c1e8819b4f99eb7` to `0x4cd00e387622c35bddb9b4c962c136462338bc31`, 87721516 raw units of `0x3c499c542cef5e3811e1192ce70d8cc03d5c3359`, tx [0x1b1c…8992](https://polygonscan.com/tx/0x1b1cef67261808029e486f8ab74f116fab6a59d17f94ab5e4d9245b6960b8992), log 307. Deposit into the Relay escrow. The escrow log and the calldata of the solver's payment carry the same order id. Order `0xe674cd34a198952e0c610602ec5b39ccf27c9c4e71afec953b0921da8c7275ac`; solver payment [0x2db4…94e2](https://polygonscan.com/tx/0x2db4e03fbfa63712ceb6a6b87bf37486c7da75933deac85c78dde666a07194e2) on Polygon, 87721516 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`.
3. **TRANSFER** on Polygon, block 97156199, 2026-11-11 23:29:15 UTC: `0xf70da97812cb96acdf810712aa562db8dfa3dbef` to `0xa67e60236d18b5f90970974f9c1e8819b4f99eb7`, 87721516 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`, tx [0x2db4…94e2](https://polygonscan.com/tx/0x2db4e03fbfa63712ceb6a6b87bf37486c7da75933deac85c78dde666a07194e2), log 103. A plain transfer between two addresses. Accepted because it is the only inflow that can have paid the next step; balance held before it: 0.
4. **CONVERSION_1_TO_1** on Polygon, block 97156203, 2026-11-11 23:29:21 UTC: `0xa67e60236d18b5f90970974f9c1e8819b4f99eb7` to `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, 87721516 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`, tx [0x1679…37af](https://polygonscan.com/tx/0x1679e3b69899f72ea0ff9e29af7f1545dd289f8693bae966a72a15fd0f7a37af), log 244. Collateral conversion between USDC.e and pUSD: the same amount on both legs, inside one transaction.
5. **CREDIT_TO_WALLET** on Polygon, block 97156203, 2026-11-11 23:29:21 UTC: `0x0000000000000000000000000000000000000000` to `0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd`, 87721516 raw units of `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, tx [0x1679…37af](https://polygonscan.com/tx/0x1679e3b69899f72ea0ff9e29af7f1545dd289f8693bae966a72a15fd0f7a37af), log 246.

Attribution bound: outflow of 87721516 raw units; balance held before the first tracked inflow 0; other inflows in between 0; attributed 87721516. Only the part that other money could not have covered is attributed.

### 2. WITHDRAWAL of 44.000000 USDC.e (43.98 USD), 2026-11-11 23:47:39 UTC

1. **POLYMARKET_WALLET_DEBIT** on Polygon, block 97156927, 2026-11-11 23:47:27 UTC: `0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd` to `0xb91bd38e2d09bc1e628cdc97f400445aef5dd5a2`, 44000000 raw units of `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, tx [0x887e…9d0b](https://polygonscan.com/tx/0x887e73f7f11b113e63bb8e99eb3ee13a368921aa0616347ef13818e11bbb9d0b), log 1251. The Polymarket trading wallet sends the collateral out. Attributed part: 44000000 of 44000000 raw units.
2. **CONVERSION_1_TO_1** on Polygon, block 97156931, 2026-11-11 23:47:33 UTC: `0xb91bd38e2d09bc1e628cdc97f400445aef5dd5a2` to `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, 44000000 raw units of `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, tx [0xfd67…b418](https://polygonscan.com/tx/0xfd67def6a21bbdd778c569175605eb05fd5950cef657acd361cea57e3883b418), log 738. Collateral conversion between USDC.e and pUSD: the same amount on both legs, inside one transaction.
3. **TRANSFER** on Polygon, block 97156931, 2026-11-11 23:47:33 UTC: `0xc417fd8e9661c0d2120b64a04bb3278c17e99db1` to `0xb91bd38e2d09bc1e628cdc97f400445aef5dd5a2`, 44000000 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`, tx [0xfd67…b418](https://polygonscan.com/tx/0xfd67def6a21bbdd778c569175605eb05fd5950cef657acd361cea57e3883b418), log 739. A plain transfer between two addresses. Accepted because it is the only inflow that can have paid the next step; balance held before it: 0.
4. **DEPOSIT_INTO_CHANGENOW_ADDRESS** on Polygon, block 97156935, 2026-11-11 23:47:39 UTC: `0xb91bd38e2d09bc1e628cdc97f400445aef5dd5a2` to `0xf0119f6692ee21da913984113384bcde1e672f84`, 44000000 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`, tx [0xbc8b…4dac](https://polygonscan.com/tx/0xbc8b5e4bffcc16de35c4923fd9c60c7bd17151b000ef169e5a5aae2bec0d4dac), log 688. This address is a one-time ChangeNOW deposit address by structure: it swept into `0xf2020cbfc13fd5d4cb2da0ff8ae2d2c093c1c423` during the week.

Attribution bound: outflow of 44000000 raw units; balance held before the first tracked inflow 0; other inflows in between 0; attributed 44000000. Only the part that other money could not have covered is attributed.

## Addresses on these paths

| Address | Role on the paths | Times seen |
| --- | --- | ---: |
| `0xa67e60236d18b5f90970974f9c1e8819b4f99eb7` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 4 |
| `0xb91bd38e2d09bc1e628cdc97f400445aef5dd5a2` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 3 |
| `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 2 |
| `0xf70da97812cb96acdf810712aa562db8dfa3dbef` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 1 |
| `0x4cd00e387622c35bddb9b4c962c136462338bc31` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 1 |
| `0xc417fd8e9661c0d2120b64a04bb3278c17e99db1` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 1 |

## ChangeNOW attribution of the service wallets involved

| Service wallet | Tier | Labels | Independent label lineages | Basis |
| --- | --- | --- | ---: | --- |
| `0xf2020cbfc13fd5d4cb2da0ff8ae2d2c093c1c423` | B_STRUCTURAL | ChangeNOW candidate, unconfirmed | 0 | S1 funded within a day of its first transaction by labelled 0x4958f6c329b61404b1cfd0ec8a44600a9486bd0a: 3 transfer(s), first 10 USDT0 at 2026-04-14 14:28:27 UTC, tx 0x9c631b12f0d70030d4dbb5397fae3051b94a56a55dd44b8404f06bde562bdbd1; S3 early transfer with another candidate, 0x6976d8025229db5f54bc899dd3dbc9285423896b (tx 0x47b16a6e5763dd6bc253c4527f1d04c88401ee98c883e149cb063602b0a294eb); S4 investigations/changenow-polymarket/sources/case_03_firm_verdict.md (controlled order of June 2026 paid from this address) |

Tier A is a public explorer label. Tier B has no public label: it was funded at creation by a labelled ChangeNOW wallet and behaved as a service wallet during the week. Either way, the attribution is to the service's infrastructure, never to one exchange order.

## Markets traded during the latest week read

| Market | Trades | USD | First trade UTC | Last trade UTC |
| --- | ---: | ---: | --- | --- |
| Solana Up or Down - November 11, 9:15PM-9:30PM ET | 2 | 2.34 | 2026-11-12 02:17:36 | 2026-11-12 02:18:21 |
| Bitcoin Up or Down - November 11, 8:00PM-8:15PM ET | 2 | 2.12 | 2026-11-12 01:02:28 | 2026-11-12 01:02:54 |
| Solana Up or Down - November 11, 8:00PM-8:15PM ET | 2 | 2.12 | 2026-11-12 01:02:34 | 2026-11-12 01:02:57 |
| Ethereum Up or Down - November 11, 10:30PM-10:45PM ET | 2 | 2.12 | 2026-11-12 03:37:33 | 2026-11-12 03:39:28 |
| Solana Up or Down - November 11, 8:45PM-9:00PM ET | 2 | 2.11 | 2026-11-12 01:49:49 | 2026-11-12 01:50:13 |
| Ethereum Up or Down - November 12, 12:15AM-12:30AM ET | 2 | 2.11 | 2026-11-12 05:18:06 | 2026-11-12 05:18:27 |
| Bitcoin Up or Down - November 11, 10:30PM-10:45PM ET | 2 | 2.10 | 2026-11-12 03:33:45 | 2026-11-12 03:33:57 |
| XRP Up or Down - November 11, 9:15PM-9:30PM ET | 2 | 2.10 | 2026-11-12 02:17:49 | 2026-11-12 02:18:03 |
| Dogecoin Up or Down - November 11, 10:30PM-10:45PM ET | 2 | 2.09 | 2026-11-12 03:37:43 | 2026-11-12 03:39:30 |
| BNB Up or Down - November 11, 8:00PM-8:15PM ET | 2 | 2.09 | 2026-11-12 01:02:33 | 2026-11-12 01:03:07 |
| Solana Up or Down - November 11, 8:15PM-8:30PM ET | 2 | 2.09 | 2026-11-12 01:21:34 | 2026-11-12 01:22:57 |
| Solana Up or Down - November 11, 11:45PM-12:00AM ET | 2 | 2.08 | 2026-11-12 04:46:19 | 2026-11-12 04:50:40 |
| XRP Up or Down - November 11, 10:30PM-10:45PM ET | 2 | 2.08 | 2026-11-12 03:34:04 | 2026-11-12 03:35:39 |
| XRP Up or Down - November 12, 12:00AM-12:15AM ET | 2 | 2.08 | 2026-11-12 05:03:46 | 2026-11-12 05:04:04 |
| Solana Up or Down - November 11, 9:00PM-9:15PM ET | 2 | 2.08 | 2026-11-12 02:06:54 | 2026-11-12 02:07:07 |

## Limits and other explanations

- The path proves that these funds moved between the service's wallets and this trading wallet. It does not prove who gave the instruction, nor that one person controls every address on the path.
- A ChangeNOW payout can be a swap ordered by the account holder, a payment sent by someone else through the service, or a payout of a partner product that uses the same infrastructure. The chain does not tell them apart.
- What entered the service on the other side of a swap (asset, chain, sender) is not public and is not inferred here.
- Amounts are lower bounds where the intermediate address held other money. Transfers outside the blocks read, on chains not read, or in assets not followed are missing.
- Trading after a funding is ordinary behaviour. Nothing here is evidence of inside information or of any offence.
