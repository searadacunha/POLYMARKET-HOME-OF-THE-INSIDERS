# Catalogue des opérations autorisées (allowlist) — polymarket-n8n/1

Une MISSION ne peut demander QUE ces opérations, avec EXACTEMENT ces paramètres (schéma strict, `additionalProperties: false`).

| Opération | Module | Paramètres (requis en gras) |
|---|---|---|
| `system.status` | POLYMARKET_HEALTHCHECK | — |
| `inventory.get` | POLYMARKET_REPLICATION_ENGINE | — |
| `market.discover` | POLYMARKET_MARKET_DISCOVERY | max_events:integer |
| `market.list` | POLYMARKET_MARKET_DISCOVERY | asym_class:enum HIGH/MEDIUM/LOW/AMBIGUOUS/EXCLUDED, watch_only:boolean, limit:integer |
| `market.set_watch` | POLYMARKET_MARKET_DISCOVERY | **condition_id**:string, **watch**:boolean |
| `market.fetch` | POLYMARKET_MARKET_DISCOVERY | **condition_id**:string |
| `trades.fetch` | POLYMARKET_LIVE_MONITOR | **condition_ids**:array, max_pages:integer |
| `monitor.run` | POLYMARKET_LIVE_MONITOR | max_pages:integer |
| `position.reconstruct` | POLYMARKET_REPLICATION_ENGINE | **wallet**:string, **condition_id**:string |
| `replication.case` | POLYMARKET_REPLICATION_ENGINE | **condition_id**:string, **wallets**:array, public_event_ts:integer |
| `wallet.funding` | POLYMARKET_WALLET_FORENSICS | **wallet**:string, **before_ts**:integer, window_hours:integer |
| `wallet.history_at` | POLYMARKET_WALLET_FORENSICS | **wallet**:string, **at_ts**:integer |
| `features.entry_at` | POLYMARKET_FEATURE_ENGINE | **wallet**:string, **condition_id**:string, **at_ts**:integer, **usd**:number, **price**:number, outcome:string, token_id:string, with_funding:boolean |
| `features.leak_audit` | POLYMARKET_FEATURE_ENGINE | — |
| `entries.list` | POLYMARKET_FEATURE_ENGINE | min_level:number, limit:integer |
| `backtest.run` | POLYMARKET_BACKTEST_ENGINE | min_level:number, split_ts:integer, fee_per_usd:number |
| `stats.binomial` | POLYMARKET_BACKTEST_ENGINE | **wins**:integer, **n**:integer, **p0**:number |
| `validation.resolve` | POLYMARKET_PROSPECTIVE_VALIDATION | max_markets:integer |
| `validation.paper_report` | POLYMARKET_PROSPECTIVE_VALIDATION | — |
| `research.collect` | POLYMARKET_EXTERNAL_RESEARCH | queries:array, langs:array |
| `research.list` | POLYMARKET_EXTERNAL_RESEARCH | limit:integer, only_with_wallets:boolean |
| `research.set_status` | POLYMARKET_EXTERNAL_RESEARCH | **url**:string, **status**:enum UNVERIFIED/VERIFIED/PARTIALLY_VERIFIED/REFUTED/INSUFFICIENT_DATA/NON_PREDICTIVE/POTENTIALLY_PREDICTIVE |
| `storage.report` | POLYMARKET_STORAGE_CLEANUP | — |
| `storage.cleanup` | POLYMARKET_STORAGE_CLEANUP | dry_run:boolean |
| `github.stage_note` | POLYMARKET_GITHUB_SYNC | **name**:string, **markdown**:string |
| `github.status` | POLYMARKET_GITHUB_SYNC | — |
| `report.daily` | POLYMARKET_MASTER_ORCHESTRATOR | — |
| `report.diagnostic` | POLYMARKET_MASTER_ORCHESTRATOR | — |
| `protocol.docs_check` | POLYMARKET_GITHUB_SYNC | — |
| `protocol.send_pack` | POLYMARKET_GITHUB_SYNC | — |
