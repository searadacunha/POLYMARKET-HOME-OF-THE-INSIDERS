# Deposit address or shared wallet: a run of `phi_forensics.addresses` on published case data

Date: 29 November 2026. This is a consistency check of a new toolkit function against address kinds that earlier case work of this repository established. It is not an independent validation: the labels come from the same repository, partly from third-party explorers that it quotes.

## Question

Does `phi_forensics.addresses.classify`, given only transfer rows, call a single-customer deposit address a deposit address, a hot wallet shared, and a personal wallet neither, on addresses whose kind was established earlier?

## Method

`classify(address, rows, collects)` reads the rows of one address and, in `collects`, how many distinct senders each of its destinations has. The rules, in order:

1. at least 50 distinct senders or 50 distinct recipients: `SHARED_COLLECTOR_OR_HOT_WALLET`;
2. no receipt or no payment: `NOT_SHOWN`;
3. more than 10 recipients: `NOT_SHOWN`;
4. a token, other than one received only as gas top-ups, of which less than 99 % was paid on, or of which more was paid than received: `NOT_SHOWN`;
5. less than 99 % of such a token paid to destinations that collect from at least 50 senders: `NOT_SHOWN`;
6. otherwise `SINGLE_CUSTOMER_DEPOSIT_ADDRESS`.

The thresholds were fixed before this run and come from the notes of the repository: 50 is the payout-wallet line of the changenow-outflows plan and lies above the 26 senders seen on an HTX deposit address (changenow-proof F-012); 10 is `cluster.MAX_PERSONAL_FANOUT`; 99 % is the one percent of `funding.TIGHT_SHARE`; a gas top-up is a receipt followed within `funding.TIGHT_SECONDS` (one day) by a payment of another token.

Inputs, all read offline and listed with their SHA-256 in `inputs.sha256`:

| Group | Addresses | Rows | Kind established by | Fan-in of destinations |
|---|---|---|---|---|
| Solana, iran-solana-beneficiary note | 13 | archived `getTransactionsForAddress` pages; SOL system transfers and USDC/USDT token transfers of successful transactions | `labels.csv` and `REPORT.md` N1 to N5 | distinct senders in the archived rows of the destination, when it is archived |
| ChangeNOW tagged deposit addresses | 16 listed in `changenow-proof/sources/state/p14.json`, 13 with a recorded two-transaction history | rebuilt from p14 fields (sender, time, value, difference, delay, destination); the payment of 2 of them matches the raw row of changenow-outflows `old_runs` | the tag and section F of `ATTRIBUTION_EVIDENCE.md` | Hot Wallet 4: 515 senders in its last 1,000 transactions (`behave_cached.csv`) |
| Relay `0x7e67df45…` of changenow-proof F-004 | 1 | the 2 rows of `study_rows.jsonl.gz` | a hypothesis only | `0x3f3ee0a9…`: 560 senders in 1,000 transactions |
| Benchmark trading accounts | 108 | full collateral history, `ledger-benchmark-20261128/sources/data/collateral_full` | Polymarket trading accounts | senders counted among the 108 accounts only, a lower bound |

The Solana group is run twice, as declared before the run: on SOL, USDC and USDT, and on SOL alone.

## Result

Full table: `comparison.csv` (agreements and disagreements, one line per address and scope). Summary: `results.json`.

| Group | Established kind | Function's answer | Agree |
|---|---|---|---|
| ChangeNOW p14 | deposit address, 13 | deposit address, 13 | 13 of 13 |
| ChangeNOW p14 | deposit address, 3 | no rows published | not run |
| Solana | deposit address, 4 (Bybit, Crypto.com, two Polymarket bridge deposits) | `NOT_SHOWN`, 4 | 0 of 4 |
| Solana | hot wallet or distributor, 5 | shared 2 (Bybit Hot Wallet 10, Binance Hot Wallet 2), `NOT_SHOWN` 3 | 2 of 5 |
| Solana | personal wallet, 3 | `NOT_SHOWN` 2, shared 1 | 2 of 3 |
| Benchmark | trading account, 108 | `NOT_SHOWN` 99, shared 7, deposit address 2 | 99 of 108 |

Both Solana scopes give the same counts.

What the disagreements show:

- **No Solana deposit address is recognised.** For the Crypto.com deposit and the two Polymarket bridge deposits, every token received was paid on in full, to one destination, but that destination (Crypto.com Hot Wallet 6, the Relay address `7uTT8Xi5…`) has no archived history, so its fan-in is unknown and rule 5 refuses. For the Bybit deposit, the rows show 0.974798961 SOL more paid than received, so rule 4 calls the history incomplete. The 0.9905 SOL of the Privacy Cash withdrawal (`REPORT.md` N3) was credited by a program, not by a transfer instruction, so the parser does not see it; the remaining 0.015701039 SOL of difference is not explained here. In the three-token scope its USDC and USDT also go to Bybit Hot Wallets 6 and 2, which are not archived. The function answers `NOT_SHOWN`, never a wrong kind, but it does not reach the established answer.
- **Three hot wallets read on a ten-minute window are not called shared.** Kraken Hot Wallet 1 pays 43 recipients, KuCoin Hot Wallet 2 shows 8 receipts and 8 payments and pays more than it received in the window, the Bybit gas distributor pays 31 addresses with no receipt in its window. The limit of 50 is not reached in such short windows.
- **A personal memecoin trading wallet (`GJrHw6wS…`) is called shared**: it pays 62 distinct recipients (54 in SOL alone), swap pools and token accounts among them.
- **Seven active Polymarket trading accounts are called shared**: they receive collateral from up to 493 distinct senders, because fills move collateral between traders. They link nobody through those payments, but they are not hot wallets.
- **Two Polymarket trading accounts are called deposit addresses** (`0x4ba6325e…`, `0xcd3d65f3…`): they pay what they receive into the exchange contract `0xe1111800…` and the pUSD contract `0xc011a7e1…`, which many accounts pay. This is the case the docstring names: a wallet that empties itself into a wallet or contract that many pay directly cannot be told apart from a deposit address by rows. A caller who knows which destinations are contracts should leave them out of `collects`.
- **What does agree is the distinction the function is for.** The Solana beneficiary `4dLZQynk…` forwards everything within seconds to the Bybit deposit address, which collects from only 22 senders: it is not called a deposit address. The 13 ChangeNOW deposit addresses forward to Hot Wallet 4, which collects from 515.
- **Not scored.** The relay `0x7e67df45…` forwards 97.57 % of a 0.00247406 ETH receipt; the 0.00006 ETH left for the fee, which is not a row, is 2.4 % of it, so rule 4 refuses. The ChangeNOW deposit addresses forward between 99.20 % and 99.99 %, close to the same limit. The Solana relay `CN5kywyq…` keeps more than 1 % of its SOL in its window.

## Limits

- Consistency with this repository's case work, not an independent validation. The Solana labels come from one explorer quoted in `labels.csv`; the ChangeNOW kind rests on one tag family (changenow-proof `FALSE_POSITIVES.md`).
- The 13 ChangeNOW agreements are weak evidence: those addresses were selected by a tag and all have the textbook two-transaction shape, and their rows are rebuilt from a summary, without the receipt's hash.
- Fan-in of Solana destinations is measured on windows, some of ten minutes; fan-in of benchmark destinations counts only the 108 accounts.
- The Solana parser reads SOL system transfers and USDC/USDT token transfers. Lamports moved by a program, wrapped SOL and other tokens are left out. A token transfer whose source and destination owners cannot be resolved is left out and counted in `comparison.csv`.
- The package lowercases addresses. Solana addresses are case-sensitive; two that differ only by case would be merged. None do here.
- Two changes were made after the first run and are listed in the build notes: the parser now takes the signer as the owner of a token account created and closed in the same transaction (one Crypto.com receipt of 0.0001 USDC, address poisoning; no count changed), and the shared rule now comes before the minimum-history rule (no result changed).

## Reproduce

```bash
python3 -B research_notes/toolkit-validation-20261129/deposit_addresses/verify.py
```

It checks the SHA-256 of every input, rebuilds the rows, reruns the classification and compares with `comparison.csv`, `results.json` and `inputs.sha256`. Exit code 0 only when all match. `--write` regenerates the three files.
