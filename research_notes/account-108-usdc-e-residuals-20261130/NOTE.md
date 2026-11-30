# Account 0xe725c941…cf6c: full receipts of the two 5.00 USDC.e transfers

This note is **not** part of the frozen ledger-benchmark inputs or outputs. It archives the complete public receipts of the two transactions already named in `mission-20261127/state/ACCOUNT_108_0xe725c941_20261129.md`, which together account for the −10.00 USDC.e cash residual of trading account `0xe725c9416196433a6c245e915dafcccfcf20cf6c`. The cash identity is **not** forced closed.

Fetched 2026-11-30 08:29:27 WET (Europe/Lisbon). Source URLs, block, timestamp, file SHA-256 and receipt digest (SHA-256 of block hash, status and every log, the same core as `phi_forensics.evidence.receipt_digest`) are in `SOURCES.json`.

## Transactions

| field | tx 1 | tx 2 |
| --- | --- | --- |
| hash | `0x25dd42251634c860e2fc6438b0d9a9ac5011c5c968f57b1d537fc0e4404fa26a` | `0x20e6c594ef0b5882df368a5050df2cc93f4dbf6acfd8c8a76667e8224291ad0b` |
| block | 86043513 | 86043536 |
| timestamp | 1777207070 = 2026-04-26 13:37:50 WEST (Europe/Lisbon) | 1777207116 = 2026-04-26 13:38:36 WEST (Europe/Lisbon) |
| from (tx) | the account | the account |
| to (tx) | USDC.e `0x2791bca1f2de4661ed88a30c99a7a9449aa84174` | same |
| nonce | 0x0f (15) | 0x10 (16) |
| value | 0 | 0 |
| selector | `0xa9059cbb` `transfer(address,uint256)` | same |
| transfer to | V1 CTF Exchange `0x4bfb41d5b3570defd03c39a9a4d8de6bd8b8982e` | CTF Exchange (2026) `0xe111180000d2663c0091e4f400237545b87b996b` |
| amount | 5.000000 USDC.e (5_000_000 raw) | 5.000000 USDC.e |
| status | 0x1 (success) | 0x1 |
| logs in the receipt | 2 | 2 |
| receipt_digest (agreed) | `21dd826cd87acdb6…` on publicnode, tenderly, drpc | `47c4891c9a10bef4…` on tenderly and drpc (publicnode returned HTTP 403 on this second request) |

The receipts were not already archived as JSON in the tree; only the hashes were in the account-108 note. They were read with `eth_getTransactionReceipt` (and `eth_getTransactionByHash` / `eth_getBlockByNumber` for input and timestamp) from the public endpoints already used by `phi_forensics.evidence.ENDPOINTS` and `monitoring.phi_monitor.chain.WIDE_RPC`:

- https://polygon-bor-rpc.publicnode.com
- https://gateway.tenderly.co/public/polygon
- https://polygon.drpc.org

Each archived receipt contains **all** logs, not only those of this address.

## What the 10.00 is, and what it is not

Each receipt has exactly two logs:

1. An ERC-20 `Transfer` of 5.00 USDC.e from the account to the named exchange contract.
2. A native-fee log at the Polygon system address `0x0000000000000000000000000000000000001010` (`LogFeeTransfer`). That is the gas fee, not a second USDC.e movement.

There is **no** `OrderFilled` (or other CTF fill) log, **no** ERC-1155 position transfer, and **no** split, merge or conversion log. The transaction calls the USDC.e contract itself, not the exchange, with `transfer(exchange, 5e6)`. The two calls are consecutive nonces, 46 seconds apart.

So the −10.00 residual is explained as **two direct ERC-20 transfers of collateral to protocol exchange contracts**, initiated by the account. It is not a fill, not a split/merge/conversion, and not an operator/fee path of a trade in the same transaction. Whether the ledger should book such a payment as a named non-trading cash-out remains open: that would be a code change, and it needs a test plus confirmation on **another** account with the same pattern, not only this one (which is already in the frozen 108). No booking is made here. The published cash identity stays unclosed.

## Files

- `receipts/` — pretty-printed receipts, one file per node that answered.
- `transactions/` — `eth_getTransactionByHash` payloads (tenderly), including the calldata.
- `SOURCES.json` — source URL, block, timestamp, file SHA-256, receipt digest, node agreement.
