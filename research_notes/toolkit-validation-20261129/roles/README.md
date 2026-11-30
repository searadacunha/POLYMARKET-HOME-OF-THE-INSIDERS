# Maker and taker roles: the two API lists against the chain

## Question

`phi_forensics.behaviour.roles` labels a fill TAKER when it appears in the taker-only list of the data API and MAKER when
it appears only in the list with maker fills. Does that label match the role recorded on chain for the same fill?

## Method

- Fills: 40 fills of three accounts of the ledger benchmark, read from the published archives
  `investigations/ledger-benchmark-20261128/sources/data/api_rows/<account>.json.gz` (keys `trades_taker` and
  `trades_all`, read only). They were chosen before any receipt was read, spread evenly over each account's fills in
  time order (`fetch.py`, `PLAN`):
  - `0x050eff8e...` (takes and rests orders): 8 taker and 8 maker fills;
  - `0x091b6943...` (mostly a taker): 6 and 6;
  - `0x7ae7e40c...` (its taker-only list is empty): 12 maker fills.
  All 40 fills are from 22 May to 17 June 2026, after the exchange cutover of 28 April 2026, so every log is an
  OrderFilled event of the second-generation exchange.
- API role: the rule of `behaviour.roles`, recounted in `verify.py` with its own code. `verify.py` also checks that
  `behaviour.roles` gives the same totals on the three archives.
- Chain role: the receipt of each transaction, read on 2026-11-29 with `eth_getTransactionReceipt` from the two public
  nodes of `phi_forensics/evidence.py`, with no key. A fill matches the OrderFilled log whose order owner (`maker`
  topic) is the account, with the same token, side and number of shares (size times 10^6). The order was the taker
  order when the log's other party (`taker` topic) is the exchange contract that emitted the log; otherwise it was a
  resting order filled by that other party (MAKER). The decoder is written in `verify.py` and does not use the
  repository's decoder.
- Archived: `selection.json` (the fills, their API role, the SHA-256 of the three archives), `receipts.json` (per
  transaction and node: the state, the digest of the whole receipt as `evidence.receipt_digest` computes it, and the
  receipt reduced to block, status and OrderFilled logs, with its SHA-256), `comparison.csv` (one row per fill).

## Result

| | chain TAKER | chain MAKER |
| --- | --- | --- |
| API TAKER | 14 | 0 |
| API MAKER | 0 | 26 |

40 of 40 fills agree, and no fill went unmatched or matched ambiguously. For every matched log, cash divided by shares equals the API price within 10^-6.
22 receipts were answered by both nodes, and the two answers were identical. For the other 18, `polygon-bor-rpc.publicnode.com`
refused with HTTP 403 (its message calls them archive requests). Those 18 rest on the Tenderly gateway alone.

## Limits

- 40 fills of three accounts, all after the April 2026 cutover: first-generation exchange logs were not tested.
  Fills of the newer ExchangeV3 were not tested either. The accounts are not a random sample of wallets.
- 18 of the 40 receipts come from a single node.
- A fill is identified by transaction, token, side, size and price because the API gives no fill id. Two identical fills
  of one wallet in one transaction would be told apart only by their count.
- The check concerns the label of fills present in both lists. It cannot show fills that the API leaves out of both
  lists.
- Observation that was not interpreted: 14 of the 26 maker logs carry a non-zero `fee` word. Cash here is size times
  price, before fees.

## Reproduce

    python3 -B research_notes/toolkit-validation-20261129/roles/verify.py

`verify.py` works offline. It exits 1 if any of these fails: an archive or a receipt no longer has its SHA-256, the
two nodes disagree, a selected fill's API role is not what the lists give, `behaviour.roles` totals differ from the
recount, one of its two negative controls fails, or `comparison.csv` does not rebuild byte for byte. A disagreement
between API and chain roles would appear in the table and in the printed tally. It is a result, so on its own it does
not make the script fail. `fetch.py` is the network step that produced `selection.json` and `receipts.json`. Running
it again overwrites them with a new reading.
