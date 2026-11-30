---
id: followup-verification-20261104
title: Follow-up verification and consolidated evidence for Ballon d'Or, Maduro and Iran investigations
state: IN_PROGRESS
updated_utc: 2026-11-04T12:00:00Z
origin: $HOME/Projects/Polymarket-Home-of-the-Insiders
version: fd5bdfa
---

## Objective

Reproduce and verify the key financial links, accounting reconciliations, and the resolved Relay exit trace from the Ballon d'Or, Maduro and Iran investigations. Produce a consolidated English report with sourced public-information timelines, transaction tables, reconciled accounting, and an assertion/evidence/status/limit table. Document all remaining open questions with their precise blockers.

## Actual state

- Verified the two USDC transfers (2,210 and 2,960) from brace227 key to owner of wallet 0xa8e64a3c…74a5
- Verified the complete activity of wallet 0xa8e64a3c…74a5: 2 deposits, 16 Kane trades ($5,164.99), 1 redemption ($8,061.89), 1 withdrawal ($8,061.90)
- Verified the Relay trace: 2,969.568353 mUSD from 0x48ec106c…b12d via Relay Ethereum→Monad on 2026-10-29 16:35:35/16:36:04 UTC, 29 seconds apart, vault deposit crediting 2,904.308540 vmUSD to 0xea1a3f32…454b
- Verified Maduro/Iran 8-account network accounting: PnL $509,993.24, external capital $151,084.40, external outflows $660,708.94, net external cash flow $509,624.54 (arithmetic audit 2026-11-04 corrects -$0.01 rounding)
- Reproduced key transaction paths: chileno777→TacticalInsiderNews, Mrs.Joker→Planktonbets, X34→Mrs.Joker, TRON exits via TA4chMzt/TDqSquXB
- Confirmed Ballon d'Or base rate invalidation: 48 of 78 comparator wallets unusable per counter-verification
- Branch created and up to date with main (fd5bdfa)

## Conclusions

Financial links are reproduced and verified. The Relay exit is resolved with archived evidence. Accounting is reconciled. Public-information timeline and open questions are documented with precise blockers. No insider trading conclusion is reached; the evidence establishes financial relationships and trading activity only.

## Limits

- BSC and Base histories not available (anti-bot, no free RPC)
- KuCoin Hot Wallet 2 and Revolut labels single-source
- Services (ChangeNOW, n.exchange, 0xed9c6843, TA4chMzt) stop traces at private customer records
- mUSD-to-USDC conversion and competing inflows to owner key 0x48ec106c…b12d prevent full attribution of the 2,969.57 mUSD Relay payment to Polymarket winnings
- Human controller of 0xea1a3f32…454b not identified
- Maduro/Iran earliest public information at the minute not independently re-verified; Caracas/CENTCOM timestamps from July chronology not re-checked
- No independent audit in the strong sense (same model family for cross-checks)

## Links

- ballon-dor-flow-trace:F-001, F-003, F-006, F-008, F-011, F-012
- ballon-dor-wallets:F-001, F-002, F-003, F-014, F-015, F-022, F-023
- maduro-iran:F-001, F-002, F-010
- research_notes/relay-followup-2026-11-04:REPORT.md, verify.py