# Funding links: how a payer has to be read, and what the study found

"Linked" on this page means one thing: a transfer of USDC, USDC.e or pUSD read on Polygon, from a key to a wallet.
It does not say who controls the key or the wallet, and an address is not a person.

## How the payer of a deposit has to be read

Three readings that look natural are wrong often enough to change a count.

1. **The payer in the deposit's receipt is often a contract.** When a wallet's deposit is its own money swapped into
   the collateral token, the receipt shows a pool, a settler or a ramp as the payer. On the documented Nobel 2025
   account `0xa430506774f9efaf39903ee7e0db1351f66891ca` the receipt names a Uniswap pool; the key that sent the money,
   `0xe206961002feebd9edb152eed9b630a351874043`, is in a transaction 39 blocks earlier. The study therefore reads the
   collateral the wallet received in the 10,000 blocks before every deposit paid by a contract (about four hours at the
   1.5 s a block of 2026, about five and a half at the 2.0 s of 2025)
   (`study/code/col_40_funding.py`, phase E).
2. **The activity listing does not show every deposit.** Its DEPOSIT rows cover some ways of funding a wallet only.
   The share of wallets whose first trade has no deposit row before it was 1.6 % or less in each month until October
   2025 and 26 % in August 2026 (pre-freeze audit, `study/audit/sfh_collecteurs_20261114.txt`; the monthly denominators
   were not recorded). The study reads the collateral received
   on the chain instead (`study/code/col_41_inflows.py`), and leaves out what is not funding: Polymarket's own
   transfers (exchanges, conditional tokens, adapters, ramps, Wrapped Collateral, addresses tagged as Polymarket),
   transfers in the same second as a trade, a redemption, a reward or a withdrawal of the wallet, pUSD minted from the
   wallet's own money, and amounts under 1 USD. A first version that counted every other sender as funding was found by
   the second pre-freeze audit to count redemptions and rewards as fresh money (`study/audit/sfh2_code_corrige_20261114.txt`).
3. **A service never links two wallets.** A contract, an address with a public name tag, a key with 1,000 transactions
   or more, or a key that had paid more than ten wallets of the dataset at the time is a service: bridges, exchanges and
   relayers pay thousands of unrelated people. Only a plain key can be a link, and a pass-through key (five
   transactions or fewer) is read one hop further, over the window of each payment it made.

## What the study found

The payer was traced for 20,070 entries (thin or dormant wallets with fresh money). 2,099 of
them have a plain key behind a deposit, 1,839 distinct keys. **2 keys** are behind two
wallets or more; the table below shows the first. The links of the published export were read again from their receipts by `scripts/recheck_links.py` (10 rows, 8 distinct transfers,
all confirmed, `data/links_recheck.json`), and every transfer of the key to each wallet by `scripts/links_transfers.py`.

**Key `0xe206961002feebd9edb152eed9b630a351874043`**: 8 wallets in this dataset, 260,000.00 USD sent to them in 9 transfers in the 10,000 blocks before their deposits (every one read again from its receipt: 9 of 9 confirmed, `data/links_transfers.json`, read on 2026-11-14 17:45:59 UTC).

| Wallet | Transfers from the key (USD) | Funding transactions | Entries (first purchase of 1,000 USD or more of a side, at 0.90 or less), UTC |
|---|---:|---|---|
| `0xa430506774f9efaf39903ee7e0db1351f66891ca` | 40,000.00 | `0xe4dd2102d6dd649611557415aa28457e792c5abaac963e5a6fbb7a3b6f3e2516` | 2025-10-09 22:45:07, No at 0.67; 2025-10-09 22:46:49, Yes at 0.1 |
| `0x1973177faa69b94b4afab818e612a7c05b3c01a9` | 30,000.00 | `0xfd981aca74f1b9ae6e9cdb9a726c82d7d3d3a65876ca34b8ae4290562209b838` | 2025-10-10 00:55:11, Yes at 0.4936 |
| `0x03f8aae7ae1687ef7e2d55e4429e72e9a95d8541` | 30,000.00 | `0x8ccc80d84f4cb1002fd9af6a96da6403fbc718602ee8703e78ddd379068efe36` | 2025-10-10 01:07:25, Yes at 0.4946 |
| `0xa9c57a20cb8433a269976bb35eb872bd11380bd9` | 25,000.00 | `0xc463fe747ae655f8af92bedfcc1d00c3beb2e44ec68c0b14dbe4af4a9171c962` | 2025-10-10 01:12:41, Yes at 0.5659 |
| `0x4bac00c61a02275d681f3857cdc5ae315f1f7075` | 30,000.00 | `0xf3366b67b279de1cfea9927defe085b6a8a2706e164361a2c2af529163b12251` | 2025-10-10 01:33:49, Yes at 0.6523; 2025-10-10 01:55:53, No at 0.8 |
| `0x8507124d416dd181ea552e01a0dfed19ab0b1086` | 30,000.00 + 30,000.00 | `0x36a7fc28b0ade3f6a56b48e716ddaf6a574ff671836919e1df6452875760b1d6`, `0x0c26ce2d91e2fb79833b9af97020ed15322c35e21e35d2f45de23971eccf1077` | 2025-10-10 02:00:21, Yes at 0.6949 |
| `0x2612496ab8f1d774f116f28b50769971936c92de` | 25,000.00 | `0x78b680338af0a0a3a1f30ee7df88bf863dd4f1fa49505a4a83dbf95d021baff1` | 2025-10-10 03:23:29, Yes at 0.6547 |
| `0x234cc49e43dff8b3207bbd3a8a2579f339cb9867` | 20,000.00 | `0x1b6836d22eb515b8eba1f8a5cb9c7c0909ded9519d4b47f63a63d1a6dce12d9e` | 2025-10-10 03:29:19, Yes at 0.6771 |

All entries are on the event nobel-peace-prize-winner-2025. The first export of the frozen study
(`data/study_export/financial_links.csv`, from `feat_40`) keeps one transfer per wallet, key and deposit, the first one
met: for `0x8507124d416dd181ea552e01a0dfed19ab0b1086` it shows 30,000 USD instead of the 60,000 received in two
transfers (claims audit of 14 November 2026).

**Amendment 002** (after the results, `resultats_vus: oui`; descriptive) corrects the amounts without touching the
frozen files (`study/amendements/002-2026-11-14.md`). A new script added to the freeze,
`study/code/ana_99_links_all_transfers.py`, runs the frozen rule of `feat_40` again on the same inputs, keeps every
distinct transfer behind each link that `feat_40` stored, and refuses to write if a link of the frozen table is not
found again or if its first transfer is not the one stored. Its export, `data/study_export/financial_links_transfers.csv`, gives the table
above transfer by transfer (`data/amendment_002_manifest.json` holds the hashes and the lock that follows the
published one). The 12 distinct transfers of the two keys were read again from their receipts: 12 confirmed
(`data/links_transfers_v2_recheck.json`). Over the 2,134 links of the study (`financial_links_transfers_summary.json`):

- 143 links had more than one transfer: 139 of money sent before a swapped deposit, 4 behind a pass-through key;
- 138 of the 1,847 key-wallet pairs were undercounted; the distinct transfers of the 385 links that carry an amount
  add up to 5,192,589.64 USD, their first transfers to 3,369,351.45 USD (for the 34 links behind a pass-through key the
  amount is what the key paid the pass-through key, not the wallet);
- 1,749 links, where the key paid the deposit itself, carry no amount in this table: the deposit's amount is in the
  activity rows, not in the links.

No link, class, test or verdict changes: amendment 002 completes amounts only. Two limits remain: two transfers of the
same transaction, block and amount count once (the rows carry no log index, `ana_99`); and `feat_40` keeps one deposit
per entry and key, so when a key stands behind two deposits of the same entry, the transfers behind the other deposit
are in neither export. That second limit was found by the claims audit of these pages and counted by
`scripts/check_other_deposits.py` (`data/links_other_deposits.json`): 342 rows of the frozen links have another
deposit of the same entry behind the same key; 221 distinct transfers are missing from the export, on 187 key-wallet
pairs, 12 of which carry amounts, 39,857.48 USD in all; none is behind the two keys of the groups above.

**Amendment 003** (15 November 2026, after the results, `resultats_vus: oui`, decided by the owner; descriptive) closes
both limits without touching a frozen file (`study/amendements/003-2026-11-15.md`). A new script,
`study/code/ana_100_links_transfer_logs.py`, was added to the freeze before its first run. It reruns the frozen rule
as `ana_99` does, refuses to write if the export of amendment 002 is not found again row for row, collects the
transfers behind every deposit of an entry linked to a key that `feat_40` kept for that entry, then reads the receipt
of each funding transaction and writes one row per Transfer log: transaction hash, log index, block, token, sender,
receiver, raw value. Read on 2026-11-15 00:10:48 UTC (`data/study_export/financial_links_transfer_logs_summary.json`;
`data/amendment_003_manifest.json` holds the hashes and the lock that follows the one of amendment 002):

- 2,403 receipts asked, 2,403 received. The 2,428 distinct transfers of the study (2,207 of amendment 002 and the 221
  behind another deposit) are all found again as a log: 2,346 as a transfer from the key to its receiver, 82 where the
  key paid the deposit through a contract, the log being the transfer that the frozen reader follows in that receipt.
  None is missing, none sits in another block than the study recorded, and no receipt holds a transfer from a key to its
  receiver that the study had no row for.
- **Log identity**: no row of amendment 002 hid two logs (0 rows split into several logs), so its amounts stand. The
  export holds 2,403 distinct logs, 196 of them behind another deposit only.
- **Other deposits**: the 221 transfers behind another deposit are 220 distinct logs. 21 of them had an amount in the
  study, 39,857.48 USD, the figure counted before. The others are deposits that the key paid itself, whose amount the link
  rows of the study did not hold: the log gives it.
- **The documented key**: 9 logs, 260,000.00 USD, as before. Its 10 rows (one transfer stands behind two deposits of one
  wallet) are published with their log indexes in `data/study_export/financial_links_transfer_logs.csv`. The rows of
  every other key stay in the study folder; the published summary names the second key by rank and leaves its amounts
  out.

The first key is the documented Nobel 2025 case: one key paying eight new accounts whose entries fall between 22:45 UTC
on 9 October 2025 and 03:29 UTC on 10 October; all eight bought Yes on the same market, and two also bought No on
another market of the event. The group class `C4` fires on it 11.3 hours
before the market closed, when the second account enters ([RESULTS.md](RESULTS.md)). It was in this repository before
the study and was used to check the reader, so it says nothing about how often such a group exists or wins.

The second key belongs to no documented case, and its addresses are not published here until that is reviewed (they
are in the study folder, `derived/export/financial_links.csv`). It paid 150,000 USD to one wallet before an entry on 26
September 2025, and 29,987.76 USD in two transfers (87.71 and 29,900.05 USD) to another in the minutes before its entry
on 13 October 2025, on an unrelated event (`data/funding.sqlite` of the study folder, table `inflows`; the export shows
the first transfer only). `C5` fires on the second wallet. Nothing in these transfers says who controls either wallet.
Not printed does not mean secret: the transfers are on a public chain, and the amounts above, or the row of the C5
alert in the published export, are enough for a reader of that chain to find the three addresses. Whether to print
them here, with the same caution as for the documented case, is the owner's decision.

**On the validation events (April to October 2026), no key paid two wallets of this dataset.** The structure of the
Nobel case, one plain key funding several new accounts that buy the same event, was not met again in the population
the study could read.

## Two and three intermediaries away (exploratory, after the results)

`scripts/links_multihop.py` follows each root of the frozen links upwards: from a plain key that paid at block b, the
collateral it received in the 10,000 blocks before b, 1 USD or more, at most three keys from the wallet. It takes
the study's definitions of a service, a plain key, the window and the 1 USD floor; following every plain key upwards
and the rule of 2 to 10 wallets are new, fixed before the first run by its header (18:25:12 UTC). A sender with code,
a public name tag or 1,000 transactions or more is a **shared service** (exchanges, bridges, solvers, pools pay
unrelated people) and is counted, never followed; a plain key is a **discriminating link** only when it stands behind
2 to 10 wallets of the dataset.
No outcome is read. Summary: `data/links_multihop_summary.json`; the addresses of groups that touch no documented case
stay in the study's machine.

- **Reads**: 2,026 keys and blocks at the second level and 124 at the third, none failed. 2,006 transfers at the second
  level and 170 at the third came from shared services and stopped there; 136 came from plain keys.
- **Known case** (it shows that this case is found, not how often others would be): the second network of the Nobel
  2025 case, which the one-hop reading missed, is found. The
  deposits of `0x5a8e6f7f…` and `0x870f371b…` go back to two different keys, both paid by
  `0x36626bd83accd8c1e0b9268a9db98a2233fc8c55` (59,978.70 and 31,259.44 USD) two levels up, as in
  `research_notes/early-detection-2026-11-13/data/nobel_owner_keys_upstream.json`; the group has a third wallet of the
  dataset.
- **Groups**: 8 instead of 2. Two are joined by a key one level up (the Nobel key of eight wallets, and the pair of the
  key of no documented case above) and six by a key two levels up; none needs the third level. Four groups have two
  wallets entering one event within seven days, the shape of C4: the Nobel key, the Nobel second network, and two pairs
  that touch no documented case, all four on DISCOVERY events.
- **Group classes recounted** with the frozen `feat_40.classify` on the longer links (fan-out as of each entry): C4
  fires on 11 entries in the four groups above instead of 8 (8 behind the Nobel key), C5 on 4 instead of 1 (three on
  DISCOVERY x INFO, one on DISCOVERY x PUBLIC_PROCESS), all in DISCOVERY. **On VALIDATION there is still none**: one
  pair of wallets joined two levels up entered one VALIDATION event, more than seven days apart.
- **Receipts**: every discriminating transfer (26) was read again from its receipt: 26 confirmed.

These counts are why C4 and C5 can be followed as leads but not tested as rates ([FUTURE_HYPOTHESES.md](FUTURE_HYPOTHESES.md)).

## What this reading does not see

- A link more than one hop away, in the frozen classes. The second network of the Nobel 2025 case is found only by the
  exploratory reading above.
- Funding through a shared service: at the second level, 2,006 transfers came from services against 124 from plain
  keys, and none of the 2,006 was followed further.
- Money that reached a wallet more than 10,000 blocks before a deposit paid by a contract, or by a route that is not
  a transfer of the collateral tokens.
- A key that became busy or tagged after the purchase: descriptions are read today, which can only remove links.
- Only the fresh entries of thin or dormant wallets are traced.
