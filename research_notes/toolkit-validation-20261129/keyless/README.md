# One live run without any key

**Question.** Does the installed command line, given no environment variable at all, reconstruct an account's exact
ledger from the live public sources, and does that answer agree with the published on-chain truth table?

**Account.** `0x00af67cf261dffb1941eff04d099a05ba8a941f3`, the first account of
`investigations/ledger-benchmark-20261128/sources/derived/test/accounts.json`; its benchmark archive
(`sources/data/api_rows/0x00af67….json.gz`) is 2.2 KB, so the run is small.

## Method

1. A wheel was built from the working tree and installed in a fresh virtual environment outside the repository
   (wheel SHA-256 `6897dbfe62957365352c311d7e41654800fae26733b02bd0004b6f62392f074f`, HEAD `4ccb39d`). The installed
   `ledger.py`, `sources.py`, `cli.py` and `mcp/protocol.py` are byte-identical to HEAD. `behaviour.py`, `compare.py`,
   `funding.py` and `mcp/server.py` carried uncommitted edits from other work; the `server.py` hunks change only the
   behaviour and compare tools, not `reconstruct_positions`.
2. `collect.py` ran `phi-forensics reconstruct_positions --wallet 0x00af67… --exact --limit 500` with `env={}` (no
   variable at all, so no key, token or RPC URL could reach it) and stored stdout byte for byte as `answer.json`, and the
   command, clock, exit code and SHA-256 of the answer as `run.json`.
3. `verify.py --write` compared every market of the answer with the rows of
   `investigations/data-completion-20261123/results/wallet_position_summary.csv.gz` for this account (the table is
   checked against the SHA-256 the benchmark's `run_10_pnl_positions.py` pins) and wrote `comparison.json`: net result to
   the micro-unit, and the remaining shares by outcome.

The answer carries the package's provenance: 4 HTTP answers (data-api activity and positions, two gamma market reads)
and 6 Polygon JSON-RPC reads, each with its URL or method, status, size, SHA-256 and the clock at which it was read.

## Result (run of 2026-11-29T11:12:44Z to 11:12:56Z, 11.6 s, exit 0)

| | |
|---|---|
| markets in the truth table / in the answer | 6 / 6 |
| resolved markets with an identical net result (to 0.000001 USDC) | 6 of 6 |
| markets with identical remaining shares by outcome | 6 of 6 |
| markets missing from either side | 0 |
| net trading result of the account | -13.899194 USDC in both |

Re-check offline, without the network: `python3 -B verify.py` (exit 0 only if every check passes). It confirms that
`answer.json` is the archived answer (SHA-256 recorded at collection), that the child ran with an empty environment and
exited 0, that the truth table is the pinned one, and that `comparison.json` is exactly what the two files give.

## Limits

- One account, six markets, all resolved, no complete sets, no conversions: this exercises the keyless exact path, not
  the hard cases (mergers, splits, conversions, chain-only transfers). `verify.py` stops if the answer holds complete
  sets, because its share comparison does not handle them.
- The live sources could have changed since the truth table was built (2026-11-23); here they had not for this account.
  A later re-collection may differ, and `verify.py` re-checks the archive, not the live sources.
- The answer itself states two limits: the wallet has been silent for more than 30 days, so the chain was read up to
  block 89826194 (400,000 blocks after its last listed row); and an open position is valued at a mark, not a sale price.
- The empty environment proves no variable was read; it does not prove what the public endpoints log about the request
  (they see the machine's IP address and the wallet asked about).
- The public RPC and API endpoints the package defaults to are rate limited; the run made 10 requests in total.
