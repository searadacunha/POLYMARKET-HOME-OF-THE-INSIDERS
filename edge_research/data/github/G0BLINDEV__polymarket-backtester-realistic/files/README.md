# PolyReplay

A tick-by-tick **backtesting engine for Polymarket "BTC up or down" markets**.
PolyReplay replays recorded markets — every price snapshot and the top of the
order book — against a pluggable Python strategy, so you can prototype and
measure short-horizon trading ideas offline, with realistic fills and fees.

It ships with a small **sample dataset (10 real 5-minute markets)** so it runs
the moment you clone it — no API keys, no network.

```
┌─────────────┐   ┌──────────────────┐   ┌────────────────────────────┐
│ strategies/ │ → │ _backtest_engine │ → │ GUI (charts)  ·  CLI (stats)│
│  your .py   │   │  replay + fills  │   │                            │
└─────────────┘   └──────────────────┘   └────────────────────────────┘
        ▲                                          ▲
        │             data/ (SQLite)               │
        └──────  markets · snapshots · book  ───────┘
```

---

## Quick start

```bash
# 1. (optional) create a virtualenv
python3 -m venv .venv && source .venv/bin/activate

# 2. install deps (only needed for the GUI; the CLI runs on the stdlib alone)
python3 -m pip install -r requirements.txt

# 3a. run a backtest headlessly and print stats
python3 run_backtest.py

# 3b. or launch the desktop GUI (charts, parameter tuning, sweeps)
python3 backtesterDB.py
```

Expected CLI output on the bundled sample with the example strategy:

```
Strategy : sixty_cent_buyer.py
Markets  : 10   (fills: instant)
...
Total PnL :     133.21  (USDC, 1 share = $1 at resolution)
Win rate  :       70.0%   (7W / 3L, 10/10 markets traded)
```

> These markets are nearly efficiently priced — a simple strategy will hover
> around break-even over a large sample. The example exists to teach the API,
> not to be profitable.

---

## What's in the box

| Path                         | What it is |
|------------------------------|------------|
| `backtesterDB.py`            | PyQt6 desktop app: market list, price/PnL charts, parameter sidebar, multi-config sweeps. |
| `run_backtest.py`            | Headless runner — backtest every market and print a summary table. Great for CI or AI loops. |
| `_backtest_engine.py`        | The engine. Pure Python, no GUI deps. Holds the simulation, fill model, and the `StrategyContext` API. |
| `strategies/`                | Drop a `.py` file here and it appears in the GUI. Ships with `sixty_cent_buyer.py`. |
| `data/`                      | The bundled SQLite sample (10 markets). See [Data](#data). |
| `rules/STRATEGY_GUIDE.md`    | The full `ctx` API + house rules for writing good strategies. |
| `AGENTS.md`                  | Pointer file so AI coding agents know how to work in this repo. |
| `backtest_runs/`             | Per-run result DBs the GUI writes here (gitignored). |

---

## Writing a strategy

A strategy is a single file in `strategies/` that defines a `Strategy` class
with an `on_tick(self, ctx)` method. The engine creates one instance per market
and calls `on_tick` once per recorded snapshot.

```python
NAME = "My Strategy"          # shown in the GUI picker
TARGET = 0.60                 # UPPERCASE module constants become GUI parameters

class Strategy:
    def __init__(self):
        self._entered = False         # per-market state

    def on_tick(self, ctx):
        if self._entered or ctx.has_position:
            return
        if 0 < ctx.price_up <= TARGET:   # UP side hit 60c
            ctx.buy_up(TARGET, 100)      # limit buy, hold to resolution
            self._entered = True
```

`ctx` exposes market state (`time_remaining`, `price_up`, `price_down`,
`btc_diff`, the order book, your position) and actions (`buy_up`, `buy_down`,
`close_position`, `cancel_order`). **The full reference lives in
[`rules/STRATEGY_GUIDE.md`](rules/STRATEGY_GUIDE.md)** — read it before writing
anything non-trivial. `strategies/sixty_cent_buyer.py` is a fully-commented
starting template.

Iterate fast from the CLI:

```bash
python3 run_backtest.py --strategy strategies/my_strategy.py --trades
python3 run_backtest.py --realistic            # model latency + book-walking fills
```

---

## Data

Everything lives in three SQLite files under `data/`:

| File                  | Table        | Holds |
|-----------------------|--------------|-------|
| `polymarket_data.db`  | `markets`    | one row per market: id, slug, start/end time, `winner` (`up`/`down`), BTC price at start/end. |
|                       | `snapshots`  | per-tick `price_up`, `price_down`, `btc_price`. |
| `orderbook_data.db`   | `orderbooks` | per-tick top-of-book `asks_up/bids_up/asks_dn/bids_dn` (JSON lists of `{price, size}`). Used for realistic fills. |
| `binance_1s.db`       | `btc_1s`     | 1-second BTC/USDT candles. `avg_range_cache` stores volatility lookbacks. |

The bundled sample is 10 consecutive real 5-minute BTC up/down markets
(~3 MB total). **To backtest your own history, drop in larger DBs with the same
schema** — the engine and GUI pick up whatever markets are present. With
`requests` installed and recent timestamps, the engine can backfill missing
1-second BTC candles from the public Binance REST API automatically.

> The sample is included for convenience and reproducibility only. Prices come
> from public Polymarket/Binance market data.

---

## Notes & disclaimer

- **Fill modes.** Instant (default) fills at the recorded ask; `--realistic`
  models a 30 ms placement delay, 250 ms extra for takers, and walks the real
  order book for both entries and exits. Fees use a 7.2% taker rate.
- **Not financial advice.** This is a research/educational tool. Backtested
  results are not predictive of live performance; real markets add latency,
  slippage, and adverse selection beyond what any replay captures.
- **License:** MIT — see [`LICENSE`](LICENSE).
