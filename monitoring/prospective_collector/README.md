# Prospective Polymarket collector

Uses the public Gamma markets endpoint (`https://gamma-api.polymarket.com/markets`) to take timestamped snapshots of active markets. Raw market objects are stored without adding fields; market ID and event ID are indexed when supplied by the API. The append-only observations table has a SHA-256 chain; repeated snapshots remain in the log while the markets table keeps the latest projection. Errors and run boundaries are recorded.

From the repository root:

```sh
python3 -B -m unittest discover -s prospective_collector -v
python3 -B prospective_collector/collector.py --db prospective_collector/observations.sqlite collect --pages 1
python3 -B prospective_collector/collector.py --db prospective_collector/observations.sqlite status
python3 -B prospective_collector/audit.py --db prospective_collector/observations.sqlite
```

Repeat `collect` on a schedule to build a prospective series. SQLite WAL uses synchronous FULL. Back up the database with SQLite's backup API. The log is tamper-evident against accidental edits, not externally anchored or access-controlled. No alerts, insider labels, order-book history, trade history, or non-public information are inferred by this minimal collector. Do not call snapshots a complete market history.

## Audit of the preserved two-run database

The real Gamma snapshots are 10,332 seconds (2 h 52 min 12 s) apart. There are 100 market observations per run, 100 unique market IDs repeated twice, no duplicate market IDs within either run, and no market/event-ID mismatches. All 100 pairs have valid `outcomePrices` arrays. Six pairs changed outcome prices; mean absolute movement was 0.00005 per outcome (5 basis points of probability). Liquidity changed in 100 pairs and cumulative-volume fields in 55. These are metadata endpoint differences, not a trade tape or executable returns. `bestBid` is absent in 57/200 observations. All 206 journal entries verify, and every latest SQLite market projection matches its latest journal snapshot. Detailed counts and observed deltas are in `audit-existing.json`.

Two snapshots almost three hours apart cannot show the path or timing of a price move, order-book depth, execution costs, or whether a move followed a trade. They are not sufficient for minute-scale early-detection research. Polymarket documents Gamma for market metadata and prices; point-in-time prices and depth need the public CLOB order book or market WebSocket, with receive timestamps and reconnect gaps recorded. Price-history endpoints are useful as a separate retrospective comparator, not as point-in-time evidence. See [Polymarket Institute's API overview](https://institute.polymarket.com/data).

The ChangeNOW payout hypotheses require labeled source addresses and, on each covered chain, native/token transfers with transaction and log identity, block/time, recipient freshness, and verified transfer paths into a Polymarket trading address. The existing plan scopes Ethereum, Polygon, Arbitrum and Optimism and calls for controls against service-wide payout bursts. Wallet hypotheses additionally need public trade/activity records keyed by `proxyWallet`, market/condition, token, side, size, price and source time, joined to CLOB token IDs and on-chain fills. Gamma market snapshots contain no trader-level tape. A shared exchange or payout service alone does not prove two wallets are linked. The source plan is `../investigations/changenow-outflows/sources/PLAN.md`.

The current polling interval averages 2.87 hours, too coarse for minute-scale early detection. Before setting a faster schedule, measure API limits and storage cost. Keep ChangeNOW and Polymarket observations separate until an on-chain path is verified. None of these data gaps is filled or inferred by this collector.
