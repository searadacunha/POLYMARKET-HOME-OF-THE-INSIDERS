| File | SHA-256 | Role |
|---|---|---|
| `sources/analysis_plan.md` | 61551bb15fa5552aa1e3038e05fe7565fe1eaaed8fe86930c093123f401cc064 | The frozen plan |
| `sources/PROTOCOL.lock` | 6607272d6790c5e0207362342ecd942cef958b978b0a4ad962f42bbe6c32d1bf | The freeze: every frozen file with its hash |
| `sources/results.md` | 8c11254f811a035aeb8a011ce1d6a374b43f87e5f0995a26eac043bee65ae8df | Generated results, reading, limits and deviations |
| `sources/derived/test/verdict.json` | 9d4e122077408f8e208c12e8e11c4b27247116f9ede5de1858af8efcfe72c9ba | The verdict and the twelve checks |
| `sources/derived/test/summary.json` | 79f70e0efb7bc9bfa3f2a14fa31dd877b19745bff5ce86a87fb0dcceae82660f | Counters of every method by stratum |
| `sources/derived/test/pairs.jsonl.gz` | 044c2741ca371e117c77ab78e4c703b90c993433c4a9e6f68276316698ca2827 | One line per account, market and method |
| `sources/derived/test/accounts.json` | b3e9103c1a14e4f09f60fed5e5de25e0f0f211c40be2cc05419846433a26bd44 | Counters of every method by account |
| `sources/derived/test/flows_links.json` | 3218b7be29d441890f93038b075a94544cb6765448ea2ad91bd7ae56b744d992 | Cash flows and links |
| `sources/code/run_10_pnl_positions.py` | d490a819e08754d70dfd77668a98dba43754f76d75460d87d16c83fb6805118a | The evaluation of P&L and holdings |
| `sources/code/ana_90_verdict.py` | 61d0ad2c98289f4b2ef7ac5328ccec3047d7ee769772fc590ebe45d27bbc1cfd | The verdict rules |
| `sources/code/exposed_accounts.json` | 2160384aa1bc9ac8f244fd5dca8fc42f1420d0570dffe35a7140298835bf7e74 | Accounts scored apart and accounts named by the audits |
| `sources/controles/synthetic.md` | 6ea732597c5d495fbe0825c3158428861e6248d6eaa4066e2c069e637b3b54a8 | Output of the positive controls |
| `sources/data/MANIFEST.json` | 6f4b7f9537910220846facecf5b31cd2cb3d057428816b8b6817570da434eba1 | Size and hash of the archived inputs |
| `scripts/recheck.py` | 0eefca2386fe438fcdfedc8caea210f429fab181320a21bb40e397c8458487f4 | Runs the three frozen commands again offline and compares the six outputs |
| `results/REDACTIONS.json` | 144fc27bc341ff055e482209992ff111c89488bfcc819b49859629396ff51b05 | The 17 publication copies: frozen hash and published hash of each |
| `results/closure_audit_20261129.md` | 4b020647adc09fbee2acc9aedbee085f2fd2a712b2ab823cf38e15264636a5b7 | Summary of the two closing audits made after the run: recounts, findings, corrections |
| `scripts/coverage.py` | fcfe4ca8a9127a7b482170be93f67bbffd3227fd699749d0b0a5716f30b8019a | Recount of the chain transactions the activity API lists, from the published inputs |
| `results/coverage.json` | a6a5bcc63b9ee309307c0c889c3e3ccf78528f1ec3594078d5cae035187a8797 | Its result, per account and in total |
