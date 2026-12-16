# Infrastructure validation — 16 December 2026

**Result: useful API corrections and a reproducible partial capture;
`NO_EDGE_VALIDATED` remains unchanged.** No new scientific hypothesis was tested.

## Live observations

The pilot ran from 14:17:15 to 14:18:38 UTC, using collection commit
`aa902d025faa7ec24cc9d0bf45bb3065b2c54776`. Two diagnostic markets were selected
from an archived Gamma query: first open active market by descending 24-hour
volume, separately for CTF and Protocol V2. This is a convenience sample,
not evidence about the market population or a prospective strategy cohort.

| Observation | CTF sample | Protocol V2 sample |
|---|---:|---:|
| Market ID | 678416 | 7778781 |
| Observed bid / ask levels in one REST snapshot | 34 / 148 | 34 / 39 |
| Tick | 0.001 | 0.01 |
| Minimum order size | 5 | 5 |
| Returned fee parameters `fd` | `r=0.01,e=1,to=true` | `r=0.05,e=1,to=true` |
| Positive-resolution chart observations | 6 | 7 |
| Excluded resolution-zero terminal observations | 1 | 1 |
| Raw trade rows, two pages | 200 | 200 |
| Raw trade rows inside requested ten-minute interval | 8 | 197 |

These are counts of returned rows, not deduplicated fills or positions. Fee
parameters are archived parameters, not a flat percentage charged on notional.
The books have server timestamps but no REST `epoch`/`seq`; they prove neither
feed continuity nor an executable fill after latency. Raw rules, tokens, fees,
books, response headers and local receive times are retained privately.

The requested chart interval was **14:07:14–14:17:14 UTC**. The thirteen retained
chart observations run from 14:08:00 to 14:14:00 UTC and have 60-second resolution;
no interpolation fills the missing minutes. Both raw terminal observations
carry resolution zero on open markets and are conservatively excluded because
the same sentinel is used for settlement. The old chart reader expects a
`history` field absent from both observed v2 responses; the new adapter decodes
the thirteen positive-resolution observations without adding a dependency.

The trade reads do **not** cover only that requested interval. Their observed
extrema are 12:26:31–14:11:13 UTC (CTF) and 14:13:06–14:17:16 UTC (V2); both still
have a continuation cursor. Official documentation confirms condition-scoped
trade queries ignore time filters. Commit `5062661` now rejects those unsupported
parameters before HTTP. The original responses and their partial status remain
intact; no historical result was rewritten.

At the pilot's freshness read, the service's own snapshot was computed at
14:16:52 UTC and reported age 22 seconds, worst serving lag 1 second, and
ingestion cursors spanning blocks 99,150,058–99,150,060 on Polygon. These are
API-reported measurements at that instant, not an independent node comparison
or a claim about freshness after the session.

## Resumption and cost

The first pilot invocation stopped after one page per stream: 14 attempts,
status `PARTIAL`. A second process used the same configuration and database:
16 attempts, status still `PARTIAL`, with only the two unfinished trade streams
requested again. An offline assertion confirms every original manifest entry
and raw-body digest is unchanged. No interrupted page or page cap was promoted
to a complete feed.

Across discovery, protocol selection and the pilot: **20 archived data GETs**,
all HTTP 200, **403,673 response-body bytes**, zero 429s, zero Polygon or Solana
RPC calls, no credentials, no orders, no paid service. Documentation, web-search
and GitHub requests are outside this data-collection count.

## Evidence and reproduction

The ignored private directory is `.local/data-v2-20261216/` in this worktree.
It contains three SQLite captures, their immutable configurations, manifests,
the first-pass pilot manifest, collected documentation with SHA-256 manifests,
test logs and the read-only replay script. Nothing from this directory is
committed. Anyone without these private files can reproduce the synthetic
tests, but not independently replay this particular live capture.

| Run suffix | Attempts | Configuration SHA-256 |
|---|---:|---|
| discovery | 2 | `5a0a3a64ec9b321b06c3f1d9b468bced725252c339dace33406ece0f6ed500f1` |
| protocol-samples | 2 | `a6a6816b7386d4b8da43367eace402321b44da307d1633da7ee90778ac8cd9c3` |
| market-pilot | 16 | `3fa30ed282662b1bb81a6df2e1ee3cb22bcdbbea7c7933700cece985d6bf2e85` |

Run IDs have prefix `PM-API-20261216-`, schema `polymarket-http-capture/1`.
Pilot database SHA-256:
`01290523dcdf4c154756b6d2dd4d31a50e080787a3d707a254111dd30eee244c`.
Replay script SHA-256:
`b037f860f8fc6db10738c6fbb3d68db296caec31540d088220bccee545d6a6e2`.
Every HTTP source URL, body digest, receipt time and status is in its manifest.

```sh
python3 -B .local/data-v2-20261216/verify_capture.py
LC_ALL=C LANG=C python3.12 -B -m unittest discover -s phi_forensics/tests
(cd monitoring && LC_ALL=C LANG=C python3.12 -B -W error -m unittest discover -s tests)
```

The live capture is historical evidence at its recorded SHA. The later guard
intentionally refuses its unsupported market time-filter configuration; do not
edit the old database or configuration to make it resume under new semantics.

The independent collector review identified missing counters, coarse chart
substitution, error objects, ignored Gamma pagination and a cwd-dependent SHA
guard. Those findings were corrected; the reviewer closed its listed remaining
findings on a second targeted read. That review did not execute tests or inspect
the private live captures. Parent-run verification is recorded separately below.

## Executed verification

On Python 3.12.16, the final code at `7c782ec` passed **458 forensic tests and
155 monitoring tests**, including the new migration and capture tests. Initial
runs exposed an import-path regression and obsolete fixtures, which were fixed;
a separate shell test failed under the Mac's unavailable C.UTF-8 locale and
passed with `LC_ALL=C LANG=C`. These initial failures are retained in private logs.

The seven required AGENTS.md commands all exited 0: publication guard, central
utility tests, integrity regressions, publication tests, full evidence validation
(zero errors), generated master-report check and archived Relay verification.
Architecture checks and the public-repository scan also exited 0. No historical
study's files were changed; the 17 accessible protocol locks did not reference
any changed live module (the benchmark locks its own archived package copy).

PostgreSQL was not rerun locally. PR #135's ten-test success was inspected on
GitHub; it is a separate CI result. The entire repository-integrity workflow
was not rerun locally. No prospective performance test was executed or counted
as passing. CI status for the final PR is reported separately from these checks.

## Next action and remaining uncertainty

Implement a bounded market-trade window reader that walks the documented order
past the lower time bound, keeps ties and source rows, filters locally, and
proves window coverage before reporting completion. Then validate NEX sequence
handling and reconciliation on recorded deltas before activating prospective
sampling. The [readiness register](prospective-register-20261216.json) lists
the four candidate families and their unmet data requirements.

No persistent collector, service, prospective outcome sample, complete wallet
ledger or executable net-return estimate was established. No confidence interval
for a trading edge is estimable from this diagnostic sample.
