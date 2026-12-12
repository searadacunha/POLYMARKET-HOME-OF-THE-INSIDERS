# MISSION 001 — First inventory of POLYMARKET-HOME-OF-THE-INSIDERS (documentary audit, pass 1)

Status: **PASS 1 — documentary only.** Read on 2026-11-30 from `main` at `a3f7cbcfba82` (127 remote branches, 8 open PRs: #114, #115, #116, #120, #125, #128, #129, #130; 81 of the last 100 closed PRs merged). Nothing below has been recomputed yet unless stated. Every figure is the repository's own claim and is treated as a hypothesis to verify (spec §2, §6). Verdict vocabulary: spec §6/§21.

## 1. What the repository already establishes (claims, with its own evidence level)

| Area | Repository claim | Where | Evidence level claimed | Status for this system |
|---|---|---|---|---|
| Overall edge | `NO_EDGE_VALIDATED`: no tested pattern has positive out-of-sample net expectancy after costs | EDGE_VERDICT.md (16 Nov 2026) | frozen plan + lock hash | to re-verify (M004) |
| LONELY_THIN alert | 45 validation alerts, 28.9 % win vs 25.4 % mean price, +3.5 pts, p = 0.33 → NOT_SUPPORTED | PATTERN_RESEARCH.md, frozen 14 Nov 2026 01:03:19 UTC | frozen protocol, blind audit by 4 auditors | to re-verify; power limited (≈25 pts detectable) |
| Lonely (any history) | 362 alerts, +2.0 pts, p = 0.19 | PATTERN_RESEARCH.md | same | idem |
| Execution toll | buying ask / selling bid costs 0.1–1.9 c/share; top-of-book rarely proves 10 shares in 2 s | EDGE_VERDICT.md, LIVE_DETECTION.md | live quotes 2.5 days | baseline for all paper trading |
| Microstructure (D1–D3), copy-large (B1), baskets (E1) | negative or empty | edge_research/HYPOTHESES.md | measured 2.5 days | do not repeat without new data |
| Alert-following of previous local study | −2.65 pts (n = 2,885) | edge_research | recount | do not repeat |
| Iran Feb 2026 | 38 proxies, 36 created 22–25 Feb, NO→YES 20:49–23:35 UTC 27 Feb; 32 direct senders to one recipient; 3 Relay routes | README §1, VERIFIED_FINANCIAL_FINDINGS §1 | on-chain | "not measured against an unbiased control population" (repo's own caveat) → M005/M007 |
| Maduro/Iran 8-account cross-chain network | funding network | VERIFIED_FINANCIAL_FINDINGS §2, CASEBOOK 02 | on-chain | replicate (M003/M004) |
| Nobel Peace Prize 2025 | account 0xa430…91ca funded < 3 min before first buy, 97 % of 14,705 USD in 15 min; alert 10 h before announcement | BACKTEST_RESULTS.md, NEW_LEADS NB-1 | reconstruction of the rule's own source case | not an out-of-sample result (repo says so) |
| Maduro "out by Feb 28" | 0x6baf…94c5 LONELY_THIN 2 h 12 before repricing | BACKTEST_RESULTS.md | rule fixed before reading | single case |
| Ballon d'Or 2026, KPMG, Biden pardons, Railgun Venezuela tree, XFM paired wallets, Pulser/cashy/Car | financial links; several are negative controls | VERIFIED_FINANCIAL_FINDINGS §4–12 | mixed | M003/M004 |
| ChangeNOW → Polymarket | losing retail; no shared owner demonstrated | changenow-* investigations | repo evidence | do not reopen without a new discriminant |

## 2. Rejected or non-discriminant hypotheses (do not repeat as-is)
- Funding within the hour before a first buy is distinctive → no excess vs matched controls.
- Fresh wallet = new operator → wrong by construction (NB-2: existing trader behind fresh accounts).
- Shared service (ChangeNOW, CEX deposit) = shared owner → not demonstrated.
- Simple price moves / volume / synchronized new wallets / concentration → no advantage (PR 70 + frozen study).
- Taker directional trading on fast crypto binaries → every family lost (external, 478,155 entries).
- Selecting wallets on realized winners → circular (explicitly forbidden by the repo and by spec §21).

## 3. Methodological errors already identified by the repository itself
- Comparators with truncated histories (48 of 78 unusable) — ballon-dor-wallets counter-verification.
- Selection on press-named / winning accounts cannot show a trait is rare.
- A false total stayed in notes for a month (changenow-polymarket history_of_figures).
- External X posts repeated by others are not independent corroboration; 60 Minutes' 9-account result is attributed to Bubblemaps.
- Price at alert = last buy whatever its size (<10 USD for 22/45 alerts) → up to ±6 pts error.
- Last-14-days price window selects partly on the future (market closes early when the event happens).
- docs/corrections.md register exists (corrections C-xxx; e.g. C-022 restored in README) — to be cross-checked in M004.

## 4. Contradictions / tensions to resolve
1. README headline material (Iran 38 proxies, Maduro network) vs EDGE_VERDICT `NO_EDGE_VALIDATED`: not contradictory per se (forensic links ≠ predictive edge) but the README does not quantify base rates for the patterns it describes.
2. External Iran cohort (9 accounts, Bitquery $2,476,951; 86/101 wins) has **0/9 direct overlap** with the repo's 38 proxies — two different "Iran insider" populations.
3. Biden pardons: Bitquery $316,343 vs Bubblemaps/NPR $316,346; staking base ~$64k (NPR) vs ~$50k (Bitquery).
4. Nobel case is both the rule's source and its headline success → cannot count as validation.
5. Many PRs unmerged (#114–#130): `main` is not the full state of knowledge; drafts contain unverified material.

## 5. Gaps (what is missing for the spec's objective)
- No **prospective** (forward-in-time) journal of predictions made before resolution — this system starts one (append-only, hash-chained).
- No control population sampled on *having traded* (not on having won) at scale for funding features → M005.
- Funding features at entry time for the general population (base rates of ChangeNOW/Relay/CEX/Tornado/fresh funding) → M008.
- No calibrated model; no ground truth of confirmed insiders (only press/DOJ/CFTC allegations) → any score = anomaly level only.
- Deep-market accumulation (Maduro largest position) is invisible to ignition-based rules → needs position-building features.
- X/Twitter collection lacks an authorised API in n8n (spec §5).

## 6. Open hypotheses proposed to GPT (GPT decides; none is pre-validated)
- H-OPEN-1: Entry-time *funding source class* (fresh CEX withdrawal / bridge / mixer / ChangeNOW) is more frequent among entries that precede large repricings than among matched entries (same market, same price band, same hour) — control: matched entries; invalidation: CI of excess includes 0 after multiple-comparison correction.
- H-OPEN-2: Position-building in deep markets (cumulative share of 24 h buy volume by one wallet, without price ignition) carries information beyond price — invalidation: calibration slope vs price not different from 1 on held-out events.
- H-OPEN-3: Cross-market coordination (≥3 fresh wallets, same funder within 72 h, same side within 6 h) — control: permutation of funders within day.
- H-OPEN-4: Replicate the sports favorite–longshot lead (external sturzael e23) — note: outside the insider scope, keep separate.

## 7. Pending missions (spec §20)
M001 this pass (documentary) → recomputation pass on demand; M002 external inventory (EXTERNAL_RESEARCH running every 6 h); M003 Inca Digital & majors replication (replication.case); M004 re-verification of the repo; M005 control population; M006 point-in-time wallet features; M007 suspects vs population; M008 discriminant patterns; M009 first INSIDER SIGNAL SCORE (anomaly-v0 exists, unweighted, not a probability); M010 walk-forward backtest; M011 prospective validation & paper trading (journal started); M012 continuous GPT-led research.
