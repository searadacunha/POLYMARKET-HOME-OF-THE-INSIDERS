# Executed continuity follow-up — 2026-12-16

**NO_EDGE_VALIDATED.** This note reports collection correctness and infrastructure checks. No new real-data strategy result has been calculated. Historical studies and pilot captures remain unchanged.

## Reproduced defects

On the 400 raw trade occurrences in the previous private pilot, the old transaction/wallet/side key yields 357 keys: 43 occurrences would be suppressed by that deduplication. Economic fields yield 396 comparison groups; equal rows still cannot be resolved into unique executions from this source. The corrected collector retains all occurrences and response/cursor/ordinal provenance. These are row counts, not proven on-chain fill counts.

Regression controls reproduce A known at T followed by new B at T, equal timestamps across pages, empty intermediate pages, late publication, interruptions, invalid cursors and order not guaranteed. Completion now requires documented cursor exhaustion. No old high-water transaction silently terminates a traversal. A later API failure retains the accepted prefix and an explicit partial reason.

NEX controls cover per-asset cursors, YES/NO mirrors sharing a sequence, duplicate/old entries, epoch changes, gaps, cached unsequenced snapshots, reconnection and numerical price equivalence. The old string-key deletion bug (`0.40` versus `0.4`) is fixed in the NEX state machine. HTTP and WebSocket raw data precede derived decisions; malformed frames and interrupted decoding remain visible. Legacy Polygon receipt null/error is no longer treated as an empty successful receipt; no RPC was used by this run.

## New HTTP pilot

Run **PM-CONTINUITY-20261216-01**, code `254b7f392b439c6f32810aad1c3e51a0b7e16688`.
Collection: **15:34:45.406667–15:34:56.271010 UTC**. Fixed inclusive block-timestamp window **2026-12-16 14:11:13 through 14:11:13 UTC** (all rows with that integer second).

Two independent traversals of a deliberately selected previously observed multi-fill wallet, filtered by user, `taker_only=false`, `filter_type=TOKENS`, `filter_amount=0.01`, first-page limit 2. Each traversal contains **3 occurrences on 2 pages**, terminal `has_more=false`, `next_cursor=null`. The first invocation retained a partial first page per traversal; a second process fetched the terminal pages. The original six-response prefix is unchanged. The two traversals are repeated observations, not six unique executions. This verifies the tie/pagination case; it is not a representative cohort.

**8 HTTP attempts, 8 accepted HTTP 200 responses, 13,441 raw bytes**, including server time, freshness, rules and fee/tick snapshots. No request errors or 429s. Window bounds were applied locally. Exhaustion establishes only the requested API stream as served, under its maker/size/user filters and retention. It cannot certify indexer finality, excluded small trades, other wallets, all transfers or all on-chain fills.

Database SHA256: `3162632248405facea807637e3c84f0cb2b46f414549203ff002ea02e5336f8b`.
The three earlier databases still match their prior discovery/samples/pilot hashes (verified by the replay script).

## Continuous book capture and controlled restart

Run **PM-NEX-20261216-01**, collector code `b5cf118a52f17c8c99b53431699c452e22de2ec1`, two outcomes of market 678416. Public read-only WebSocket subscription; no credentials, orders or chain RPC. Reuses the existing Python 3.14.8 / websockets 15.0.1 environment without modifying or reinstalling it. Installed BSD-3-Clause notice remains in the environment.

Immutable verification snapshot: **15:36:05.548774–15:47:20.123099 UTC**, **545 frames / 595,101 raw bytes**. Offline replay reproduces all recorded continuity actions: **50 snapshots, 826 applied entries, 60 unrelated trade events**. No sequence gap, malformed frame or 429 occurred in this bounded snapshot; gap handling is tested synthetically, not claimed observed live. Counts refer to entries, not independent markets.

The first process PID 64202 produced six recorded heartbeat cycles before the check. A competing writer was refused by the actual file lock. SIGTERM ended the first connection cleanly at 15:37:06.475753. `launchctl kickstart` started PID 65785; the second connection began at 15:37:20.040151 and obtained new snapshots. All prior frame hashes were retained. Both books were quarantined from their last applied update at 15:36:55.696230 until reconstruction; no bridge across the interruption is claimed. The last old frame and first new frame are 21.087 seconds apart. The precise raw times/decisions are private.

Server timestamp to local receive differences across **936 decoded entries**: min -33.741 ms, median -24.445 ms, max 13,634.774 ms. Negative differences demonstrate clock offset; the maximum includes cached snapshots. These are not calibrated transport latency measurements. `hash` checksums are retained but not validated; epoch/seq governs continuity.

Snapshot SHA256: `b0a48cb61d3a886f0e99af77d6212e945756e985d3d3bbc654db1527668ed78a`.
The collector is registered as `com.phi.polymarket.nex.20261216` in the current user's launchd session, with four total connection attempts, a 256 MB database cap, a 13.5 GB free-space floor plus write reservation, and absolute expiry **2026-12-16 21:36:04 UTC**. Two connection attempts were consumed at verification. Budgets/deadline survive restart. This is not a promise of availability through sleep, logout or reboot; no unconditional restart loop resets the budget. The separate historical collector under phi-livecollect was inspected and left untouched.

## Prospective experiment

Private pilot **P2-ENGINEERING-20261216** was frozen at **15:46:33 UTC**, before its **15:49–16:19 UTC** observation interval. Freeze SHA256 `1768b77a0ec005edf31d8862387aa0a756eee7709deeb8879eebfddca0b0a99d`; verification reports ten intact files, including shared NEX/decoder code, parameters and fee metadata.

One YES token / one related event; imbalance threshold .8 over three levels; 5 simulated shares; one-second decision delay; 60-second horizon; 10% of displayed depth accessible; one adverse tick per leg; both-leg fees from archived rate .01/exponent 1; USD 6 capital reservation and carrying cost. Missing exit retains bounded open inventory and blocks later entries. The fixed plan states the unchanged-fee-schedule assumption and the absence of actual fill/queue proof. This is prospective feasibility, with effective event n=1 and **no p-value or population CI**. Independent event-family validation and common-news controls remain missing.

Four successive pre-freeze synthetic calibration versions are retained and registered (15 scenarios each; 60 total). Final controls cover null/medium/strong movements across five seeds plus missing inventory, NO-mirror quarantine and backwards clocks. All edge verdicts remain NO_EDGE_VALIDATED; population-edge power is zero with this one-event design. **Real comparisons calculated: 0.** Analysis refuses before 16:19:05 UTC and is not automatically scheduled. P1/P3/P4 remain blocked as enumerated in the new readiness register. No scientific conclusion is added to this infrastructure PR.

## Executed verification and reproduction

- 171 monitoring tests, 458 forensic tests and 40 quantitative-engine integration tests passed locally (669 total; additional utility checks separate).
- Required publication/evidence/report/Relay checks passed; `validate_evidence.py` exit 0 in 224.3 seconds. Architecture and workflow-parser tests passed.
- The first new CI run exposed three integration expectations tied to the obsolete stop-at-high-water contract. They now test full exhaustion, retained ties and resumed scans; no check was disabled.
- Two old macOS cancellations were hosted ARM64 acquisition failures before any step. The full integrity job moved to standard macOS 26 Intel with unchanged tests/timeout. The separate macOS ARM64 unit job remains enabled. Final CI state belongs to the exact PR head and is checked on GitHub, not inferred from these local passes.

Private root: `.local/continuity-20261216` in the session worktree. Files: immutable HTTP config/database/manifests/occurrences, book config and active database, immutable verification snapshot, before/stopped/after-restart evidence, source-document hashes, CI annotations/logs, test logs, and the frozen prospective study. No private captures are tracked in Git.

```sh
python -B .local/continuity-20261216/verify.py
python -B -W error -m unittest discover -s monitoring/tests
python -B -m unittest discover -s phi_forensics/tests
python -B -m unittest discover -s integrations/quantitative_engine/tests
```

Replay-script SHA256: `70263e0306183fbe6ee4382d641f5c3361b5efa60fff74398d0a547bcfa40dcc`.
Use Python 3.12 with `LC_ALL=C LANG=C` for the recorded local checks. The replay is read-only and verifies original hashes, accepted-page prefix, terminal cursor chains and the NEX decision replay. It does not compute strategy outcomes.

Next research action, after 16:19:05 UTC: verify the private freeze, run `prospective-p2/code/ana_p2.py run` once, which snapshots its source and registers its output, then perform blind protocol/statistical/leakage audits before any interpretation or separate scientific PR. Do not extend the fixed window to improve a result.

CI addendum (15:59 UTC): full integrity Linux passed on e5863e8. The unit macOS ARM64 job was still unassigned after nine minutes, so its same suite is also moved to standard macOS 26 Intel. This supersedes the earlier statement about retaining ARM64 in the remote unit matrix; local Apple Silicon tests remain recorded. No control, Python version or timeout was removed. Final checks must be read on the subsequent exact head.
