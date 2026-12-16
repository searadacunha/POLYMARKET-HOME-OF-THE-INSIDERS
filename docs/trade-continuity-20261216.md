# Trade occurrences and NEX continuity — 2026-12-16

This infrastructure follow-up supersedes no historical result. **NO_EDGE_VALIDATED** remains unchanged. PR #133 is still a prerequisite of #136; no merge is authorized.

## Reproduced defects and collection contract

The old live key concatenated transaction, wallet and side. Archived pilot responses contain different prices, sizes and tokens sharing this key, and indistinguishable economic rows. `trade_key` now identifies a comparison group from economic fields, **not an execution**. Every API occurrence survives, with response hash, attempt/cursor and row ordinal. Repeated observations across traversals are not additional independently proven fills. The public response exposes no execution ID; the seek sequence inside an opaque cursor is not a row ID.

An old known A at timestamp T no longer stops traversal before a new B at T. Inclusive `[start,end]` UTC epoch-second bounds are applied locally to every row. The high-water mark is diagnostic only. Cursor exhaustion is the only implemented completion proof; observed descending timestamps do not establish an ordering guarantee. Empty intermediate pages are followed. Caps, invalid cursors, budget and interruption remain partial with a reason. Interrupted accepted prefixes are retained. A fresh traversal starts at the head after completion so late publication can be observed; there is no claimed indexer finality or maximum lateness.

The [official feed contract](https://docs.polymarket.com/api-reference/feeds/list-trades) documents maker exclusion by default (`taker_only=true`), a minimum size filter defaulting to 0.01 tokens, and inclusive time filters only for user queries. Market/event queries retain three years and ignore time bounds; the bare feed retains the current and previous month. The new reader stores request filters and its local window. “Complete” describes that API stream as served, never all on-chain transactions, transfers or wallet accounting. User queries can include several owned wallets.

Capture schema `polymarket-http-capture/2` is opt-in via a NEW configuration/run. It exports all occurrences with an `in_window` flag; raw bytes are unchanged. The previous pilot databases/configurations are never migrated. The legacy live collector refuses outputs from its previous code version. Its parsed-page archive is less strong than the raw HTTP capture; the latter is the certified pilot path.

## NEX

The shared state machine in `monitoring/livecollect/nex.py` follows the [official sequencing procedure](https://docs.polymarket.com/nex/market-feed-sequencing): cursor per asset, mirrored outcome entries may share a sequence, duplicates are dropped, cached initial books establish an unsequenced baseline, and the first sequenced entry establishes its cursor. Gaps or incompatible epochs trigger reconnect. All cursors/books are cleared and entries are quarantined until fresh WebSocket snapshots arrive. Older same-epoch snapshots are ignored. Price strings are numerically normalized before updates/removals. Malformed depth is rejected.

No REST book is spliced into a WebSocket sequence. Hashes remain archived, but their checksum is not implemented; continuity validation uses epoch/seq. A valid sequence alone does not establish executable fills, queue priority or a trading advantage. Receipt time minus server timestamp includes clock offset; it is not calibrated network latency.

`monitoring/livecollect/books.py` reuses the HTTP capture's private SQLite DB and exclusive writer lock. It stores original WebSocket frames before decoding, SHA256, first application receipt and monotonic time, continuity decisions and heartbeats. Null decisions mean interrupted decoding. Subscription attempts, expiry, disk cap and free-space floor persist across restarts. SIGTERM closes the connection and records quarantine; restart clears books. Raw frames, reconnect records and decisions permit replay. Depth snapshots and level changes are retained without publishing private flow data. Tick/status events are retained raw even when outside the book decoder.

## Execution and limits

Use an existing runtime containing the pinned `websockets==15.0.1`. Its installed BSD-3-Clause LICENSE is retained; no dependency was installed or copied. The unified SDK comparison and MIT fixture provenance remain in the earlier migration note. The reused runtime is external to this worktree and must remain available.

```sh
python -m monitoring.livecollect.capture --config PRIVATE_CONFIG --out PRIVATE_RUN --page-cap 4
python -m monitoring.livecollect.books --config PRIVATE_CONFIG --out PRIVATE_RUN
```

The config fixes `code_sha`, immutable request URLs, run ID, inclusive `trade_window`, HTTP `attempt_budget`, plus `book_capture.assets`, `connection_budget`, `max_bytes` and absolute `stop_at`. Both commands require committed collector code. One writer owns the run. The continuous process is WebSocket-only: no Polygon/Solana RPC and no orders. The older `livecollect collect` command retains its historical Polygon functionality and is not the new supervised deployment.

Tests exercise multiple fills, equal-time boundaries across pages, empty pages, late publication, malformed cursors, interruption, mirrored sequences, duplicate/gap/epoch transitions, cached snapshots, numeric price equivalence, raw retention, persisted budgets and disk refusal. A bounded live run and actual supervisor state are reported separately after execution.

## CI diagnosis

On commit d20cae90235816045932355a992bdca49680f52e, [macOS job 153495772363](https://github.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/actions/runs/49818952148/job/153495772363) was cancelled without a runner or any executed step. Check annotations report failure to acquire a hosted runner after multiple attempts and macOS ARM64 capacity constraints. This was not a failing test or an understood timeout overrun. Only that job was requested for rerun. Attempt 2 (job 153542141520) was also cancelled before acquisition with the same annotations. The full integrity job now uses the standard `macos-26-intel` pool; every step and the 20-minute timeout remain intact. The separate forensic unit job still uses macOS ARM64. [GitHub runner documentation](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) lists both standard pools, free for public repositories. This changes the architecture of the full integrity run and is recorded explicitly; it does not turn either cancelled attempt into a success.

CI addendum at 15:59 UTC: the exact-head unit macOS ARM64 job also remained unassigned for over nine minutes. Its unchanged Python 3.12 unit suite is now assigned to the same standard macOS 26 Intel pool. No test or timeout is removed. Local Apple Silicon checks passed; this change means the final remote macOS checks cover Intel, not ARM64. Earlier cancellations/queued runs remain recorded with their actual status.
