# We tested 121 strategies on Polymarket crypto markets. The market won.

**TL;DR:** Over 8 days we ran 121 strategy configurations against Polymarket's 5-minute to 1-hour crypto up/down binary markets — 527,571 live evaluations, 478,155 resolved paper entries, plus real-money trades. Every family of strategies lost. Not because our code was broken, but because the market's price already *is* the probability, and every taker trade pays the spread. This document is the evidence, including the control experiments and the statistical traps we fell into along the way.

All data is in [`data/shadow_decisions.csv.gz`](../data/shadow_decisions.csv.gz) (527k rows). All code is in this repo. Reproduce anything.

---

## Setup

- **Markets:** Polymarket "BTC/ETH/SOL/XRP/DOGE/BNB/HYPE up or down" binaries on 5m / 15m / 1h windows.
- **Engine:** a real-time *shadow* evaluator (`backend/shadow_mode.py`). Every tick, every strategy config decides "would I enter here?" against live order-book quotes; entries resolve against **Polymarket's actual settlement** (not our own price guess — an earlier version guessed and misjudged 17% of outcomes).
- **PnL model:** $10 stakes at the real ask, integer shares, order-book depth caps, per-config exit strategies (hold / take-profit / stop-loss).
- **Signals available to strategies:** parametric + empirically calibrated probability models, DTW pattern matching, candlestick/volume rules with 70/30 train-test validation, real-time volume-spike detection from Binance trade streams, cross-exchange confirmation, session-of-day stats.

**Headline number:** 478,155 resolved entries, average **-$0.213 per $10 entry (-2.1%)**, cumulative **-$102k** in paper PnL. (Strategies share windows, so this total is correlated, not a portfolio — but the per-entry average is the honest unit.)

---

## Finding 1 — The price already is the probability

Bucket every entry by the ask price paid, then check how often it actually won:

![Market efficiency](img/1_market_efficiency.png)

| Ask paid | Realized win rate | Gap |
|---|---|---|
| 26¢ | 23.2% | +3.2p |
| 40¢ | 39.4% | +0.6p |
| 50¢ | 48.8% | +1.3p |
| 59¢ | 57.4% | +1.8p |
| 78¢ | 76.4% | +1.6p |

The gap is small, always positive, and *is* the vig (spread + adverse pricing): **~1.7 points on average**. Buy at the ask, get exactly the probability you paid for, minus the toll. To win as a taker you don't need to be right — you need to be *more right than a price that is already almost exactly right*.

## Finding 2 — Our model was +21 points overconfident (and that explains everything)

The prediction stack (volatility model + drift + calibration + patterns) claimed an average win probability of **76.8%** on entered trades. Reality: **55.3%** — almost exactly the market's implied 57.0%.

![Model overconfidence](img/2_model_overconfidence.png)

So every "edge" the model saw ("I think 76%, market says 57% → underpriced!") was the model's own error, not the market's. This single fact predicts the failure of every EV-style strategy we ran, and it did.

## Finding 3 — Everything lost, from day one

![Cumulative PnL](img/3_cumulative_pnl.png)

Splitting the whole history into quarters: the first quarter was already losing (-$0.34/entry). No golden age, no regime change, no alpha decay — there was never an aggregate edge. Strategies that looked great in backtests were in-sample mirages.

## Finding 4 — The control experiments (the part we're proud of)

We didn't just run strategies; we ran their **mirror images** to separate "wrong direction" from "vig leak":

**Momentum follow vs. fade.** Buying in the direction of the intra-window move vs. against it:

| | Win rate | Avg per $10 |
|---|---|---|
| Follow momentum | 56.8% | **-$0.334** |
| Fade momentum | 43.0% | **-$0.328** |

Both sides lose *the same amount*. That's the signature of pure vig leak — direction contains no monetizable information at taker prices. (An earlier smeared aggregate had shown a "+5-11 point momentum edge"; per-entry bucketing killed it.)

**Self-recalibration.** We threw the model away and bet purely on historical realized win rates per (session × volume × ask) bucket — "bet only where our own history says the market underprices." OOS result: every bucket's realized rate came in **4–16 points below** its in-sample estimate, and the strategy converged to `realized = ask − 1.9p` — the vig, again. In-sample pockets were selection bias + band-edge effects, not mispricing.

**Reverse-the-losers.** Flipping the side of strategies with <49% win rates and large losses: doesn't work either, because reversal can't recover the vig — it only helps if the original was *systematically wrong*, and it wasn't. It was systematically *tolled*.

## Finding 5 — The survivor that wasn't

One strategy survived every filter for days: candle signal + volume spike ≥2× + US session only. +$190 cumulative, positive in both halves of a split test.

Then we split by quartiles:

![Survivor collapse](img/4_survivor_collapse.png)

Q1 **-$100**, Q2 +$191, Q3 +$181, Q4 **-$82**. Max drawdown (-$194) exceeded total profit. Longest losing streak: 24. Per-entry t-statistic: **≈1.1 (p≈0.27)** — indistinguishable from a coin flip with a spread. Half-splits pass; quartile-splits reveal.

---

## The traps catalog (what we'd tell our past selves)

1. **`MAX(win)` dedup lies in binary markets.** Group entries by window and one side always wins → fake 85% win rates. Compute wins from the settled outcome, per side.
2. **Small positive samples flip.** A fade strategy at +$0.56/entry (n=255) became -$0.78/entry at n=3,005. Nothing under ~1,000 entries deserves belief.
3. **Half-split stability is not stability.** Use quartiles minimum, plus a t-test. Our best strategy passed halves and failed quarters.
4. **Smeared aggregates invent edges.** Averaging across heterogeneous asks/sessions produced a "+5-11p momentum edge" that vanished under per-bucket accounting.
5. **In-sample bucket win rates overestimate OOS** — entering "when price < historical rate" systematically buys the cheap tail of each bucket (band-edge selection). Our recalibration buckets overshot by +4 to +16 points, every single one.
6. **Risk management does not change EV.** Kelly sizing, cooldowns, loss limits, take-profits — we built them all. They shape variance. A negative-EV bet stays negative.
7. **Session effects are real but insufficient.** US-session filters genuinely removed losing hours (a live strategy's losses were 100% Asia-session). Necessary, not sufficient.

## What we did *not* test (where edge might still live)

Everything above is **taker** trading: crossing the spread on a public signal. Two structurally different games remain untested because they can't be shadow-simulated honestly:

- **Maker / limit-order execution** — collecting the vig instead of paying it. The core uncertainty is fill probability and adverse selection, which only real orders reveal.
- **Latency / lead-lag** — Polymarket quotes lag Binance spot by moments; monetizing that is an execution race, not a prediction.

If you fork this repo to hunt for edge, hunt there. Do not run taker prediction strategies harder — we ran 121 of them for you.

## Conclusion

> On short-horizon crypto binaries, Polymarket's order book is efficient to within ~1.7 points — the vig. No combination of public price/volume signals we tested overcomes it at taker prices. The honest expected value of "predict the next candle and pay the spread" is negative, regardless of the sophistication of the predictor or the discipline of the risk management.

We consider this a successful experiment: it cost a two-digit dollar amount in live trades and produced a half-million-row labeled dataset proving *why* it can't work this way. That dataset and this framework are the deliverable.

*Data collected 2026-06-29 → 2026-07-06. Not financial advice; the opposite, if anything.*
