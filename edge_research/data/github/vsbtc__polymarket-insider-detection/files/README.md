# Insider Trading Detection on Polymarket
**Independent research project**

A reproducible pipeline that collects public Polymarket data, isolates the markets where a discrete
reveal made insider trading *possible*, and ranks the traders most likely to have traded on material
non-public information — with an explainable score and on-chain funding forensics.

> **Disclaimer** — Built entirely on public data (Polymarket APIs, Polygon on-chain records). The scores and
> tiers flag *statistically informed-looking* trading patterns; they are indicators of suspicion, **not proof of
> insider trading and not an accusation of wrongdoing** against any account or person. The prosecuted cases
> discussed (CFTC / DOJ) are matters of public record and are cited to their primary sources.

## TL;DR
- **Scope & output** — window **1 Nov 2025 – 1 May 2026**; **63,472 in-scope markets → 7,784 ranked wallets → 75 High / 273 Medium / 7,436 Low**, each with an explainable 0–1 score.
- **Method (4-stage funnel)** — (1) detect a discrete pre-resolution price *jump* (the reveal); (2) an **Opus 4.8 classifier** judges whether a market *can* host an insider at all; (3) score wallets that bought the winner cheaply before the jump on **calibration edge** (win rate − price paid), not raw accuracy; (4) trace **Polygon funding** to flag fresh / Sybil wallets.
- **Blind validation** — ranks the prosecuted insider **AlphaRaccoon** (Google engineer, charged by the CFTC/DOJ) **#5 of 7,784**, the single most improbable track record in the data (**p ≈ 7.5×10⁻⁷**, ~1 in 1.3M); independently surfaces the prosecuted **Venezuela/Maduro** case; **13 of the 75 High-tier wallets** are independently named in published investigations (**Bubblemaps / CBS 60 Minutes**) or the prosecutions.
- **On-chain edge** — surfaces a **coordinated six-wallet funding ring**; three of its members scored *Low* individually and were caught **only** by the funding graph.
- **Why it stays clean** — the calibration edge plus the susceptibility classifier zero out markets where no non-public information can exist (prices, elections), so favourite-buyers don't flood the High tier.

## Read this first
- **`report/report.pdf`** (and `report/report.md`) — the full methodology + findings report.
- **`data/processed/wallet_rankings.csv`** — the final ranked Informed-Trading Likelihood Score.

## Pipeline (run order)
```bash
pip install requests pandas numpy matplotlib markdown xhtml2pdf anthropic
python src/collect_markets.py        # 1. scoped market universe (informational tags, in-window)
python src/collect_extra.py          # 1b. + crypto discrete-events & sports personnel markets
python src/detect_jumps.py 10000     # 2. reveal-markets (discrete pre-resolution price jump)
python src/collect_trades.py 1100    # 3a. size-filtered trade tapes for reveal-markets
python src/build_features.py         # 3b. per-wallet informed-entry features
python src/enrich_wallets.py 350     # 3c. cross-market track record + significance p-value
python src/classify_markets.py run data/processed/_to_classify.csv  # 4. insider-susceptibility (ANTHROPIC_API_KEY)
python src/score.py                  # 5. susceptibility-weighted score + tiers
python src/onchain.py 400            # 6. Polygon funding forensics, High+Medium  (ETHERSCAN_API_KEY)
python src/ring_trace.py             # 6b. six-wallet funding-ring edges          (ETHERSCAN_API_KEY)
python src/validate.py d4vd raccoon  # ground-truth check (AlphaRaccoon)
python src/case_study.py             # full reconstruction of a wallet's play
python src/make_pdf.py               # render the report to PDF
```

## Layout
```
src/                 pipeline + analysis code
data/processed/      CSV investigation artifacts (universe, jumps, features, rankings)
data/raw/trades/     cached per-market trade tapes (not in the repo — rebuilt by collect_trades.py)
report/report.md     written report (+ report.pdf, figures/)
```

## Data sources (all public)
Polymarket **Gamma** (markets/events/tags), **CLOB** (price history, tokens), **Data API**
(trade tapes, wallet histories); **Polygon** on-chain USDC funding via the **Etherscan V2** API
(`chainid=137`); and **Anthropic Claude Opus 4.8** for the market-susceptibility classifier. No
private data is used. See the report for methodology, heuristics, and limitations.
