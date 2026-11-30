# Results of the frozen study of large purchases

Question: on Polymarket, do large purchases that look unusual at the moment they are made (fresh funding on a new
wallet, a dormant wallet reactivated, a bet far out of character, wallets paid by the same plain key, a rare
combination of features) win more often than the price paid implies, and more often than ordinary large purchases at
the same price and horizon?

**Answer: no class was shown to.** None reaches SUPPORTED. Taken one class at a time, the 95 % interval (resampled
events, not corrected for the 63 comparisons of the registry) leaves out an advantage of 5 points for C1, C3, C6, C7, R1
and B2, which is what the label NOT_SUPPORTED_EFFECT_EXCLUDED records. With intervals made simultaneous over the 63
comparisons, 5 points stay excluded for C1, R1 and B2 only, and are not excluded for C3, C6 and C7
([STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md)). An advantage of 5 points is not excluded for C2, M2, B1 and B3 on either
reading; C4, C5, M1 and M3 have too few alert events on the validation events to say anything. The estimates of the
newcomer classes are under their price: a freshly funded new wallet (C1) by 3.7 points, the pre-registered rule of the
Maduro and Iran file (R1) by 6.0 points, whose 95 % interval of the class alone lies below zero (-10.3 to -1.6) and
whose simultaneous interval does not (-13.4 to +1.4). Being under the price is not a test of the plan, which only asks
whether a class beats its price: these are descriptions. A dormant wallet reactivated with fresh money (C2) is 4.6
points above its price, not significant. At the corrected threshold the study had a chance of 2 to 24 % of finding a
true advantage of 5 points for C1, C2, C3, C6, C7 and R1 (T1 alone, so a ceiling for SUPPORTED, which also needs T2;
[STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md)): "not SUPPORTED" is not "no advantage". Every class of the live engine
therefore stays EXPLORATORY.

A class that wins more than its price says nothing about one account, and a class that does not says nothing about one
account either. Nothing here is a finding about any person.

## What was done

- **Plan** written before the analytic table existed (`study/analysis_plan.md`), corrected twice before the freeze after
  independent audits of the code (`study/audit/`), each correction made before any outcome was read and stated in the
  plan. Frozen on 14 November 2026 at 17:12:40 UTC (`study/PROTOCOL.lock`, 38 files, then one export added by
  amendment 001).
- **Population**: 32,552 Yes/No markets in 7,554 events with a scheduled end from January 2025 to October 2026, outside
  the kinds whose outcome is produced in public view. 2,851,593 fills of 1,000 USD or more, read market by market;
  675,747 entries (first large purchase of one wallet on one side), 210,021 of them eligible (price 0.90 or less, before
  the end); 77,191 passed the screen and 57,592 were evaluated with the wallet's history.
- **Funding**: deposits read from the activity listing and, because that listing names only some ways of funding (26 %
  of the wallets whose first trade fell in August 2026 show no deposit row before it, pre-freeze audit; denominator not
  recorded), collateral received on the chain over 18,780 windows,
  with Polymarket's own transfers left out (`study/code/asof.py`, `chain_rows`). 712 entries are fresh by the chain
  alone; of the 1,176 transfers that make them so, 565 come from Relay (bridge solvers and routers), 254 from untagged
  contracts, 156 are wraps paid by a third party, 137 come from other tagged services (exchanges, swap pools), 35 from
  plain keys and 29 from busy keys (`study/audit/chk_fresh_by_chain_20261114.txt`). The payer of each deposit of a thin or dormant fresh wallet was traced
  for 20,070 entries, none of them left incomplete.
- **Unit**: one alert per event, the earliest of the class. VALIDATION = events whose scheduled ends fall from April to
  October 2026 (2,639 events, 1,924 INFO); DISCOVERY = earlier events and the documented cases (4,915 events).
- **Tests**: T1, exact test that the alerted sides win more than their prices say; T2, difference of mean excess with
  the control entries of the same price and horizon strata, events resampled whole. Bonferroni over every comparison of
  the registry.
- **Positive controls** before the freeze (`study/controles/positive_controls.md`): 0 false SUPPORTED in 180 runs with
  nothing planted, 0 when every entry beats its price by 5 points, 0 with outcomes correlated by week. With about 390
  alert events, an excess actually present of 10.7 points was SUPPORTED in 6 runs of 6 and one of 6.7 points (5 planted)
  in 3 of 6, for a class alerted at the entry; with its own alert moment, as C7, 4 of 6 and 2 of 6. With about 124
  events, 10.9 points in 3 of 6. Six runs per cell.
- **Reproduction**: the whole analysis run twice in fresh copies, the six outputs compared identical
  (`study/audit/REPRODUCTION.txt`). `verify.py` recomputes every T1, every T2 difference and every verdict from the
  published tables.

## Verdicts, VALIDATION x INFO

<!-- table:header -->
Comparisons on real data counted in the registry: 63; corrected threshold 0.05 / 63 = 0.00079. Population sizes (eligible entries): validation_info 60,614, validation_public_process 31,291, discovery_info 90,568. M3 was fitted on 30,366 discovery entries.
<!-- /table:header -->

<!-- table:primary -->
| Class | Verdict | Alerted entries | Alert events | Won | Wallets | Excess, points | 95 % interval | T1 p | T2 difference, points | T2 p | Negative control T1 p |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| C1_FRESH_FUNDED_BET | NOT_SUPPORTED_EFFECT_EXCLUDED | 4119 | 360 | 192 | 352 | -3.7 | -8.3 to +0.7 | 0.96 | -5.5 | 0.99 | 0.98 |
| C2_DORMANT_REACTIVATION | NOT_SUPPORTED_UNDERPOWERED | 1105 | 154 | 86 | 154 | +4.6 | -2.1 to +11.5 | 0.10 | +3.6 | 0.16 | 0.69 |
| C3_OUT_OF_CHARACTER | NOT_SUPPORTED_EFFECT_EXCLUDED | 2987 | 406 | 268 | 397 | -1.3 | -5.2 to +2.6 | 0.75 | -3.2 | 0.95 | 0.70 |
| C4_COFUNDED_GROUP | INCONCLUSIVE | 0 | 0 |  | 0 |  |  |  |  |  |  |
| C5_RECURRENT_FUNDER | INCONCLUSIVE | 0 | 0 |  | 0 |  |  |  |  |  |  |
| C6_QUIET_FRESH_LOW | NOT_SUPPORTED_EFFECT_EXCLUDED | 318 | 136 | 32 | 135 | -5.8 | -12.9 to +1.4 | 0.95 | -3.7 | 0.84 | 0.72 |
| C7_HEAVY_NEWCOMER | NOT_SUPPORTED_EFFECT_EXCLUDED | 519 | 95 | 51 | 93 | -6.7 | -15.7 to +1.7 | 0.95 | -8.1 | 0.97 | 0.82 |
| R1_S_FRESH_REPLICATION | NOT_SUPPORTED_EFFECT_EXCLUDED | 3579 | 375 | 198 | 365 | -6.0 | -10.3 to -1.6 | 1.00 | -7.8 | 1.00 | 0.90 |
| M1_RARITY_TOP1 | INCONCLUSIVE | 25 | 18 | 12 | 18 | -2.0 | -22.0 to +16.3 | 0.69 | -5.8 | 0.72 | 0.98 |
| M2_IFOREST_TOP1 | NOT_SUPPORTED_UNDERPOWERED | 269 | 44 | 26 | 44 | +0.6 | -13.2 to +14.4 | 0.54 | -2.2 | 0.62 | 1.00 |
| M3_EDGE_TOP5 | INCONCLUSIVE | 168 | 14 | 11 | 14 | +16.0 | -7.2 to +36.8 | 0.16 | +11.6 | 0.17 | 0.82 |
| B1_BIG | NOT_SUPPORTED_UNDERPOWERED | 2099 | 204 | 146 | 180 | -0.4 | -6.4 to +5.5 | 0.59 | -3.1 | 0.86 |  |
| B2_AFTER_MOVE | NOT_SUPPORTED_EFFECT_EXCLUDED | 5217 | 646 | 407 | 505 | -2.2 | -5.4 to +1.1 | 0.91 | -3.6 | 0.98 |  |
| B3_THIN_NOT_FRESH | NOT_SUPPORTED_UNDERPOWERED | 716 | 156 | 94 | 152 | +1.3 | -5.2 to +7.8 | 0.38 | -0.4 | 0.55 |  |
<!-- /table:primary -->

Excess = share of alerted sides that won minus the mean price paid, in probability points. The 95 % interval resamples
events and belongs to the class alone: it is not corrected for the 63 comparisons. NOT_SUPPORTED_EFFECT_EXCLUDED means
that an advantage of 5 points is outside that interval, the wording fixed by the plan; it is a label of the frozen
output and stays as it is, but over intervals made simultaneous across the 63 comparisons it holds for C1, R1 and B2
only ([STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md)). NOT_SUPPORTED_UNDERPOWERED means it is not outside; INCONCLUSIVE
means fewer than 30 alert events.

How to read it:

- **On these validation events, newness and fresh money were not found to win more than their price.** C1, C6, C7 and
  R1, the classes built on a new wallet that has just received money, are under their price in estimate, and their T2
  differences with ordinary large purchases at the same price and horizon are negative; only R1's interval (of the class
  alone, not corrected) lies entirely below zero, and it does not once simultaneous. At simultaneous coverage the data
  do not rule out 5 points for C6 and C7 (upper ends +6.2 and +8.3). This covers purchases of 1,000 USD or more on INFO
  events whose scheduled ends fall from April to October 2026.
- **C2 is the only one of C1 to C7 and R1 above its price in estimate**, by 4.6 points on 154 events (95 % interval of
  the class alone, -2.1 to +11.5), with p = 0.10 against a threshold of 0.0008. Among the 12 classes that raised alerts,
  a best p of 0.10 does not separate C2 from chance. Retesting it would be a new pre-registered study on a later period,
  with C2 unchanged.
- **M3**, the edge model fitted on discovery outcomes, has 14 alert events: validation entries made before April 2026
  are contemporary with the outcomes it learnt and are left out (pre-freeze leakage audit). Its +16 points, with a 95 %
  interval of -7.2 to +36.8, are too uncertain to read at that size.
- **C4 and C5** (wallets paid by the same plain key) raise no alert on the validation events. In discovery, the only
  C4 alert event is the documented Nobel 2025 case (below), and the only C5 one is a wallet paid 29,987.76 USD in two
  transfers by a key that had paid 150,000 USD to another wallet about 17 days earlier ([FINANCIAL_LINKS.md](FINANCIAL_LINKS.md)).
- **No baseline is significantly above its price**: size alone (B1) and buying after a move (B2) are at or under it in
  estimate (-0.4 and -2.2 points), newness without funding (B3) is 1.3 points above it with p = 0.38; their 95 %
  intervals, each of the class alone, run from -6.4 to +5.5 (B1), -5.4 to +1.1 (B2) and -5.2 to +7.8 (B3).

## Negative control and discovery

<!-- table:other -->
| Class | VALIDATION x PUBLIC_PROCESS: events, excess, p | DISCOVERY x INFO: events, excess, p |
|---|---|---|
| C1_FRESH_FUNDED_BET | 61, -10.8, 0.98 | 887, -3.7, 1.00 |
| C2_DORMANT_REACTIVATION | 36, -2.2, 0.69 | 312, -6.2, 1.00 |
| C3_OUT_OF_CHARACTER | 65, -2.1, 0.70 | 709, +1.1, 0.26 |
| C4_COFUNDED_GROUP | 0 | 1, +50.6, 0.49 |
| C5_RECURRENT_FUNDER | 0 | 1, +10.8, 0.89 |
| C6_QUIET_FRESH_LOW | 25, -3.1, 0.72 | 376, -5.6, 0.99 |
| C7_HEAVY_NEWCOMER | 16, -6.9, 0.82 | 289, -2.6, 0.85 |
| R1_S_FRESH_REPLICATION | 64, -5.7, 0.90 | 877, -5.2, 1.00 |
| M1_RARITY_TOP1 | 4, -35.3, 0.98 | 183, -3.6, 0.87 |
| M2_IFOREST_TOP1 | 4, -50.3, 1.00 | 64, +1.4, 0.46 |
| M3_EDGE_TOP5 | 2, -6.4, 0.82 | 61, +3.1, 0.36 |
<!-- /table:other -->

In the negative-control family (season-long sports, listed prices) every class that raised an alert is under its price
in estimate, on 0 to 65 alert events a class and without an interval in the table above. The discovery set, which holds
the documented cases some thresholds came from and on which M1 to M3 were fitted, does not show the newcomer classes
above their price either, in estimate: the rules did not fail only out of sample.

## Robustness (estimates only, no p-value)

<!-- table:robustness -->
| Variant | C1 | C2 | C3 | R1 |
|---|---:|---:|---:|---:|
| Excess, one alert per event | -3.7 (n 360) | +4.6 (n 154) | -1.3 (n 406) | -6.0 (n 375) |
| Weeks resampled, 95 % interval | -8.7 to +1.8 | -2.1 to +10.9 | -6.1 to +3.4 | -10.7 to -1.5 |
| Any single event left out, range | -4.0 to -3.5 | +4.1 to +5.2 | -1.5 to -1.1 | -6.2 to -5.7 |
| Strictly before the scheduled end | -3.9 (n 351) | +4.2 (n 148) | -1.6 (n 392) | -6.2 (n 364) |
| At least 24 h before the real close | -3.3 (n 335) | +4.8 (n 146) | -1.6 (n 384) | -6.1 (n 350) |
| Entry of 5,000 USD or more | -9.3 (n 105) | -1.1 (n 58) | -0.7 (n 104) | -5.3 (n 96) |
| At the price a follower paid | +2.1 (n 223) | +3.7 (n 115) | -0.3 (n 211) | -1.9 (n 224) |
| First half, second half | -3.9, -3.6 | +1.0, +8.3 | -0.4, -2.2 | -7.4, -4.6 |
| Alert events a week | 3.88 | 1.66 | 4.6 | 4.07 |
| Median hours from alert to real close | 499 | 528 | 529 | 500 |
<!-- /table:robustness -->

R1 stays under its price in every variant (leaving any event out, resampling weeks, alerts strictly before the
scheduled end, at least 24 hours before the real close, large entries only, the follower's price). C1 does too, except
at the price a follower paid five minutes or more later, which describes a later price, not the alerted purchase. C2 stays above its
price in most variants but falls under it on entries of 5,000 USD or more, and its two halves differ widely. That one
line depends on how the plan's sentence is read: the frozen code keeps the entries of 5,000 USD or more on the unrounded
amount and then takes the earliest alert of each event; with the amount to the cent, or with the earliest alert taken
first, C2 is above its price on that line (+0.5 to +7.5 points on 30 to 64 events), and C3 changes sign with the order.
C1 and R1 are under their price under every reading ([STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md), independent
recomputation).

<!-- table:sweep -->
| Cell of C1 | Events | Excess, points | p |
|---|---:|---:|---:|
| price_band_0 | 27 | -2.1 | 0.80 |
| price_band_1 | 29 | +6.5 | 0.24 |
| price_band_2 | 76 | -5.9 | 0.89 |
| price_band_3 | 103 | -4.6 | 0.86 |
| price_band_4 | 125 | -4.3 | 0.92 |
| horizon_0 | 26 | -7.3 | 0.87 |
| horizon_1 | 57 | -2.5 | 0.74 |
| horizon_2 | 121 | -7.8 | 0.98 |
| horizon_3 | 156 | -0.4 | 0.58 |
| first_half | 180 | -3.9 | 0.91 |
| second_half | 180 | -3.6 | 0.89 |

Placebo: 200 random classes of the size of C1 inside its strata, share with p < 0.05: 0.07, median p 0.48.
<!-- /table:sweep -->

## Documented cases (a listing, no test)

`study/code/ana_70_cases.py` lists, for each event of a case already documented in this repository, the classes that
fire and when (its output names wallets and stays on the machine that computed it). Those events are in discovery
because somebody won there. On them the newcomer classes fire, but early and on many wallets: on the Nobel 2025 winner
event the first C1 alert is on 14 August 2025, 1,373 hours before the close, before any of the documented accounts
existed (their profiles were created on 9 and 10 October 2025, `investigations/followup-20261113/sources/data/nobel_accounts.csv`). The documented accounts
themselves are all C1 and all C7, seven of eight R1 (frozen table; their features are in `study/controles/nobel_features.txt`), and the group class C4 fires on them
11.3 hours before the real close, at 0.49, when the second wallet paid by the key 0xe206961002feebd9edb152eed9b630a351874043
enters the same market. A class that fires on a documented case is not evidence that it predicts: these events were
chosen because they ended well for those wallets.

## Deviations and data notes

- **Corrections before the freeze**, all made before any outcome was read and written in the plan with their reason:
  FRESH extended to collateral received on the chain, with Polymarket's own transfers, transfers in the second of a
  trade or redemption, wraps of the wallet's own money and amounts under 1 USD left out; R1 dated by the first inflow of
  collateral as pre-registered (a first version used the first deposit row); every deposit of the 24 hours traced (a
  first version kept three); the day after a scheduled end included only for ends at 00:00 UTC; the 2026 Nobel prize,
  documented nowhere, moved back to validation; M3 learnt only from discovery entries made before April 2026; entries of
  C1 that did not turn heavy taken out of the controls of C7; negative-control entries evaluated only through the 25 %
  hash sample; unknown membership excluded and counted, for the classes concerned only (7 entries; 12 for C7). The audit
  reports are in `study/audit/`; which version of the code produced which data is in `study/code/PROVENANCE.md`.
- **Amendment 001** (after the computation, `resultats_vus: oui`): `ana_98_control_exclusions.py` exports the cells of
  the entries kept out of the controls, so that `verify.py` recomputes the T2 difference of C7 and M3; no test changed.
  Its header gives 17:40 UTC; it was written at 17:21:21 UTC and registered at 17:21:22 UTC (`study/PROTOCOL.lock`),
  eight minutes after the results existed (17:13:25 UTC). Decided by the agent that wrote it, it was **ratified by the
  owner on 14 November 2026**: `study/amendements/001-ratification-2026-11-14.md` records the decision and the times
  with their sources; the amendment itself is not rewritten.
- **pUSD minted to a wallet** with no payer found in its receipt (504 of the 3,672 mints of the 24-hour windows, table
  `mints` of `data/inflows_chain.sqlite` in the study folder, not published) is treated as the wallet's own money, so
  FRESH can be missed there.
- **The funding amounts of the export** (`financial_links.csv`, from the frozen `feat_40`) keep one transfer per wallet,
  key and deposit, the first one met; two wallets received two. The pages give the amounts of every transfer
  (`scripts/links_transfers.py`); the classes do not change. Found by the claims audit after the computation. The links of
  a key that belongs to no documented case are not published until that is reviewed.
- **Amendment 002** (after the computation, `resultats_vus: oui`, decided by Benjamin): `ana_99_links_all_transfers.py`
  reruns the frozen rule of `feat_40` and exports every transfer of each link; 143 of 2,134 links had more than one.
  No frozen file, link, class, test or verdict changes ([FINANCIAL_LINKS.md](FINANCIAL_LINKS.md)). The copy of the lock
  in `study/` is the one of amendment 001: the freeze guard refuses to rewrite it, and the lock after amendment 002 is
  identified in `data/amendment_002_manifest.json`.
- **Amendment 003** (15 November 2026, after the computation, `resultats_vus: oui`, decided by Benjamin):
  `ana_100_links_transfer_logs.py`, added to the freeze before its first run, lists the transfers behind every deposit
  of a link and identifies each one by its own log (transaction hash and log index), read from the receipt of its
  transaction. It closes the two limits that amendment 002 left; no frozen file, link, class, test or verdict changes,
  and the 40 earlier hashes of the freeze are unchanged ([FINANCIAL_LINKS.md](FINANCIAL_LINKS.md),
  `data/amendment_003_manifest.json`).
- **A threshold compares the unrounded amount.** The frozen code computes the amount of a fill as size x price and
  compares it as it is. An order of exactly 5,000.00 USD often computes a few millionths under 5,000: on
  VALIDATION x INFO, 415 eligible entries are 5,000.00 USD to the cent and under the threshold of the robustness line,
  195 are 10,000.00 USD to the cent and are not B1, 1192 are 2,000.00 USD to the cent (`data/recompute_gaps.json`). The
  frozen definitions stand; whether the entry threshold of 1,000 USD behaves the same way in the collection was not
  measured. A future plan has to say at what precision an amount is compared.
- **After the results**: an audit of power, simultaneous intervals, dependence, timing, fees and the prices a follower
  could get ([STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md)), an independent recomputation from the published tables, whose 11 differences are each
  explained from the frozen table (`scripts/reconcile_recompute_gaps.py`), a
  reading of funding links two and three keys up ([FINANCIAL_LINKS.md](FINANCIAL_LINKS.md),
  `data/links_multihop_summary.json`), and the future tests of C2, C4, C5 and M3
  ([FUTURE_HYPOTHESES.md](FUTURE_HYPOTHESES.md)). All exploratory; none changes a verdict, but the simultaneous
  intervals narrow what the label NOT_SUPPORTED_EFFECT_EXCLUDED can be read to say (answer, top of this page).
- **One hop.** A key is linked to a wallet when it paid the deposit, or the money swapped into it in the 10,000 blocks
  before, or a pass-through key behind either. The second network of the Nobel 2025 case, which shares a key two hops
  away, is not seen as a group.
- **Collection accounting** before the corrected code survives only where the logs do (`study/code/PROVENANCE.md`). The
  old log ranges come from one public endpoint; at 16:20 UTC it answered in 6 to 11 s a call.
- **A selection that looks ahead: the volume floors.** A market is in the universe only if its volume reached 10,000 USD
  and its event 50,000 USD, and those volumes come from the catalogue read on 13 and 14 November 2026
  (`study/analysis_plan.md`, Data and Population), after the close: they include trading after the alert, so a market
  that stayed thin after a large purchase is outside. Only markets already resolved when the catalogue was read are
  scored (survivorship, stated in the plan). The direction of this effect on the excess was not measured, so every
  excess, interval and verdict on this page is conditional on that universe. A live alert cannot apply the floors at the
  time of the purchase (`monitoring/phi_engine` applies none): these results describe the population of the study, not
  the set of alerts a live engine raises. The plan of the prospective test of C2 applies no volume floor
  ([PROSPECTIVE_C2_PLAN.md](PROSPECTIVE_C2_PLAN.md)).
- **Outside the study**: markets under 10,000 USD and events under 50,000 USD, purchases split into fills under 1,000
  USD, fees, and everything before 2025.

## Reproduce

```sh
python3 -I research_notes/realtime-intelligence-2026-11-14/verify.py
python3 -I research_notes/realtime-intelligence-2026-11-14/scripts/render_results.py --check
```
