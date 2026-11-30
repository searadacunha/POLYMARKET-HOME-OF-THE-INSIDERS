# Polymarket Strategy Lab

**English** | [한국어](README.ko.md)

**We tested 121 trading strategies on Polymarket's short-term crypto markets. The market won. Here's all the code, all the data, and the autopsy.**

> ⚠️ **This is not a money-printing bot.** It's the opposite: a rigorous, reproducible demonstration that predicting 5m–1h crypto binaries and paying the spread has negative expected value — plus the real-time strategy-testing framework we built to prove it. If you came here to get rich, read [`research/FINDINGS.md`](research/FINDINGS.md) first. Nothing here is financial advice.

![The market already knows the answer](research/img/1_market_efficiency.png)

*478,155 resolved entries: the price you pay is the probability you get. The ~1.7-point gap is the spread — the toll every taker pays.*

## What's in the box

| | |
|---|---|
| **The finding** | [`research/FINDINGS.md`](research/FINDINGS.md) — market efficiency measured to ±1.7p, a +21-point overconfident model, mirror-image control experiments, and a catalog of the statistical traps that make losing strategies look like winners |
| **The dataset** | [`data/shadow_decisions.csv.gz`](data/shadow_decisions.csv.gz) — 527,571 labeled strategy decisions (entry features, live quotes, volume spikes, settled outcomes, realized PnL) over 8 days |
| **The lab** | A real-time shadow-testing engine: run dozens of strategy configs simultaneously against live Polymarket order books, resolve against actual settlement, compare honestly |
| **The live bot** | Full execution stack (CLOB orders, FOK/GTC, Kelly sizing, session filters, kill switch, account guards) — ships with `dry_run: true` and should probably stay that way |
| **AI-agent ready** | [`AGENTS.md`](AGENTS.md) gives coding agents (Claude Code, Cursor, ...) full repo context — restart gotchas, evaluation rules, safety rails. [`docs/ai-prompts.md`](docs/ai-prompts.md) has copy-paste prompts (EN/KR) for testing your own strategy ideas or mining the dataset |

## Why this repo exists

Every "prediction market bot" repo claims an edge and shows a backtest. This one ran **121 configurations side by side in real time** — EV models, calibrated probabilities, DTW pattern matching, candlestick + volume rules with train/test validation, momentum *and its exact mirror image*, self-recalibration on our own history, consensus stacks — and documents that **every family converged to `realized win rate ≈ ask − vig`**.

The framework is the reusable part: if you think you have a signal, this is the harness that will tell you the truth about it in days, with the traps already labeled.

## Quickstart (shadow mode — no keys, no money)

```bash
git clone https://github.com/YOURNAME/polymarket-strategy-lab
cd polymarket-strategy-lab
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd backend && python main.py
# → http://localhost:8100  (research dashboard: live signals, strategy table, shadow stats)
```

The research server needs **no API keys** — it reads public Binance and Polymarket endpoints and paper-trades everything. Strategy configs live in `backend/shadow_mode.py` (`CONFIGS`); add a dict, restart, and your strategy is being evaluated against live markets within a minute.

See [`docs/quickstart.md`](docs/quickstart.md) for strategy anatomy, the honest-evaluation checklist, and (if you must) live-trading setup.

## Architecture

```
backend/
├── main.py          research server :8100 — dashboards + APIs
├── shadow_mode.py   the lab: 121 strategy configs, decision engines
│                    (ev_pattern / momentum / recal / reverse / consensus),
│                    real-time evaluation loop, settlement resolution
├── bot.py           prediction stack: σ/drift, DTW patterns, candle+volume
│                    rules with 70/30 OOS validation
├── calibration.py   empirical probability calibration from settled windows
├── binance_ws.py    live trade streams → volume-spike detection
├── auto_bot.py      original single-strategy paper bot
├── live_main.py     live server :8200 — real-order execution (dry-run default)
├── live_bot.py      live engine: Kelly sizing, session filters, guards
├── polymarket.py    CLOB client, order placement, settlement queries
└── risk.py          kill switch, daily loss limits, consecutive-loss guard
frontend/            dashboards (research + live)
research/            FINDINGS.md + charts
data/                the 527k-row decision dataset
```

## The one-table summary

| Strategy family | Configs | Verdict |
|---|---|---|
| EV vs. calibrated probability | ~60 | Model +21p overconfident → all negative |
| Momentum follow | 5 | -$0.33/entry |
| Momentum fade (control) | 4 | -$0.33/entry — same loss ⇒ pure vig leak |
| Pattern / candle / volume | ~25 | Small positives that fail significance tests |
| Self-recalibration on own history | 3 | Every bucket 4–16p worse OOS; converges to vig |
| Reverse-the-losers | 12 | Can't reverse a toll |
| Consensus stacks | 4 | Best: t≈1.1, p≈0.27 — a coin flip with a spread |

Untested (structurally different, needs real orders): **maker/limit execution** (collect the vig instead of paying it) and **latency lead-lag**. That's where we'd look next — details in FINDINGS.

## Contributing

**Got a new idea or a strategy? Share it anytime** — open an issue with your hypothesis and we'll help you run it through the lab honestly. Ideas that get killed by the checklist are contributions too: they become part of the traps catalog.

Issues and PRs welcome — especially:
- a maker-execution module with honest fill/adverse-selection accounting
- additional market coverage (non-crypto Polymarket binaries)
- translating remaining Korean code comments to English

## License

MIT. Use it, fork it, prove us wrong — with quartile splits and t-stats, please.
