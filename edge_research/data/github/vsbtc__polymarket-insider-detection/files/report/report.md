# Insider Trading Detection on Polymarket
### An end-to-end on-chain investigation — methodology, ranking system, and findings
**Analysis window:** 1 Nov 2025 – 1 May 2026  **·**  **Date:** June 2026

---

## 1. Executive summary

This investigation builds an end-to-end, reproducible pipeline that collects public Polymarket data, isolates the markets where informed/insider trading is *possible*, and ranks the traders most likely to have acted on material non-public information.

The approach is a **four-stage funnel**:

1. **Find the events** — scan resolved markets for a *discrete pre-resolution price jump* (the signature of a reveal: an appointment, a ruling, a search-ranking, a military operation).
2. **Judge susceptibility** — an **Opus 4.8 classifier** scores whether each market can host insider trading *at all* (is the outcome material, non-public, and held by a small identifiable group?), so price/forecast/election markets — where no one holds the answer early — are weighted out.
3. **Score the actors** — for every wallet that bought the eventual winner *at a discount* before the jump, compute explainable heuristics (cheap entry, size vs. liquidity, one-sidedness, timing), weight them by the market's susceptibility, and confirm them with the wallet's *cross-market track record* (does it beat the implied odds?).
4. **Attribute on-chain** — trace Polygon funding to flag fresh, single-purpose, or commonly-funded (Sybil) wallets.

**The ranking is validated against independent ground truth.** Run blind, it places the prosecuted insider **AlphaRaccoon** (Google engineer **Michele Spagnuolo**, charged by the CFTC/DOJ) at **#5 of 7,784** — and AlphaRaccoon holds the single **most statistically improbable track record in the dataset** (a fair-odds trader matches it about once in 1.3 million). It also independently surfaces the **Venezuela/Maduro operation** — the second prosecuted case, Green Beret M.Sgt. **Gannon Van Dyke**. The top of the board is dominated by **US–Iran military-strike insiders**: **13 of the 75 High-tier wallets — including the prosecuted AlphaRaccoon (#5) and 6 of the top 10 — are independently named in the Bubblemaps / CBS _60 Minutes_ investigation or the CFTC/DOJ prosecutions.** The High tier also captures crypto-airdrop insiders (e.g. the Lighter airdrop), a **coordinated six-wallet funding ring** (three of them caught only by the funding links) surfaced on-chain, and **early-exiting insiders who sold the winner before resolution** to mask their footprint.

| Funnel stage | Count |
|---|---|
| Unique resolved markets in scope | 63,472 |
| Markets price-scanned for a reveal jump | 2,899 |
| **Reveal-markets** (discrete pre-resolution jump) | **1,346** |
| Reveal-markets deep-analysed (trade tapes pulled) | 1,025 |
| Markets scored for insider-susceptibility (Opus 4.8) | 1,557 |
| Wallet × market informed-entry records | 17,887 |
| Unique flagged wallets ranked | 7,784 |
| **Tiers (susceptibility-weighted)** | **75 High · 273 Medium · 7,436 Low** |

All code, the written methodology, and the CSV investigation artifacts are included (Section 10).

---

## 2. Objective & scope

**Objective.** Identify Polymarket accounts that exhibit informed/insider trading patterns within 1 Nov 2025 – 1 May 2026, with an *explainable, defensible* methodology and a likelihood ranking.

**What “insider/informed” means on Polymarket.** A binary event contract settles at $1 (YES) or $0 (NO). An informed actor who knows a discrete outcome before it is public buys the eventual winner cheaply, then the market re-prices to ~$1 at the reveal. The detection problem is to separate that from legitimate high-conviction speculation and from simply buying favourites.

**Scope decisions (and why).**
- **Categories.** Polymarket is dominated by tens of thousands of **live sports / e-sports / crypto-price** markets that resolve on *public, real-time* outcomes, where insider information barely applies. I enumerate the discrete-reveal topical tags — `politics, geopolitics, world, business, tech, science, economy, elections, pop-culture, foreign-policy, trump, ai` plus the categories that specifically hold material non-public information: **health/FDA, legal/courts, monetary (Fed), corporate (earnings, M&A, IPO), regulatory, appointments, and space/launch** — then **extend with the susceptibility classifier (§5.5)** into the normally-excluded **crypto discrete events** (launches, airdrops, listings) and **sports / e-sports personnel events** (trades, hirings, drafts). The classifier is the gatekeeper, so coverage is **category-agnostic rather than tag-limited**: it judges each market and weights out whatever cannot host an insider (price, live-game, election-by-public-vote, tweet-count → NONE), so broadening the net adds recall without admitting false positives.
- **Market-level windowing.** Many high-value events are long-running *series* — e.g. “US strikes Iran by `<date>`” spans dozens of dated sub-markets. Each market is scoped by **its own resolution timestamp**, so every sub-market resolving inside the window is captured even when the parent event extends beyond it. This is what brings the platform's largest insider-prone series (the Iran strike-by-date and Fed-chair-nomination markets) fully into scope.
- **Liquidity.** Insiders need liquidity to deploy size and cash out; every documented case lived in a market with real volume. The scan requires ≥ $10k volume and a decisive resolution.

---

## 3. Data collection & pipeline

All data is from **public Polymarket APIs** (no API key required for reads) plus **Polygon on-chain** data via the Etherscan V2 API.

| Source | Endpoint | Used for |
|---|---|---|
| Gamma | `/events?tag_slug=…`, `/markets` | Scoped market universe, resolution, volume, tokens |
| CLOB | `/prices-history`, `/markets/{conditionId}` | Pre-resolution price path → reveal-jump detection; clean token IDs |
| Data API | `/trades?market=…`, `/trades?user=…` | Trade tapes (wallet, side, price, size, timestamp, tx hash); full wallet histories |
| Etherscan V2 (Polygon, chainid 137) | `/api?module=account&action=tokentx` | USDC funding traces → wallet age & common-funder clustering |

**Pipeline modules** (`src/`):

```
collect_markets.py + collect_extra.py → detect_jumps.py → collect_trades.py → build_features.py ─┐
classify_markets.py  (Opus 4.8 susceptibility) ─┐                                                │
                                 enrich_wallets.py ──┴────────────────────────→ score.py → onchain.py
validate.py · case_study.py · fig_case.py · make_pdf.py     (validation / dossier / figure / PDF)
```

**Engineering notes (non-obvious API behaviour the pipeline handles):**
- Gamma caps `offset` at ~10,000 and page size at 100 → the scanner enumerates per tag, ordered by volume, and windows each market by its own resolution date (§2).
- 77-digit CLOB token IDs corrupt to floats if read carelessly → always parsed as strings.
- `/prices-history` needs `startTs`/`endTs` (its `interval=max` returns empty for resolved markets) and caps points-per-request → bounded 30-day window at hourly fidelity.
- **`/trades` is newest-first and offset-capped at ~4,000**, so on a busy market the reachable trades are *all post-reveal*. This is solved with the **`filterType=CASH&filterAmount` size filter**, which both beats the cap *and* isolates the insider-sized positions (≥ $1,000), with adaptive escalation if needed.

---

## 4. Heuristics

Every heuristic is grounded in a documented detection tool or a prosecuted case (Polysights/Insider-Finder, Kalshi “Poirot”, Chainalysis, the CFTC/DOJ charges), not invented.

| Family | Heuristic | Operationalised as |
|---|---|---|
| **Timing** | Bought before the reveal; *leads* the price move | `pre_jump_frac`, `lead_time_h` vs. the detected jump time |
| **Conviction** | One-sided, unhedged, oversized vs. liquidity | `one_sided` = winning-buy $ / all-buy $; `mkt_share` = entry $ / volume |
| **Cheap capture** | Bought the eventual $1 winner at a deep discount | `avg_entry_price`, `upside_per_share`, `paper_edge` |
| **Track record** | Wins *beyond the odds it paid*, repeatedly | **`calib_edge` = accuracy − mean entry price** (sample-gated); **`luck_pvalue`** = Poisson-binomial significance of the record; `n_susp_bets` |
| **Concentration** | Activity focused on one event/domain | `top_event_share` |
| **Lifecycle (on-chain)** | Fresh / single-purpose wallet; common funder | `n_markets`, wallet age, `first_funder`, `funder_cluster_size` |
| **Context** | *Can this market host an insider at all?* | **Opus 4.8 classifier** → susceptibility score + insider class, used as a per-market weight |

**The single most important refinement: calibration, not raw accuracy.** A “favourite-farmer” who always buys 84¢ favourites wins ~84% of the time — high accuracy, *zero* information edge. An insider wins ~95% on ~55¢ bets. I therefore score **accuracy minus the implied probability paid** (`calib_edge`). This one change demotes the prolific-favourite-buyers that naïve accuracy would flag, and is what keeps the High tier clean.

---

## 5. Detection methodology

**5.1 Reveal-jump detection (market level).** For each candidate market the pipeline pulls the winning token's price history and measures the sharpest rise over any 6-hour window near resolution. A market is a **reveal** if the winning side jumped ≥ 0.15 from a pre-jump price ≤ 0.90 — i.e. it was *uncertain*, then snapped to certainty. This correctly keeps d4vd (9¢ → $1) and the Iran-strike markets while screening out efficient markets that drifted to certainty gradually (e.g. Trump-Nobel, +0.03).

**5.2 Informed-entry features (wallet × market).** From the size-filtered tape the pipeline isolates winning-side BUYs at a discount (price < 0.95) before resolution and computes, per wallet: cheapness, size-vs-liquidity, one-sidedness, timing, and `paper_edge`. *I gate on cheapness rather than a hard timestamp* because an insider often **leads** the ramp (their own buying is the jump).

**5.3 Cross-market enrichment (wallet level).** For the top suspects the pipeline pulls the wallet's entire trade history and computes account age, single-purpose-ness, concentration, realized P&L, and the calibration edge against every in-scope market they ever traded.

I also attach a **statistical-significance test** answering the question any single suspect ultimately faces — *could this record just be luck?* Under the null that markets are fairly priced, each resolved bet wins with probability equal to the price the wallet paid, so its win-count is a **Poisson-binomial** variable; the reported upper-tail p-value `luck_pvalue` (and `neg_log10_p = −log₁₀p`) is the chance a no-edge trader would do this well *on exactly these bets at these prices*. Because it conditions on the prices paid, winning a 10¢ longshot counts enormously and winning an 84¢ favourite barely at all — the rigorous form of the calibration insight, and stricter than the naïve "win-rate > 80%" test public tools use. It is reported **as evidence alongside the score, not folded into the weights**; it is most decisive for *serial* actors (e.g. AlphaRaccoon, p ≈ 8×10⁻⁷; §7.1) and near-mute for one-shot bettors, who are instead caught by the single-bet, fresh-wallet and cluster signals.

**Realized P&L is computed from cash flows** — sells (cash in) minus buys (cash out) plus any net position settled at resolution — *not* assumed held to $1. This credits an insider who **sold the winner before resolution** (a common footprint-reduction tactic) instead of showing them as having profited nothing, and it correctly re-classifies in/out traders whose held-to-resolution P&L was misleading. The pipeline additionally flags the **informed-exit footprint** (`pct_realized_by_exit`): the share of a wallet's winning-side value taken by selling into strength (≥ 90¢) *before* resolution. A wallet that bought a susceptible winner cheaply **and** dumped it early is doubly suspicious — it had the edge and acted to mask it — and earns a small `s_exit` score term (§6).

**5.4 On-chain funding forensics (Polygon).** For High/Medium suspects the pipeline traces inbound USDC(.e) to recover first-funding time (→ wallet age and *funded-shortly-before-the-bet*) and the first funder address, then clusters wallets by shared funder to expose coordinated/Sybil rings — **excluding high-fanout funders** (CEX hot wallets, bridges, relayers that pay hundreds-to-thousands of addresses across *both* USDC variants), since a shared *service* is not coordination. Results fold in as the `s_chain` sub-score (`onchain.py`).

**5.5 Market-susceptibility classifier (Opus 4.8).** Timing and behaviour tell you *where money moved suspiciously*; they don't tell you whether insider information can even exist. I add a language-model classifier that judges each market against the legal test for insider trading — is the outcome (1) **material**, (2) **non-public** before resolution, and (3) held in advance by a **small, identifiable group**? It returns a graded susceptibility (NONE→HIGH), a 0–1 score, the **plausible insider class** (the real-world population to examine — "Google employees", "protocol team & VCs", "government/military officials") and a one-line rationale, as validated structured output. On a labelled spectrum it scores **10/10** (token launches, Year-in-Search, military strikes → HIGH; BTC-price, live sports, "will-X-say-a-word" → NONE), and every per-market verdict ships with its one-line rationale in `market_insiderability.csv`, so all 1,557 judgments are individually auditable rather than taken on faith. Across the reveal-markets, **44% are not genuinely insider-susceptible** — elections (a public electorate), price/forecast markets, and tweet-count props that merely *looked* like reveals. Its score becomes a **per-market weight** in the wallet score (§6), zeroing those false venues; it also doubles as a principled replacement for hand-maintained tag/keyword scoping — it independently rates crypto token-launch and airdrop markets HIGH. Code: `classify_markets.py`.

---

## 6. Scoring & ranking system

The **Informed-Trading Likelihood Score** is a transparent weighted composite — every term is inspectable in the output CSV.

**Per-bet suspicion** (`m_score`), weighted by whether the market can host insiders at all:
```
m_score = (0.32·cheap + 0.18·size + 0.15·conviction + 0.15·timing + 0.20·edge) × susceptibility
```

**Per-wallet score** (best bet + track record + lifecycle):
```
score = 0.45·base_m + 0.12·repeat + 0.22·s_calib + 0.09·s_conc + 0.12·s_fresh
        ×0.65  if the wallet is a net loser by realized cash-flow P&L
        +0.15·s_chain   (on-chain: fresh funding + shared funder)
        +0.08·s_exit    (sold a susceptible winner into strength before resolution)
```
where `base_m` is the wallet's most-suspicious single bet (already susceptibility-weighted), `repeat` rewards serial behaviour, `s_calib` is the sample-gated calibration edge, `s_conc` concentration, `s_fresh` single-purpose-ness, and `s_exit` the informed-exit footprint (§5.3), gated by `base_m` so it only credits exits on markets the wallet bought a susceptible winner in.

**Tiers:** High ≥ 0.45 · Medium 0.30–0.45 · Low < 0.30. The susceptibility weight is deliberately strict — it pulls a NONE-market bet to zero and roughly halves a MEDIUM one — so the High tier (75 wallets, ~1% of those ranked) concentrates on genuine private-reveal venues.

**Design rationale.** A single decisive insider bet is enough to be flagged (`base_m`), but a *pattern* of beating the odds (`s_calib`, `repeat`) and a suspicious *lifecycle* (`s_fresh`, `s_chain`) are what move a wallet to High. The net-loser penalty and calibration term are the primary false-positive controls — they remove whales and favourite-farmers who look superficially successful.

---

## 7. Validation against ground truth

Three independent reference points fall inside the analysis window — two *prosecuted* cases and one published professional investigation. The pipeline re-discovers all three, blind. “Blind” is meant precisely — knowledge of these cases informed *coverage* decisions (e.g. keeping the long-running strike-by-date series in scope), but never the per-wallet **scoring weights**, which are fixed from documented detection methods (§4) rather than fitted to the known answers.

### 7.1 AlphaRaccoon — the Google “Year in Search” insider (ranked #5 of 7,784)

The [CFTC and DOJ charged](https://www.cftc.gov/PressRoom/PressReleases/9237-26) **Michele Spagnuolo**, a Google software engineer, for using an internal Google tool to bet on Google's 2025 Year-in-Search rankings. His account *AlphaRaccoon* was renamed to a raw address (`0xafEe…`) after being flagged — which is why it appears under that label in the tape.

The scorer ranks **`0xafEe` #5 of 7,784** (score 0.67). It bought **d4vd-YES at a ~6¢ average, days before** the 4 Dec reveal, and its cross-market calibration edge is **+0.27** (wins 92% on bets priced near 50–65¢). **Its track record is statistically decisive: 36 of 39 in-scope resolved bets correct where the prices it paid imply only ≈25 — a Poisson-binomial p ≈ 7.5×10⁻⁷, a fair-odds trader matches it about once in 1.3 million** (`neg_log10_p` = 6.12, *the most significant in the entire dataset*; even Bonferroni-corrected across all 7,784 ranked wallets it stays significant at ≈ 6×10⁻³). The four wallets above it are themselves cheap-winning US–Iran military-strike insiders (§8.3); AlphaRaccoon's on-chain bonus is **zero** — an established, exchange-funded account active since May 2024 — so it is flagged *purely* on trading behaviour. Reconstructing the full wallet (`case_study.py`) shows the textbook insider footprint across his employer's domain:

| Market (Google-domain) | Side | Avg price | Outcome | P&L |
|---|---|---|---|---|
| Pope Leo XIV #1 searched | NO | 0.56 | correct | +$161k |
| **d4vd #1 searched** | **YES** | **0.05** | **correct** | **+$133k** |
| Bianca Censori #1 searched | NO | 0.85 | correct | +$120k |
| Trump #1 searched | NO | 0.91 | correct | +$42k |
| **Gemini 3.0 release-date markets** | mixed | — | correct | +$74k |

He traded Google's unreleased search rankings **and** his employer's unannounced product (Gemini 3.0) launch timing — net ≈ +$0.66M on in-scope resolved markets (the CFTC complaint alleges ≈ $1.2M in total profits across at least 23 Year-in-Search contracts; the figure here counts only the in-window markets the pipeline scores). Notably his account is **not** fresh: a naïve “fresh-wallet” rule would miss him; only the *behavioural* signals (cheap pre-reveal entries + calibration edge) catch him.

![d4vd-YES price path with AlphaRaccoon's cheap pre-reveal BUYs](figures/d4vd_insider.png)

*Figure 1 — d4vd-YES re-prices from ~9¢ to $1 at the 4 Dec Year-in-Search reveal. AlphaRaccoon's BUYs (red) sit at the bottom-left, accumulated days earlier at a ~6¢ average — bought the eventual winner while the market still gave it almost no chance.*

### 7.2 Venezuela / Maduro operation — surfaced by cluster analysis

The **“US × Venezuela military engagement”** series is among the most-clustered in the dataset — **277 flagged wallets** on the headline market bought the cheap winning side. This is the same event behind the [prosecuted Green Beret case](https://www.justice.gov/opa/pr/us-soldier-charged-using-classified-information-profit-prediction-market-bets) (M.Sgt. **Gannon Van Dyke**, who created a Polymarket account days before betting ~$33k on the operation he helped execute and reaped $400k+). On-chain tracing (§8.5) shows these wallets are largely **independently exchange-funded** — many *separate* informed actors converging on one leak-sensitive operation, the pattern the prosecution describes.

### 7.3 Independent corroboration — a professional investigation converges on the ranking

Where professional investigators have published their own findings, they are an *out-of-sample* test of a ranking produced blind from public data. They align:

- Blockchain-analytics firm **Bubblemaps**, in a segment with **[CBS's 60 Minutes](https://www.cbsnews.com/news/betting-on-iran-war-insider-trading-concerns-prediction-markets-60-minutes/)**, flagged a cluster of US–Iran strike-market accounts that profited ≈ $2.4M at a **98% win rate**. Those markets dominate the High tier (§8.1) — and so do those accounts: **13 of the 75 High-tier wallets are independently named in published insider investigations or the CFTC/DOJ prosecutions** — including `whopperlover` (#1), `65154861` (#2), `gaba4` (#7), `neodbs` (#9), `flowjj` (#10) and `Magamyman` (#34). The on-chain stage adds what the published account lists did not: it surfaces a **coordinated six-wallet ring — two personal funders (one the #3-ranked trader) seeding four fresh accounts, three of which per-wallet scoring missed** (§8.5).
- **Polymarket's own platform flagged one of these accounts in real time.** Its [official account](https://x.com/Polymarket/status/1935448595378909355) publicly questioned **`flydartball`** — *over half a million dollars on the U.S. striking Iran, the only market it had ever traded* — and that account lands independently at **#11 High** in this ranking. The venue operator and a blind, automated method converging on the same wallet is an independent check of a different kind than a published list.
- On-chain investigator **[Morsy](https://www.cryptotimes.io/2025/12/29/lighter-insiders-accused-of-rigging-airdrop-bets-on-polymarket/)** flagged the **Lighter airdrop** for insider clustering — the market where the top crypto suspect, **`DROBOBAS` (#44)**, sits.
- Both **prosecuted** in-window cases land at the top: **Spagnuolo / AlphaRaccoon** (#5, §7.1) and **M.Sgt. Gannon Van Dyke** (Venezuela / Maduro, §7.2).

That a blind, automated method places the same accounts, markets, and individuals that professional investigators — and federal prosecutors — independently identified at the very top of its ranking, while surfacing dozens of additional High-tier wallets they did not name, is strong evidence the method captures real informed trading rather than over-fitting any single example.

---

## 8. Findings

**8.1 Tier distribution.** **75 wallets** (≈1% of those ranked) land in the **High** tier (score ≥ 0.45), 273 Medium, 7,436 Low. The High tier is overwhelmingly **US–Iran / Middle-East military-strike** insiders (68 of 75), with the remainder spanning the Venezuela/Maduro operation (5), Year-in-Search (AlphaRaccoon) and a crypto airdrop. That concentration is itself a finding: military strike-timing is the platform's dominant insider venue, consistent with the external investigations (§7.3) and the [Israeli indictments of two citizens](https://www.timesofisrael.com/two-indicted-for-using-classified-info-to-place-online-bets-on-military-operations/) for the same conduct. The full ranking is `wallet_rankings.csv`; the per-bet evidence is `wallet_market_features.csv`. The High tier also contains **early-exiters** — wallets that sold the winning side into strength (≥ 90¢) *before* resolution rather than holding to settlement, masking their footprint. **Three exited their entire winning position pre-settlement** (one realizing ~$338k that way), and more than a dozen realized at least half their winning-side value by early exit (`pct_realized_by_exit` ≥ 0.5) — a tactic the cash-flow P&L and `s_exit` signal surface but a held-to-resolution view would miss (§5.3).

**8.2 Geopolitical / military markets dominate.** The reveal-markets attracting the most cheap-winning bettors are overwhelmingly military/geopolitical timing events — precisely where leaked government/operational information has value:

| Reveal-market | Flagged wallets | Susceptibility |
|---|---|---|
| US strikes Iran by March 31 | 432 | HIGH |
| US strikes Iran by February 27 | 312 | HIGH |
| US strikes Iran by January 14 | 294 | HIGH |
| US × Venezuela military engagement (by Nov 30) | 277 | HIGH |
| US strikes Iran by June 30 | 267 | HIGH |
| Lighter airdrop (Dec 29) | 214 | HIGH |

*(Two markets with even more cheap-winning bettors — a crude-oil price market and a foreign-election market — are correctly rated **NONE/LOW** by the classifier and weighted out; see §8.4.)*

**8.3 Top individual suspects.** The top of the ranking is led by US–Iran military-strike insiders, with the prosecuted AlphaRaccoon at #5 (full list in `wallet_rankings.csv`):

| Rank | Wallet | Signature bet (susceptibility) | Avg entry | Read |
|---|---|---|---|---|
| 1–2 | whopperlover, 65154861 | US/Israel strikes Iran by Feb 28 — **HIGH** | 0.12–0.19 | Cheap winning YES, +$266–319k each; calibration edge 0.42–0.53 |
| 3 | xores63838 | US/Israel strikes Iran by Feb 28 — **HIGH** | 0.24 | Cheap winning YES; also a **personal funder** in the six-wallet ring (§8.5) |
| **5** | **0xafEe** | d4vd #1 searched, Google — **HIGH** | **0.06** | **Prosecuted insider** (Spagnuolo); most significant record in the dataset, +$658k |
| 20 | 0x0Ad7… | Israel strikes Iran by Feb 28 — **HIGH** | 0.20 | Member of the **coordinated six-wallet ring** (§8.5) |
| 22, 26, 53 | Dicedicedice, fuego66, Planktonbets | US strikes Iran by Feb 28 — **HIGH** | 0.10–0.20 | Among the accounts named in the Bubblemaps / 60 Minutes investigation (§7.3) |
| 34 | **Magamyman** | US strikes Iran by Feb 28 — **HIGH** | 0.33 | Named in the Bubblemaps / 60 Minutes investigation; +$660k |
| 44 | **DROBOBAS** | Lighter Airdrop, Dec 29 — **HIGH** | 0.35 | **Crypto airdrop** — bought the exact snapshot date cheap; insiders = protocol team & investors |

**8.4 False-positive control.** Two mechanisms keep the High tier clean. First, the **net-loser penalty and calibration edge** demote prolific traders who look successful only by buying favourites: they win often but never beat the price they paid, and are pushed down the ranking. Second, the **susceptibility classifier neutralises markets where no MNPI can exist**: a *"Will crude oil hit $100 by end of March?"* market drew **256** cheap-winning bettors and a Hungarian-election market drew 234 — more than most genuine reveals — but a future price and a public electorate are not knowable in advance (classifier: **NONE** and **LOW** respectively), so those wallets are weighted out of the High tier rather than flooding it. This is the classifier doing what tags and keywords cannot: judging *whether an insider could exist* before anyone is accused.

**8.5 On-chain funding forensics — service-exclusion, and a confirmed cluster.** Tracing Polygon USDC(.e) funding for the High/Medium suspects, **298 of 346 were funded via high-fanout services** (CEX hot wallets / bridges / relayers paying hundreds-to-thousands of addresses); a shared *service* is not coordination, so these are excluded from clustering. This exclusion is decisive — large apparent rings **dissolve** once each funder is profiled across *both* USDC variants (exchanges paying out in native USDC), a reminder that naïve common-funder clustering massively over-flags.

**What survives the exclusion is a genuine cluster — and tracing its funding edges reveals a coordinated six-wallet ring.** Two *personal* funding wallets — `0x0700…267b` (the **#3-ranked** trader, with just **9 lifetime USDC recipients**, three orders of magnitude below a CEX) and `0x798c…7bca` — seeded four fresh Polymarket wallets in late February 2026, each through the same hand-off: a **sub-$5 "test" transfer immediately followed by the real low-four-figure stake**. All six accounts then bought the cheap winning YES on the **US/Israel-strikes-Iran** timing markets — most on the "by Feb 28" contracts, at **~$0.20** — within the same days. The linkage is the point: **three of the six scored *Low* on per-wallet behaviour** (one small, cheap bet looks unremarkable alone) and would have been missed — the **funding graph is the only thing that tied them to the High-tier accounts**. Separate fresh wallets, funded the same week through a test-transfer pattern, converging on the same leak-sensitive military market is the textbook signature of a *single operator (or tight group) running multiple accounts*. All eight funder→wallet transfers (two funders × four fresh wallets) are enumerated in `ring_funding_edges.csv`, regenerated from chain by `ring_trace.py` — so the ring is auditable from the artifacts; the cached `wallet_onchain.csv` clusters only on each wallet's *first* funder (which captures the 2-wallet seed), so recovering the full six takes this funding-edge walk. The chain also supplies a **fresh-funding / single-purpose** signal independent of clustering: several high-tier suspects were funded only **days before** the very bet they are flagged for — the classic lifecycle tell.

**8.6 Category-agnostic coverage — the classifier as gatekeeper.** Rather than trusting tags, I let the Opus 4.8 classifier judge each market, so coverage spans every insider-able category and weights out the rest. Beyond the core political/geopolitical markets, the pipeline covers:
- **Crypto discrete events** — token launches, airdrops, listings (Lighter, Monad, MegaETH); `DROBOBAS` (#44) bought the exact Lighter snapshot date cheap, days before the protocol announced (insider class: *protocol team & investors*).
- **Corporate earnings** — 255 markets such as *“Will NVIDIA beat quarterly earnings?”*; the classifier rates **all of them MEDIUM** (insider class: *“executives, finance staff, and auditors”*), correctly placing scheduled-but-monitored events below private reveals.
- **Space / IPO** — SpaceX-IPO and launch-date markets → **HIGH**.
- **Sports / e-sports personnel** — trades, coach hirings, drafts → HIGH/MEDIUM; live-game results → NONE.

Where a broad net pulls in price-shaped markets (e.g. *“market-cap-after-launch”*), the classifier rates them NONE/LOW and they fall out — so widening recall never costs precision. The result is **principled, category-agnostic coverage**: whatever can host an insider is in scope; whatever cannot is weighted to zero.

---

## 9. Limitations & false-positive control

- **Suspicion is not proof.** These heuristics flag *informed-looking* behaviour. A cheap, correct, well-timed bet can be genuine skill, a public-news reaction, or luck. Confirmation requires the on-chain funding link and, ultimately, off-chain attribution.
- **Public-information confound.** A market can re-price on public news rather than a leak. The market-level jump only establishes *opportunity*; the wallet- and chain-level signals establish *suspicion*.
- **Size-filter trade-off.** Pulling only ≥ $1,000 trades (to beat the API offset cap) can miss an insider who fragments into many sub-$1k clips. The floor is configurable.
- **Coverage.** The price-scan ranks the 13,960 ≥$10k candidates by volume and takes the largest first, so the markets scanned cover **~89% of their $9.5B in dollar-volume**. The unscanned remainder is the low-dollar tail (largest ~$0.55M, median ~$43k) — too thin to host a top-tier insider position, so it bounds recall in the Low/Medium tiers, not the High-tier findings. Other boundaries: markets tagged only outside the enumerated set, and sub-$10k niche markets below the trade-tape floor. The scan is resumable (`detect_jumps.py` skips completed markets) and scales to a full census with more compute.
- **P&L is realized cash-flow** (sells + settlement of the net held position), so wallets that *sell the winner before resolution* are correctly credited and explicitly flagged (`pct_realized_by_exit`); the residual is that the per-market size-filtered tapes can miss sub-$1k sell clips — the full wallet-history enrichment that this P&L uses does not. A wallet's headline P&L is its realized P&L **summed across the in-scope (insider-prone, in-window) markets it traded** — not its all-time Polymarket total, and not any single market — so a wallet can be a net loser lifetime yet clearly profitable on the markets where it had an edge (external profit trackers show the lifetime or single-market figure and will differ accordingly).
- **The susceptibility classifier is a model judgment.** Calibrated against ground truth (10/10) and deliberately conservative, it scores *opportunity*, not behaviour — a weight on the evidence, not evidence itself — and price *manipulation* (not classic MNPI) sits outside it.
- **The significance p-value assumes the price paid equals the fair probability.** Where a market was genuinely mispriced for non-insider reasons it can over-state significance; it measures *track-record* improbability, informative for serial traders and near-mute for one-shot actors. It is evidence, not the ranking.

---

## 10. Artifacts & reproduction

**Code (`src/`):** `config.py`, `util.py`, `collect_markets.py`, `collect_extra.py` (crypto/sports coverage), `detect_jumps.py`, `collect_trades.py`, `build_features.py`, `enrich_wallets.py`, `classify_markets.py` (Opus 4.8 susceptibility), `score.py`, `onchain.py`, `ring_trace.py` (six-wallet ring funding edges), `validate.py`, `case_study.py`, `fig_case.py`, `make_pdf.py`.

**CSV investigation artifacts (`data/processed/`):**

| File | Contents |
|---|---|
| `markets_universe.csv` | 63,472 scoped markets (metadata, resolution, tags) |
| `market_jumps.csv` | Per-market reveal-jump features (1,346 reveals flagged) |
| `wallet_market_features.csv` | 17,887 wallet×market informed-entry records + per-bet `m_score` |
| `wallet_features.csv` | Per-wallet rollup of informed-entry signals |
| `wallet_enrichment.csv` | Cross-market accuracy, calibration edge, **significance p-value**, age, P&L (top suspects) |
| `wallet_onchain.csv` | Polygon funding: first funder, wallet age, funder-cluster size |
| `ring_funding_edges.csv` | The six-wallet ring's funder→wallet transfers (§8.5), regenerated by `ring_trace.py` |
| `market_insiderability.csv` | Per-market insider-susceptibility (Opus 4.8): level, 0–1 score, insider class, rationale |
| **`wallet_rankings.csv`** | **Final ranked Informed-Trading Likelihood Score + tiers + sub-scores + `top_bet_susceptibility` + significance `neg_log10_p`** |
| `case_0xee50a3.csv` | Full AlphaRaccoon reconstruction |

*Also included as pipeline intermediates: `_to_classify.csv` / `_to_classify_extra.csv` (classifier inputs) and `extra_crypto.csv` / `extra_sports.csv` (the `collect_extra.py` crypto/sports coverage lists).*

**Reproduce:**
```bash
pip install requests pandas numpy matplotlib markdown xhtml2pdf anthropic
python src/collect_markets.py        # scoped universe (market-level windowing)
python src/collect_extra.py          # + crypto discrete-events & sports personnel markets
python src/detect_jumps.py 10000     # reveal-markets (resumable)
python src/collect_trades.py 1100    # trade tapes for reveal-markets
python src/build_features.py         # wallet features
python src/enrich_wallets.py 350     # cross-market track record + significance p-value
python src/classify_markets.py validate                             # classifier precision (set ANTHROPIC_API_KEY)
python src/classify_markets.py run data/processed/_to_classify.csv  # per-market susceptibility
python src/score.py                  # susceptibility-weighted ranking
python src/onchain.py 400            # on-chain funding for High+Medium (set ETHERSCAN_API_KEY)
python src/ring_trace.py             # six-wallet funding-ring edges (set ETHERSCAN_API_KEY)
python src/validate.py d4vd raccoon  # ground-truth check
python src/make_pdf.py               # render this report to PDF
```

---

## 11. Future work

The natural next steps fall outside this report's detection-and-linkage scope: expanding the common-funder graph to map each ring in full, and OSINT attribution of the top wallets to real-world actors. Operationally, the High tier is built to drive a platform action — stepped-up KYC or a payout hold — and the pipeline currently scores *post-resolution*; the higher-value version flags at trade time, before a market settles, when intervention is still possible.
