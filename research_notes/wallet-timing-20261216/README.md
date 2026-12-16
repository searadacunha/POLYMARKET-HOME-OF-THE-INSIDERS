# How much does wallet co-timing depend on the clock?

**The 60-second finding changes with the null model.** Five pairs cross 5% after Holm under independent rotations of each outcome. No pair does under any of four common wallet clocks. All 127 matches in those five pairs are on five-minute BTC contracts. A common trading schedule is a plausible explanation. One pair also shows unusual same-second clustering under a separate, exploratory comparison of similar BTC rounds. The evidence cannot identify a controller, private information, manipulation or a profitable strategy.

## Run offline

From this directory, set PM to a local checkout of POLYMARKET-HOME-OF-THE-INSIDERS with its published archives. The run used Python 3.12.16 and repository revision a3f7cbcfba82cb207c1e76de03136738e358b886. No third-party package, API, database or credentials are required.

```sh
PM=/path/to/POLYMARKET-HOME-OF-THE-INSIDERS
python3 -B test_pair_timing.py
python3 -B sensitivity.py --repo "$PM" | cmp - results.json
```

The script pins the SHA-256 digests of `pairs.csv` and `inputs.json` in `research_notes/toolkit-validation-20261129/false_positives`, verifies every used activity archive against that manifest and checks all 84 observed counts before reporting results. The archived p-values are read directly for the baseline. The additive calculations write only to standard output.

## Selection and measurement

The published capped cohort retains accounts with at most 3,500 activity rows and pairs with at least one purchased outcome in common. There are 84 unshifted pairs involving 46 accounts in a cohort sharing a payment route. The pairs overlap. They have no ground-truth coordination labels.

Use BUY trades with positive cash no larger than share size, measured in six-decimal units. Discard every transaction in which both wallets bought. Count a condition and outcome index once if any remaining timestamps differ by at most 60 seconds. For time diagnostics choose the smallest gap, then the earliest first timestamp among tied minima. A slug supplies a nominal interval only. Actual order placement, opening and closing times are unknown.

## Primary comparison

Each row corrects its 84 comparisons by Holm. The rows are alternative assumptions about timing, chosen retrospectively, with no global correction across models.

| Timing model | Raw ≤ 0.05 | Holm ≤ 0.05 | Smallest adjusted value |
|---|---:|---:|---:|
| Archived Monte Carlo, 199 draws | 8 | 0 | 0.4200 |
| Upper bound under independent rotations | 9 | 5 | 2.51 × 10⁻⁸³ |
| Common phase within each UTC day | 23 | 0 | 0.0583 |
| Common phase within each UTC hour | 15 | 0 | 0.0933 |
| Common phase within each 15 minutes | 1 | 0 | 0.1867 |
| Common phase within each 5 minutes | 1 | 0 | 0.5600 |

With the plus-one estimator the archived minimum attainable p is 1/200. Holm starts at 0.05/84, so at least 1,679 draws are needed even to make the first rejection possible. This resolution limit explains the baseline's inability to reject any pair.

**Independent rotations.** For each outcome the archived model independently rotates each wallet's purchase times on a circle of length T equal to the larger of 1,200 seconds and the observed range plus 60 seconds. The relative phase is uniform. Linear proximity implies circular proximity. The union of intervals [x − y − 60, x − y + 60] modulo T, divided by T, gives an upper bound on the model probability for that outcome. Independence across outcomes within this model permits a Poisson-binomial upper tail. This bounds the idealized simulation probability conditional on the observed trains. It does not validate the model. Its minimum span is four times the nominal five-minute BTC interval.

**Common phase.** Hold one wallet fixed. Use one uniform phase shared by every purchase of the other wallet, wrapping each time within its original UTC bucket. For each outcome take the union of phases producing a linear match, including matches across neighboring buckets. Sweep the interval endpoints to integrate the count tail exactly. Repeat in reverse and retain the larger probability. These continuous shifts couple outcomes and preserve bucket membership. They can still move a buy outside the life of a contract and ignore clock rounding. The five independent-rotation rejections involve just seven wallets.

## Exploratory BTC round permutations

Retain BTC rounds with five- or fifteen-minute slugs. Within each UTC start date, duration and outcome index, shuffle one wallet's complete lists of offsets from nominal round start across the comparable rounds of that pair. The other wallet stays fixed. Singletons and unrecognized contracts remain fixed. Only 21 pairs have movable rounds. The simulation uses 49,999 draws with Python seed 20261215 plus the zero-based archived pair index and a plus-one tail. Holm covers 336 comparisons across 84 pairs, two endpoints and two exclusions.

One pair accounts for every adjusted rejection here. Its matches span two UTC days. Every retained buy on the 85 common outcomes shows a one-cent price. The earlier purchase of the closest pair falls within ten seconds of nominal end in 42 outcomes. The wallets also bought in 264 shared transactions. All those transactions are already excluded. The stricter analysis removes entire outcomes touched by such transactions, eliminating 67 of 85.

| Exclusion | Endpoint | Matches | Draws at least as large | Raw p | Holm |
|---|---|---:|---:|---:|---:|
| Shared transactions | Within 60 s | 85/85 | 0 | 0.00002 | 0.00672 |
| Shared transactions | Same recorded second | 73/85 | 0 | 0.00002 | 0.00672 |
| Touched outcomes | Within 60 s | 18/18 | 278 | 0.00558 | 1.00000 |
| Touched outcomes | Same recorded second | 11/18 | 0 | 0.00002 | 0.00672 |

Zero exceedances imply a single-run, one-sided 95% upper limit of approximately 0.000060 for the conditional simulation probability under independent draws. Selection, model error and multiplicity are outside that interval. Round exchangeability may fail with intraday regime changes, volatility, public triggers, repeated one-cent orders, matching mechanics or common timestamp granularity. Same-second clustering was examined after inspecting the data. A prospective test would need independent dates, comparable unrelated traders and order or block timing. These results establish neither false-positive rates in the wild nor out-of-sample predictive performance.

[Replication on 17 other pairs](../wallet-replication-20261216/README.md) excludes every wallet in this comparison.

[Simulated public triggers](../wallet-calibration-20261216/README.md) produced 199 flags among 200 non-copying pairs in the same-second comparison at a raw 5% threshold. This result rules out using that statistic alone to infer copying.
