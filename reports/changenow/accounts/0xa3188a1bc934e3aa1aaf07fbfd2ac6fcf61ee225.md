# Culou

- Trading wallet: `0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225` (Deposit Wallet), [public profile](https://polymarket.com/profile/0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225)
- Public name published by Polymarket: Culou. A public name is a pseudonym, not a person.
- Keys read on-chain for this wallet: `0x2100a1961bd9144b66738499d8ee1ec7d367e44d`. ERC-1967 beacon proxy; official factory or beacon in its code: True; owner() = 0x2100a1961bd9144b66738499d8ee1ec7d367e44d. A key is not a person either.
- First trade ever: 2026-11-15 13:46:37 UTC. Last trade: 2026-11-15 18:24:13 UTC.

## Totals by week

| Week | Inflow tx | Inflows USD | Outflow tx | Outflows USD | Gross USD | Net flow USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-W46 | 1 | 445.55 | 0 | 0.00 | 445.55 | 445.55 |

## Retained transactions

| UTC | Direction | Network | Block | ChangeNOW-side tx | From | To | Token contract | Quantity | USD | Level |
| --- | --- | --- | ---: | --- | --- | --- | --- | ---: | ---: | --- |
| 2026-11-15 13:40:23 | FUNDING | Ethereum | 26420764 | [0x4ed1…5b4b](https://etherscan.io/tx/0x4ed176ba12ce2115ea6dc4df1511bd0f5c11c77ada2b4d8b4b6609d501305b4b) | `0x64cdaa89629fe003eaa31b480d8b63372d109a53` | `0xf029904107eb9a1b50c7a2a204f80737fd2a27f7` | `0xdac17f958d2ee523a2206206994597c13d831ec7` | 445.802452 USDT | 445.55 | CONFIRMED |

USD is the quantity times the DeFiLlama price of that token nearest to the transaction, within one hour. Each price and its own timestamp are in `transactions.csv`.

## Fund paths, hop by hop

### 1. FUNDING of 445.802452 USDT (445.55 USD), 2026-11-15 13:40:23 UTC

1. **CHANGENOW_PAYOUT** on Ethereum, block 26420764, 2026-11-15 13:40:23 UTC: `0x64cdaa89629fe003eaa31b480d8b63372d109a53` to `0xf029904107eb9a1b50c7a2a204f80737fd2a27f7`, 445802452 raw units of `0xdac17f958d2ee523a2206206994597c13d831ec7`, tx [0x4ed1…5b4b](https://etherscan.io/tx/0x4ed176ba12ce2115ea6dc4df1511bd0f5c11c77ada2b4d8b4b6609d501305b4b), log 66. A payout wallet attributed to ChangeNOW sends the asset. Attributed part: 445802452 of 445802452 raw units.
2. **RELAY_ORDER** on Ethereum, block 26420765, 2026-11-15 13:40:35 UTC: `0xf029904107eb9a1b50c7a2a204f80737fd2a27f7` to `0x4cd00e387622c35bddb9b4c962c136462338bc31`, 445802452 raw units of `0xdac17f958d2ee523a2206206994597c13d831ec7`, tx [0x3869…3456](https://etherscan.io/tx/0x38696688291dd54f35e654eb61b952f1ee91594454679a6bdf41045cdb7c3456), log 370. Deposit into the Relay escrow. The escrow log and the calldata of the solver's payment carry the same order id. Order `0xe53aeacf955a31652be64abc622cc0cc3f932c3eb4988d41f73ec945c6a33243`; solver payment [0x07fd…f74a](https://polygonscan.com/tx/0x07fdf51d2f84c27b834887feb27172e89f597e4751f05900f67d14f67e60f74a) on Polygon, 445619150 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`.
3. **TRANSFER** on Polygon, block 97363071, 2026-11-15 13:41:16 UTC: `0xf70da97812cb96acdf810712aa562db8dfa3dbef` to `0xf029904107eb9a1b50c7a2a204f80737fd2a27f7`, 445619150 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`, tx [0x07fd…f74a](https://polygonscan.com/tx/0x07fdf51d2f84c27b834887feb27172e89f597e4751f05900f67d14f67e60f74a), log 264. A plain transfer between two addresses. Accepted because it is the only inflow that can have paid the next step; balance held before it: 0.
4. **CONVERSION_1_TO_1** on Polygon, block 97363075, 2026-11-15 13:41:22 UTC: `0xf029904107eb9a1b50c7a2a204f80737fd2a27f7` to `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, 445619150 raw units of `0x2791bca1f2de4661ed88a30c99a7a9449aa84174`, tx [0xb880…589d](https://polygonscan.com/tx/0xb880d35bfcc09a06ecc779c579dc7c02df8b4391003d54058698e2d0946c589d), log 562. Collateral conversion between USDC.e and pUSD: the same amount on both legs, inside one transaction.
5. **CREDIT_TO_WALLET** on Polygon, block 97363075, 2026-11-15 13:41:22 UTC: `0x0000000000000000000000000000000000000000` to `0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225`, 445619150 raw units of `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb`, tx [0xb880…589d](https://polygonscan.com/tx/0xb880d35bfcc09a06ecc779c579dc7c02df8b4391003d54058698e2d0946c589d), log 564.

Attribution bound: outflow of 445802452 raw units; balance held before the first tracked inflow 0; other inflows in between 0; attributed 445802452. Only the part that other money could not have covered is attributed.

## Addresses on these paths

| Address | Role on the paths | Times seen |
| --- | --- | ---: |
| `0xf029904107eb9a1b50c7a2a204f80737fd2a27f7` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 4 |
| `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 1 |
| `0xf70da97812cb96acdf810712aa562db8dfa3dbef` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 1 |
| `0x4cd00e387622c35bddb9b4c962c136462338bc31` | pass-through or first counterparty of the ChangeNOW transfer (function only, no owner asserted beyond the keys above) | 1 |

## ChangeNOW attribution of the service wallets involved

| Service wallet | Tier | Labels | Independent label lineages | Basis |
| --- | --- | --- | ---: | --- |
| `0x64cdaa89629fe003eaa31b480d8b63372d109a53` | B_STRUCTURAL | no public label | 0 | S1 funded within a day of its first transaction by labelled 0x59855c07cdd4924609df4f5f175da3188699932f, 0xeba88149813bec1cccccfdb0dacefaaa5de94cb1: 2 transfer(s), first 0.15 ETH at 2026-08-10 12:31:47 UTC, tx 0xaf1dbb38bdcd10fceca18f6e95cb64ac41763efd56b07eca51b227cf7ffb9570 |

Tier A is a public explorer label. Tier B has no public label: it was funded at creation by a labelled ChangeNOW wallet and behaved as a service wallet during the week. Either way, the attribution is to the service's infrastructure, never to one exchange order.

## Markets traded during the latest week read

| Market | Trades | USD | First trade UTC | Last trade UTC |
| --- | ---: | ---: | --- | --- |
| W15 Paris: Warda Ait el Bachir vs Sophie Martin AND M15 Santa Cruz: Guillermo Tunas vs Nicholas Van Aken AND Metz: Lenny Couturier vs Jonas Forejtek AND ATP World Tour Finals, John McEnroe Group: Alexander Zverev vs Rafael Jodar AND Montevideo: Nicolas Kicker vs Boris Arias AND Montevideo: Francisco Llanes vs Bruno Fernandez AND W15 São Carlos: Marie Mettraux vs Barbara Gatica AND Will CD Tenerife win on 2026-11-15? | 1 | 200.00 | 2026-11-15 13:54:38 | 2026-11-15 13:54:38 |
| Will Arsenal WFC win on 2026-11-15? AND Will AS Cannes win on 2026-11-15? AND Will Spezia Calcio win on 2026-11-15? AND Will Aston Villa WFC win on 2026-11-15? AND Will AS Saint-Étienne win on 2026-11-15? AND Will Wolverhampton Wanderers WFC win on 2026-11-15? AND Will Finland win on 2026-11-15? AND Will West Ham United FC win on 2026-11-15? | 2 | 119.35 | 2026-11-15 13:50:05 | 2026-11-15 18:21:07 |
| Metz: Lenny Couturier vs Jonas Forejtek AND ATP World Tour Finals, John McEnroe Group: Alexander Zverev vs Rafael Jodar AND Montevideo: Nicolas Kicker vs Boris Arias AND M15 Roldan: Juan Estevez vs Rocco Valente AND Will Atletico Madrid B win on 2026-11-15? AND Will Latvia win on 2026-11-15? AND Will CD Tenerife win on 2026-11-15? | 1 | 100.00 | 2026-11-15 13:46:37 | 2026-11-15 13:46:37 |
| Montevideo: Gonzalo Villanueva vs Nicolas Barrientos AND Metz: Lenny Couturier vs Jonas Forejtek AND Champaign: William Mroz vs Shunsuke Mitsui AND ATP World Tour Finals, John McEnroe Group: Alexander Zverev vs Rafael Jodar AND Montevideo: Nicolas Kicker vs Boris Arias AND Metz: Filippo Moroni vs Eliakim Coulibaly AND Montevideo: Nicolas Hollender vs Ryan Nijboer AND Montevideo: Francisco Llanes vs Bruno Fernandez AND Metz: Alejandro Moro Canas vs Robin Catry AND Montevideo: Carlos Sanchez Jover vs Ignacio Carou AND Drummondville: Adam Faragcao vs Hoyoung Roh AND Knoxville: Abedallah Shelbayh vs Clement Chidekh AND Will Finland win on 2026-11-15? AND Will CD Tenerife win on 2026-11-15? | 1 | 45.00 | 2026-11-15 14:03:16 | 2026-11-15 14:03:16 |
| Will Martinique win on 2026-11-16? AND Will Belgium win on 2026-11-15? AND Will Canada win on 2026-11-16? AND Will CD Cobreloa Calama win on 2026-11-15? AND Will Panama win on 2026-11-15? AND Will Tahiti win on 2026-11-17? AND Will Lithuania win on 2026-11-16? AND Will Slovenia win on 2026-11-16? AND Will Brazil win on 2026-11-17? AND Will Croatia win on 2026-11-15? AND Will Real Murcia CF win on 2026-11-15? AND Will Germany win on 2026-11-16? AND Will CD Godoy Cruz win on 2026-11-15? AND Will Switzerland win on 2026-11-16? AND Will Trinidad and Tobago win on 2026-11-16? | 1 | 19.36 | 2026-11-15 18:24:13 | 2026-11-15 18:24:13 |
| Orleans: Otto Virtanen vs Nishesh Basavareddy AND Pacers vs. 76ers AND Texans vs. Browns AND Jaguars vs. Titans AND Knoxville: Abedallah Shelbayh vs Clement Chidekh AND Will Albania win on 2026-11-15? AND Will Croatia win on 2026-11-15? AND Will West Ham United FC win on 2026-11-15? | 1 | 0.61 | 2026-11-15 16:48:16 | 2026-11-15 16:48:16 |

## Limits and other explanations

- The path proves that these funds moved between the service's wallets and this trading wallet. It does not prove who gave the instruction, nor that one person controls every address on the path.
- A ChangeNOW payout can be a swap ordered by the account holder, a payment sent by someone else through the service, or a payout of a partner product that uses the same infrastructure. The chain does not tell them apart.
- What entered the service on the other side of a swap (asset, chain, sender) is not public and is not inferred here.
- Amounts are lower bounds where the intermediate address held other money. Transfers outside the blocks read, on chains not read, or in assets not followed are missing.
- Trading after a funding is ordinary behaviour. Nothing here is evidence of inside information or of any offence.
