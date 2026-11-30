# Real-time intelligence: audit, a study of large purchases, and a live engine

14 November 2026, completed on 15 November. This note answers one question: can unusual trading on Polymarket be noticed while it happens, and
is what gets noticed worth anything?

It contains an audit of what was running, a register of everything already tried, a study frozen before any rate was
computed, and an engine that applies the study's definitions to the live chain.

| Page | What it holds |
|---|---|
| [SYSTEM_AUDIT.md](SYSTEM_AUDIT.md) | the two collectors and the data they really hold, the defects found, what this pull request fixes |
| [SIGNALS_REGISTER.md](SIGNALS_REGISTER.md) | 66 signals examined before this note, with their status, and the experiments that must not be rerun |
| [HYPOTHESES.md](HYPOTHESES.md) | what is tested here and why it is not the earlier tests |
| [RESULTS.md](RESULTS.md) | the frozen study: population, classes, tests, verdicts, limits |
| [FINANCIAL_LINKS.md](FINANCIAL_LINKS.md) | how the payer of a deposit has to be read, the groups of wallets paid by one key, every transfer (amendment 002), every deposit and each transfer by its own log (amendment 003), links two and three intermediaries away |
| [STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md) | after the results: power, simultaneous intervals, dependence, timing, fees, the price a follower could get, the independent recomputation and the explanation of its 11 differences |
| [FUTURE_HYPOTHESES.md](FUTURE_HYPOTHESES.md) | C2, C4, C5 and M3 as tests of events not ended yet: the first sketch, kept for C4, C5 and M3 |
| [PROSPECTIVE_C2_PLAN.md](PROSPECTIVE_C2_PLAN.md) | the plan of a prospective test of C2 over 104 weeks, with no volume floor: a draft ready for the freeze, nothing tested, and what the owner has to decide first |
| [LIVE_RUN.md](LIVE_RUN.md) | the engine on the live chain: lateness, coverage, alerts raised, and the corrections of 15 November 2026 (lagging nodes, undecodable logs, the alert file after a crash) |
| [SOURCES_AND_TOOLS.md](SOURCES_AND_TOOLS.md) | public sources and open-source tools, re-evaluated |
| [../../monitoring/phi_engine/README.md](../../monitoring/phi_engine/README.md) | the engine itself |

An address is not a person. "Linked" means that a transfer was read on chain. A class of trades that wins more than
its price says is a class that was profitable over a period: it says nothing about one account, and nothing here is a
finding of insider trading.

## Reproduce

```sh
python3 -I research_notes/realtime-intelligence-2026-11-14/verify.py     # recomputes the results from the published tables
(cd monitoring && python3 -W error -m unittest discover -s tests -v)      # monitor and engine, offline
(cd monitoring && python3 -m phi_engine doctor)                           # live sources and exchange registry (network)
```

`study/` is the frozen study as it was computed: plan, code, lock, amendments (001, ratified by the owner; 002; 003), positive controls, registry of every
test, results, the reports of the pre-freeze audits, and which code produced which data (`study/code/PROVENANCE.md`). `data/study_export/` holds the alert and control tables, without any wallet address, and the funding links of
the documented key that paid two wallets or more (`financial_links.csv`, which names that key and its wallets; the second
key that paid two wallets is not printed, see FINANCIAL_LINKS.md). The raw collections
(2.85 million fills, 40,558 wallet histories, 28,600 deposit receipts, 19,000 windows of transfers read on chain) stay on the machine that collected them; the collectors
in `study/code/` read them again from the public sources.

What can and cannot be recomputed from this repository alone:

| Recomputed offline by `verify.py` (CI) | Needs the raw data or the network |
|---|---|
| every T1, T2 difference and verdict; the tables of RESULTS.md and STATISTICAL_AUDIT.md; the offline audit (power, simultaneous intervals, corrections, dependence, timing, fee bounds); the independent recomputation and the coherence of the file that explains its 11 differences; the power table of the prospective plan (`power_c2.py`); the hashes of the frozen files, of amendments 002 and 003 (with the proof that the 40 earlier hashes are unchanged) and of every data file and script of the note (`data/MANIFEST.json`); the published logs of amendment 003 against the transfers of amendment 002 | the analytic table and the collections (wallet addresses); the exports of amendments 002 and 003 (`ana_99`, `ana_100`, from the study's funding tables and the receipts); the explanation of the 11 differences (`reconcile_recompute_gaps.py`, from the analytic table); the prices a follower could get and the fees by category (`audit_after_results.py local`, from the fills); the links two and three keys up (`links_multihop.py`, logs read on chain); every receipt read again (`publish_links_transfers.py`, `recheck_links.py`); the probe of the endpoints and the live check of the feed (`probe_block_hash.py`, `live_coverage_run.py`) |

The copy of the lock in `study/PROTOCOL.lock` is the one of amendment 001: the freeze guard refuses to rewrite a lock,
and `data/amendment_002_manifest.json` identifies the lock that follows it, `data/amendment_003_manifest.json` the one after
amendment 003 (15 November 2026).
