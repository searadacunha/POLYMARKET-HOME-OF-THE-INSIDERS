# Coverage of week 2026-W46

**Provisional: the week is not over.** Data stop at the last settled block of each chain: Ethereum to block 26421381 (2026-11-15 15:44:23 UTC); Polygon to block 97368378 (2026-11-15 15:53:56 UTC); Base to block 57844920 (2026-11-15 16:15:59 UTC). Later transfers of this week are missing and the figures will change.

This is a partial census. An account missing from the ranking has not been shown to be unrelated to ChangeNOW: it has only not been found by the reads below.

## Networks and blocks read

| Network | First block | Last block read | Blocks | Settled by | Week closed | Registry addresses that signed a transaction | Native transfers |
| --- | ---: | ---: | ---: | --- | --- | ---: | --- |
| Ethereum | 26373603 | 26421381 | 47779 | finalized | no | 8 | Etherscan lists, count checked against account nonces |
| Polygon | 96984629 | 97368378 | 383750 | finalized | no | 4 | from logs |
| Base | 54960122 | 57844920 | 2884799 | finalized | no | 1 | not read |

## What was read on each network

### Ethereum

| Stream | Rows | Log windows | Other log shapes |
| --- | ---: | ---: | ---: |
| reg_out | 24857 | 5 | 0 |
| reg_in | 40926 | 5 | 0 |
| native | 73301 |  |  |

- Payout sources used (registered, tier A or B, measured role PAYOUT_HOT): `0x3f3ee0a9cac2d01db44001eca3e8382fbe40207b`, `0x64cdaa89629fe003eaa31b480d8b63372d109a53`.
- Gas funders measured: `0x300773969b499b9768267e0c5a049f7751de79e7`.
- Payouts to outside addresses: 31002 to 13847 recipients. Set aside and counted: 626 transfers between registered addresses, 59 to the service's own deposit addresses, 8927 rows in tokens without a trusted price (look-alike tokens included).
- One-time deposit addresses found: 31340 funded with gas by the service and swept into it, 14746 plain keys that signed one or two transactions in their life. Other senders into the sources, not treated as deposit addresses (treasury, exchanges, unknown): 511.
- Customer deposits read into those addresses: 26754 from 11475 senders. Deposit addresses with no customer transfer read: 20187. Native deposits NOT read on this network: the senders of native coin into deposit addresses are unknown.

### Polygon

| Stream | Rows | Log windows | Other log shapes |
| --- | ---: | ---: | ---: |
| reg_out | 4548 | 20 | 0 |
| reg_in | 3552 | 20 | 0 |
| reg_nat_out | 3954 | 20 | 0 |
| reg_nat_in | 861 | 20 | 0 |

- Payout sources used (registered, tier A or B, measured role PAYOUT_HOT): `0x6976d8025229db5f54bc899dd3dbc9285423896b`, `0xf2020cbfc13fd5d4cb2da0ff8ae2d2c093c1c423`.
- Gas funders measured: `0x0e2ea4d1ae07cf636e6fdde4ac89891f9dd63e2b`.
- Payouts to outside addresses: 4515 to 2045 recipients. Set aside and counted: 86 transfers between registered addresses, 5 to the service's own deposit addresses, 558 rows in tokens without a trusted price (look-alike tokens included).
- One-time deposit addresses found: 3151 funded with gas by the service and swept into it, 737 plain keys that signed one or two transactions in their life. Other senders into the sources, not treated as deposit addresses (treasury, exchanges, unknown): 20.
- Customer deposits read into those addresses: 4117 from 1744 senders. Deposit addresses with no customer transfer read: 17. Native deposits read from logs.

### Base

| Stream | Rows | Log windows | Other log shapes |
| --- | ---: | ---: | ---: |
| reg_out | 1574 | 2885 | 0 |
| reg_in | 1880 | 2885 | 1 |

- Payout sources used (registered, tier A or B, measured role PAYOUT_HOT): `0xf9a316b8044e757cf709f390583e671e0c087338`.
- Gas funders measured: none.
- Payouts to outside addresses: 1239 to 309 recipients. Set aside and counted: 0 transfers between registered addresses, 0 to the service's own deposit addresses, 347 rows in tokens without a trusted price (look-alike tokens included).
- One-time deposit addresses found: 0 funded with gas by the service and swept into it, 1241 plain keys that signed one or two transactions in their life. Other senders into the sources, not treated as deposit addresses (treasury, exchanges, unknown): 324.
- Customer deposits read into those addresses: 1270 from 526 senders. Deposit addresses with no customer transfer read: 18. Native deposits NOT read on this network: the senders of native coin into deposit addresses are unknown. Transfers into deposit addresses were read for the 13 tokens these addresses swept into the service during the week: the node that serves a whole week of this network needs the token contracts named.

## Polymarket accounts examined

- Counterparties tested against Polymarket: 27833 addresses (payout recipients and deposit senders of every network read).
- Of these, trading wallets themselves: 4. Keys that own at least one trading wallet (Deposit Wallet, Safe or legacy proxy, proven on-chain): 573.
- Collateral sent on Polygon by payout recipients of every network: 4775 transfers from 16087 addresses, 0 addresses set aside as too active to read.
- Credits of wallets owned by a payout recipient: 3447 transfers into 315 wallets, 0 set aside.
- Collateral received on Polygon by deposit senders: 133487 transfers into 1744 addresses, 0 set aside.
- Walks: FUNDING:CONFIRMED 45, FUNDING:NOT_ORIGIN 597, FUNDING:UNRESOLVED 210, WITHDRAWAL:CONFIRMED 44, WITHDRAWAL:NOT_ORIGIN 3, WITHDRAWAL:UNRESOLVED 52.
- Confirmed accounts: 55. Probable: 4. Hypothetical: 641.

The Polymarket side is checked in both directions. From ChangeNOW: every payout recipient and deposit sender is tested. From Polymarket: every credit of a wallet owned by a recipient is walked back to its origin, and every deposit into a ChangeNOW address by a sender fed by a trading wallet is walked back to that wallet. Accounts with no on-chain tie to a counterparty are not examined: the whole population of Polymarket deposits is not scanned.

## Size of the ChangeNOW population read

| Network and side | Transfers | Addresses | USD, one price an hour | Transfers without a price |
| --- | ---: | ---: | ---: | ---: |
| Polygon customer deposits | 4117 | 1744 | 1,555,240.82 | 213 |
| Polygon payouts | 4515 | 2045 | 924,109.71 | 205 |
| Ethereum customer deposits | 26754 | 11475 | 27,412,633.02 | 430 |
| Ethereum payouts | 31002 | 13847 | 50,189,261.75 | 530 |
| Base customer deposits | 1270 | 526 | 417,394.22 | 43 |
| Base payouts | 1239 | 309 | 602,926.13 | 87 |

Confirmed Polymarket flows are 12,469.74 USD of this population.

## Requests and errors

| Host and status | Requests |
| --- | ---: |
| 56.rpc.thirdweb.com:200 | 47 |
| 56.rpc.thirdweb.com:429 | 7 |
| api.avax.network:200 | 315 |
| api.etherscan.io:200 | 145 |
| base-rpc.publicnode.com:200 | 255 |
| base-rpc.publicnode.com:429 | 16 |
| coins.llama.fi:200 | 927 |
| data-api.polymarket.com:200 | 401 |
| ethereum-rpc.publicnode.com:200 | 763 |
| ethereum-rpc.publicnode.com:429 | 253 |
| gamma-api.polymarket.com:200 | 41 |
| gamma-api.polymarket.com:404 | 14 |
| gateway.tenderly.co:200 | 13072 |
| gateway.tenderly.co:429 | 1 |
| gateway.tenderly.co:transport | 1 |
| polygon-bor-rpc.publicnode.com:200 | 4192 |
| polygon-bor-rpc.publicnode.com:429 | 511 |
| polygon-bor-rpc.publicnode.com:transport | 1 |

A status other than 200 was retried or raised. No refusal was turned into an empty result. Etherscan pages are read until an empty page, because a short page was served in the middle of a list on 2026-11-14.

## Networks probed but not collected

For these networks the only question asked was whether a registered address signed a transaction during the week, read from account nonces at the first and last block.

| Network | Blocks | Registered addresses ever used there | Signed this week | Reading |
| --- | --- | ---: | ---: | --- |
| Optimism |  |  |  | probe failed, activity unknown: SourceError: chain 10: block 79792978 not served |
| BNB Chain |  |  |  | probe failed, activity unknown: SourceError: HTTP 429 for https://56.rpc.thirdweb.com: b'You are using a public-good RPC with strict rate limits. To lift these limits you can obtain an api key for free at  |
| Arbitrum | 522512201 to 524546802 | 6 | 0 | no registered address signed: nothing known to collect |
| Avalanche | 99802702 to 100417102 | 6 | 0 | no registered address signed: nothing known to collect |

No signature there does not mean no ChangeNOW activity: it means none of the addresses this register knows was used. The service's wallets on those networks are unknown to it.

## Not covered

- Networks with no registered address seen signing during the week, or with no free source for them: Arbitrum, Optimism, BNB Chain, Avalanche, World Chain. ChangeNOW certainly operates wallets there that this register does not know.
- Solana, Tron, Bitcoin, Monero and every non-EVM asset. A payout or a deposit on those networks is invisible here.
- Native transfers on Base, and native deposits into deposit addresses on Ethereum: no free list serves them.
- Payout wallets that carry no public label and are not tied to a labelled wallet at creation. Their flows are absent, not refuted.
- Paths that change asset outside the collateral conversions and Relay orders followed here (a swap on an exchange or a pool, another bridge). They stop as unresolved and are at best probable.
- Relay orders whose origin is on a network not read (BNB Chain, Solana and others).
- The other side of each swap inside the service. It is not public.
