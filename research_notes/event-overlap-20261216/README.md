# Historical alerts and the controls available at decision time

**No net edge is validated.** Thirteen of the 14 order-book imbalance decisions also met the historical control rule. In TEST, none of the 45 horizon, delay and cost combinations supports the original minimum of five distinct untreated controls with outcomes already known at decision time.

This is an exploratory sensitivity analysis of two separate, previously examined archives. It preserves the [frozen protocol](../../edge_research/analysis_plan.md), registry and original estimates. The controls in that protocol were descriptive. This follow-up asks a stricter question about real-time use.

## Run offline

Python 3.12, standard library only. Each script reads pinned inputs and prints its results. The tests include both archived panels.

```bash
cd research_notes/event-overlap-20261216
python3 -B replay.py
python3 -B controls.py
python3 -B -m unittest discover -v
```

## Alerts clustered by event

[The 6,645 alerts](../../edge_research/data/historical_alerts.jsonl) include 3,760 discovery and 2,885 validation rows. Event identifiers are disjoint between these sets. An event can contain several classes or opposing outcomes. In 348 of the 949 validation events some alerts win and others lose. Consequently, the equal-event estimate first averages the row-level difference between outcome and alert price within each event. It does not assign a single winner to the event.

The late subset takes the latest implied discovery close, computed as the alert second plus the archived hours before actual close, rounds up to the next second and adds 24 hours. An entire validation event drops out if **any** of its decisions occurred at or before 2 July 2026 06:43:51 UTC. That excludes 2,088 early decisions and 110 later decisions from events already observed. The embargo is a sensitivity choice made after inspecting the archive. The actual label arrival time is unavailable. Neither subset is a new prospective holdout.

| Sample | Alerts / events | Equal alert weights, pp (95% interval) | Equal event weights, pp (95% interval) |
|---|---:|---:|---:|
| Original validation | 2,885 / 949 | −2.65 [−4.65, −0.70] | −1.31 [−3.45, +0.79] |
| After the embargo | 687 / 289 | +0.62 [−4.21, +5.43] | +1.72 [−2.51, +5.96] |

[Replay](replay.py) reproduces the [original pooled figure](../../edge_research/derived/historical_recount.json). Each percentile interval resamples entire events with replacement 10,000 times, seed 20261216. This allows dependence within an event. Shared news across events can still make intervals too narrow. The columns estimate different quantities. A percentage point above a reference price is not a realized trading return.

The earlier protocol identified **C2, dormant reactivation**, for follow-up. It wins 106/190 in the original validation, +3.36 points versus price. In the late subset it wins 26/45, +13.09 points with a 95% interval of [−1.90, +28.32]. Each class occurs at most once per event. Under an independent calibrated Bernoulli model with each alert's own probability, the exact one-sided Poisson-binomial tail for late C2 is 0.02557. [Holm adjustment](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html) over 12 classes on both subsets raises it to 0.58814. The smallest adjusted value is 0.17106 for M2 on 11 late events. No class clears 0.05. These tests are conditional on price calibration and independence between events. Their adjustment covers only this 24-cell exercise, not earlier research choices. C2's 45 late alerts are a different sample from the historical LONELY_THIN cohort.

## Order-book imbalance against untreated controls

[Controls replay](controls.py) reconstructs minute decisions from the frozen receive-time quotes and full books. It checks the original decision count, usable rows, net mean, matched count and matched difference in **all 135 imbalance cells** against [archived results](../../edge_research/derived/results.json). The original ask-to-bid scenarios, three latencies, five horizons, time splits and minimum of five controls are unchanged. Rates are historical assumptions. A quote cannot establish a fill.

| Cells with at least one supported comparison, out of 45 per split | Original | Exclude all treated minutes | Also require exit before decision |
|---|---:|---:|---:|
| TRAIN | 18 | 18 | 9 |
| VALIDATION | 36 | 36 | 15 |
| TEST | 6 | 3 | 0 |

For example, the TEST hour-long position with five seconds of latency under the historical politics scenario had a reported matched difference of zero. One of its five controls was the signal itself and four were later. That comparison becomes unavailable. For a one-hour holding period, same-hour controls cannot have completed a full hour before decision time. Shorter horizons also lack enough eligible controls in TEST. A new protocol would need to define an earlier reference window before examining future outcomes.

These are overlapping sensitivity cells, not 135 separate trades. The TEST split has only two distinct imbalance decisions. Missing comparisons do not represent losses or prove the absence of an effect. No wallet-level insider labels, fill logs or independent order executions exist in these inputs.

## Method references

- MacKinnon, Nielsen and Webb, [Cluster-robust inference](https://doi.org/10.1016/j.jeconom.2022.04.001), on the definition of independent sampling units.
- Bailey et al., [The probability of backtest overfitting](https://doi.org/10.21314/JCF.2016.322), on historical strategy selection.
- Polymarket [fee documentation](https://docs.polymarket.com/trading/fees) for the fee shape. The archived scenarios are not a current fee schedule.
