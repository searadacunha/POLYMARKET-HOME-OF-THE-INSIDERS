# False positives of the co-timing test of `compare_traders`, on negative controls

## Question

`phi_forensics.compare.compare_traders` counts the buys of two wallets on the same outcome within 60 seconds of each other,
in different transactions, and compares that count with the circular-shift null model of
`integrations/forensic-intelligence/temporal.py` (199 draws, seed 20261102, window 60 s). Beating the null is what the
tool calls at most `PROBABLE_COORDINATION`. How often does that test give a small p-value for two wallets that did not
coordinate, and how often does it find a synchronisation that was put there on purpose?

The repository's earlier false-positive figures use market outcomes as labels (whether a flagged wallet won). This note
uses controls whose answer is known by construction instead.

## Method

- Data: the published activity rows of the ledger benchmark, `investigations/ledger-benchmark-20261128/sources/data/api_rows/<account>.json.gz`
  (key `activity`, read only). `inputs.json` lists the 91 archives read, each with its SHA-256, and marks those used.
- Pairs: every pair of accounts that bought at least one same outcome (`condition_id`, `outcome_index`). A pair with no
  common outcome cannot score, so it is left out. The main run keeps accounts with at most 3,500 activity rows, for run
  time only: 84 pairs of 46 accounts. `--uncapped` repeats the shifts on all 172 pairs of 60 accounts.
- Test: `phi_forensics.calibration.compare_test`, which calls `compare_traders` itself on the pair's rows through the
  smallest stand-in reader (`calibration._Archive`, it returns the archived rows as one complete page). Nothing of the
  test is re-implemented. A pair is flagged when its p-value is at most 0.05 (also reported at 0.01). `compare.py` names
  no threshold; 0.05 is the conventional level. With 199 draws the smallest p-value is 0.005.
- Negative controls (`calibration.negative_controls`): all rows of the second account of the pair are moved by one
  offset drawn from a seeded generator, with a random sign, at three scales: 601 to 3,600 s (seed 20261129), 3,601 to
  86,400 s (seed 20261130), 86,401 to 604,800 s (seed 20261131). Each account keeps its markets, sizes, prices,
  transactions and the gaps between its own rows. Two buys g seconds apart are at least |offset| - g apart after the
  shift, so no buy pair within 60 s survives. What co-timing remains is the chance meeting of the two rhythms.
- Near shift, not a clean control: 121 to 600 s (seed 20261132). It still separates every buy pair within 60 s, but two
  wallets that buy one outcome repeatedly over minutes can meet again, by chance or by real coordination spread over
  minutes. `--uncapped` also keeps the exploratory version of it, 61 to 600 s with the same draws, which was run before
  the module required more than 120 s; there an offset under 121 s can bring a pair up to 60 s apart back within 60 s.
- Positive controls (`calibration.inject`): into the 3,601 to 86,400 s controls whose first account has at least five
  usable outcomes (80 of 84 pairs), k buys are added to the second account, each a copy of a buy of the first account on
  a different outcome, 0 to `spread` seconds later, in a new transaction. Strengths: k = 1, 2, 3, 5 within 30 s, and
  k = 5 within 300 s. Injection seed 1000 + position of the control.
- Intervals: exact Clopper-Pearson 95% intervals (`calibration.clopper_pearson`).
- Context only, not a control: the same 84 pairs unshifted. The accounts of this cohort share a payment route, so a real
  pair of the cohort cannot be assumed unrelated.

## Result

Main run (`summary.json`, `pairs.csv`):

| Set | Pairs | Statistic above 0 | Flagged at 0.05 | Rate, exact 95% |
| --- | ---: | ---: | ---: | --- |
| Shift 601 to 3,600 s | 84 | 0 | 0 | 0, [0, 0.043] |
| Shift 3,601 to 86,400 s | 84 | 0 | 0 | 0, [0, 0.043] |
| Shift 86,401 to 604,800 s | 84 | 0 | 0 | 0, [0, 0.043] |
| Negative controls pooled | 252 | 0 | 0 | 0, [0, 0.0145] |
| Near shift 121 to 600 s | 84 | 2 | 0 | 0, [0, 0.043] |
| Unshifted cohort pairs (not a control) | 84 | 23 | 8 | 0.095 |

Positive controls (80 pairs each, flagged at 0.05):

| Injected | Flagged | Rate, exact 95% |
| --- | ---: | --- |
| none (the same 80 controls) | 0 | 0, [0, 0.045] |
| 1 buy within 30 s | 5 | 0.0625, [0.021, 0.140] |
| 2 buys within 30 s | 77 | 0.9625, [0.894, 0.992] |
| 3 buys within 30 s | 80 | 1, [0.955, 1] |
| 5 buys within 30 s | 80 | 1, [0.955, 1] |
| 5 buys within 300 s | 9 | 0.1125, [0.053, 0.203] |

Uncapped run (`uncapped_summary.json`, `uncapped_pairs.csv`, 172 pairs):

| Set | Pairs | Statistic above 0 | Flagged at 0.05 | Flagged at 0.01 |
| --- | ---: | ---: | ---: | ---: |
| Three far shifts pooled | 516 | 1 | 0, [0, 0.0071] | 0 |
| Near shift 121 to 600 s | 172 | 20 | 4, 0.023 [0.006, 0.058] | 4, 0.023 [0.006, 0.058] |
| Exploratory shift 61 to 600 s | 172 | 20 | 9, 0.052 [0.024, 0.097] | 6, 0.035 [0.013, 0.074] |

What this says:

1. On the negative controls the false-positive rate at 0.05 is 0 of 252 (0 of 516 without the row cap), below the
   nominal 0.05. This is not evidence that the p-value is calibrated: in 515 of the 516 far-shifted pairs, and in all
   252 of the main run, not one buy pair within 60 s was left, so the statistic was 0 and the p-value 1. On these
   accounts the test does not invent co-timing when none is there; how its p-value behaves when chance meetings occur is
   not measured by these controls.
2. Where chance meetings do occur, the test can be too permissive. On the near shift, all four flags of the uncapped run
   are at p = 0.005 or 0.01, so the rate at 0.01 is 4 of 172 (0.023) against a nominal 0.01; the interval
   [0.006, 0.058] still contains 0.01. On the exploratory 61 to 600 s shift the rate at 0.01 is 6 of 172 (0.035),
   and its exact interval [0.013, 0.074] lies above the nominal 0.01. Two of those six had offsets of 61 and 67 s,
   short enough to bring a real pair back within 60 s, so that set is not a clean control either; the other four
   had offsets of 140 to 308 s (the two near-shift sets draw different offsets). The flagged pairs are among the most
   active accounts (thousands of rows; one pair shifted by 270 s still has 43 co-timed outcomes). A hand-built
   negative control in `phi_forensics/tests/test_calibration.py` (`SharedBurst`) shows the mechanism: two
   wallets that buy at independent random seconds of the same five opening minutes of five markets, and once more three
   hours later, are flagged in 20 of 20 pairs at p = 0.005. The null shifts each wallet's buys of an outcome uniformly
   over the span of both wallets' buys of it (at least 20 times the window, 1,200 s), so it ignores that real buying bunches at common moments
   (a market opening, news, the close). Two active wallets in the same rush then beat the null without any link. The
   tool already states this limit ("it does not model a shared public trigger"); this note measures it.
3. Power for the injected pattern: one synchronised buy is almost never enough (5 of 80; its p-value is usually near
   0.1, the chance that two single buys meet within 60 s over a span of 1,200 s); two are found in 96% of pairs, three
   or more in all. Five buys spread over 300 s are found in 11%: the null runs at 60 s only, so a synchronisation looser
   than a minute is mostly invisible to it.

## Limits

- The accounts share a payment route, so real pairs of the cohort are not negative controls and are not used as such.
  The unshifted figures are context.
- A placebo built by shifting time measures the calibration of the test, not its power against real coordination. The
  injected control bounds power for the injected pattern only (copies of one wallet's real buys, 0 to 30 or 300 s later).
- The controls are not independent trials: the same 84 (or 172) pairs appear at every scale, so the intervals are
  conditional on these pairs. One seed per scale.
- A shift can move a buy outside the life of its market, most often at the larger scales. That makes chance meetings
  rarer than in real trading and favours the test.
- The row cap of the main run keeps out the most active accounts, where the near-shift flags were found. The uncapped
  run includes them but takes about 13 minutes.
- The null test runs with its fixed seed 20261102, as `compare_traders` calls it; the p-values are those of that one
  sequence of 199 draws.

## Reproduce

```
python3 -B research_notes/toolkit-validation-20261129/false_positives/verify.py             # about 80 s, exit 1 on any difference
python3 -B research_notes/toolkit-validation-20261129/false_positives/verify.py --uncapped  # about 13 min
python3 -B -m unittest phi_forensics.tests.test_calibration
```

Computed on 2026-11-29 from commit ecbc685 with the working-tree `phi_forensics/calibration.py`.
