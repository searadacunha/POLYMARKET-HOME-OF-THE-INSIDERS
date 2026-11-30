# Footprint and runtime of the toolkit

One run of `scripts/measure_footprint.py`, recorded as it printed. The script builds the exact ledger
(`phi_forensics.investigate.wallet_ledger`, `exact=True`) of four accounts of the ledger benchmark from their archived
inputs, through the benchmark's own replay class (`investigations/ledger-benchmark-20261128/sources/code/replay.py`),
with no network. It then reads the wallet index (`datasets/wallet_index.csv.gz`) whole, and searches it once through
`phi_forensics.archive.query_dataset`. Every step runs twice: untraced for the wall time, then under `tracemalloc` for
the peak of Python allocations. The maximum resident set size is read after the untraced runs.

Reproduce: `python3 -B scripts/measure_footprint.py`. Its regression bounds are tested by
`python3 -B scripts/test_measure_footprint.py`.

## The run

- **Date:** 2026-11-29T11:00:37Z, read from the clock by the script (`measured_utc`).
- **Machine:** Apple M3, 8 cores, 16 GiB of memory, macOS 14.6 (`macOS-14.6-arm64-arm-64bit`).
- **Python:** CPython 3.12.16.
- **Package:** the `phi_forensics` of this checkout (branch `feat/evidence-hardening-20261129`), not the pinned copy the
  benchmark scored (`sources/code/pkg`).

| Account | Archives (gzip) | Activity rows | Chain rows | Markets | Wall time | Traced peak |
|---|---:|---:|---:|---:|---:|---:|
| `0x4437f414b8c6002f3d565f9efc8fba54bafe0f73` (largest archive) | 16,880,588 B | 46,373 | 79,146 | 16,046 | 2.357 s | 410.9 MB |
| `0x2139eb851318034fd888a532208dc18ca61ca386` | 3,895,613 B | 7,943 | 19,319 | 2,477 | 0.331 s | 69.1 MB |
| `0x443b9195789fcaec54060b6c3e06cf0a6a91f08e` | 1,802,905 B | 5,326 | 9,416 | 1,396 | 0.174 s | 39.6 MB |
| `0x00af67cf261dffb1941eff04d099a05ba8a941f3` | 9,058 B | 12 | 57 | 6 | 0.002 s | 0.2 MB |

"Archives" is the size on disk of the four files the replay opens (`api_rows`, `chain_rows`, `catalogue`,
`collateral_full`). "Chain rows" counts the collateral and outcome-token transfer logs of the account. The largest
account therefore has 125,519 input rows (46,373 + 79,146).

| Wallet index step | Input | Rows | Wall time | Traced peak |
|---|---:|---:|---:|---:|
| Read whole into a dict keyed by address | 14,327,938 B | 335,594 | 0.868 s | 402.6 MB |
| One address through `query_dataset` (streams the whole file) | same file | 335,594 scanned, 1 matched | 0.875 s | 1.8 MB |

Maximum resident set size of the process after the untraced runs: **707,575,808 bytes** (about 0.7 GB). It is the
high-water mark of the whole process, reached while the largest ledger or the whole index was in memory; it is not a
per-step figure.

A second run a minute later gave 2.512, 0.426, 0.216 and 0.002 s for the four ledgers, 0.96 s for the index read and
0.95 s for the lookup, with a resident peak of 736,526,336 bytes: wall times on this machine vary by 5 to 30 %. The
benchmark's own `derived/test/timing.json` records 1.81 s for the exact ledger of `0x4437f414...` on its run, a
comparable figure (another run, another package copy, and a timing that also includes the archive load).

The raw report of the recorded run:

```json
{
 "measured_utc": "2026-11-29T11:00:37Z",
 "python": "3.12.16",
 "implementation": "CPython",
 "platform": "macOS-14.6-arm64-arm-64bit",
 "machine": "arm64",
 "ledgers": [
  {"account": "0x4437f414b8c6002f3d565f9efc8fba54bafe0f73", "input_bytes_gzip": 16880588, "activity_rows": 46373, "chain_rows": 79146,
   "markets": 16046, "seconds": 2.357, "tracemalloc_peak_bytes": 410878465},
  {"account": "0x2139eb851318034fd888a532208dc18ca61ca386", "input_bytes_gzip": 3895613, "activity_rows": 7943, "chain_rows": 19319,
   "markets": 2477, "seconds": 0.331, "tracemalloc_peak_bytes": 69128922},
  {"account": "0x443b9195789fcaec54060b6c3e06cf0a6a91f08e", "input_bytes_gzip": 1802905, "activity_rows": 5326, "chain_rows": 9416,
   "markets": 1396, "seconds": 0.174, "tracemalloc_peak_bytes": 39563858},
  {"account": "0x00af67cf261dffb1941eff04d099a05ba8a941f3", "input_bytes_gzip": 9058, "activity_rows": 12, "chain_rows": 57,
   "markets": 6, "seconds": 0.002, "tracemalloc_peak_bytes": 246439}
 ],
 "wallet_index": {"bytes_gzip": 14327938, "rows": 335594, "seconds": 0.868, "tracemalloc_peak_bytes": 402557576},
 "wallet_index_lookup": {"address": "0x0000000000000000000000000000000000000000", "rows_scanned": 335594, "rows_matched": 1,
  "seconds": 0.875, "tracemalloc_peak_bytes": 1826126},
 "max_rss_bytes_untraced": 707575808
}
```

## What this does not measure

- **The network.** Live use reads the Polymarket APIs and public Polygon nodes page by page, with retries and backoff
  (`monitoring/phi_monitor/net.py`). For a large account that time is far larger than the computation measured here, and
  it depends on the sources' rate limits on the day. None of it is in these figures.
- **The other tools.** Funding traces, clustering, comparison, behaviour, statistics, reports, graph pages and the MCP
  server's stdio framing were not timed. Only the ledger and the wallet index were.
- **Other machines and versions.** One machine, one Python version (3.12), macOS only. Linux, Windows, Python 3.11, 3.13
  and 3.14, and the CI runners were not measured.
- **A cold disk.** The archives and the index had been read just before, so they were in the page cache.
- **Allocations outside Python.** `tracemalloc` counts Python allocations only. Buffers that C code allocates (zlib,
  SQLite) are not in the traced peak; they are in the resident set size, which is one number for the whole process.
- **Variance.** Two runs only. No distribution, no confidence interval.
- **CPU time.** The figures are wall times.
