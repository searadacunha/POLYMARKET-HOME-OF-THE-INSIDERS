# Prospective validation of C2 over 104 weeks: plan ready for the freeze

14 November 2026. **Status: draft of a pre-registration. Not frozen, nothing tested, no outcome read to write it.**
It replaces, for C2, the sketch of [FUTURE_HYPOTHESES.md](FUTURE_HYPOTHESES.md). The owner decided the window (104
weeks), the class (C2, unchanged, by hash) and that the selection on volumes read after the close is removed. Freezing
this plan is the owner's act (`gel.py geler` on a new study folder); the frozen study of 14 November 2026 and its
copy under `study/` do not change. Paths without a prefix are relative to this note; `code/` is the code folder of
the new study. The power numbers are written by `scripts/power_c2.py` into `data/power_c2.json`, from
`data/study_export/alerts.jsonl` and `data/audit_after_results.json`, and `verify.py` recomputes them.

## What has to be decided or done before the freeze

Three blanks are left in the plan, marked [BEFORE THE FREEZE]; each is the result of a check that reads no outcome.
The decisions below are the owner's. None of them may be taken after an outcome of the window exists.

1. **The 5-point bar.** The frozen verdict rule needs an observed excess of 5 points or more. Whatever the number of
   events, that happens about one time in two when the true advantage is 5 points: the chance of SUPPORTED is at most
   0.43 at C2's past estimate (+4.65 points) and 0.50 at a true 5 points. The 104 weeks buy power for T1 (0.75 at the
   past estimate), not for the verdict. Kept as decided; the plan fixes the sentence for "T1 under 0.05, not SUPPORTED".
2. **Population A (no floor, written below) or B (floors as of the entry).** Both remove the look-ahead. A is written;
   its risk is dilution by thin markets (if as many alert events again carry no advantage, the power of T1 at the past
   estimate falls to 0.52). A count on the past period with the floors removed, joining no outcome, would replace that
   bound by a measurement before the freeze ([BEFORE THE FREEZE 3]).
3. **Freeze date.** The sources cannot be checked on single markets of Polymarket Protocol V2 before 23 November
   2026. The plan assumes a freeze between 23 and 30 November 2026, after `code/chk_v2_sources.py` passes; otherwise
   the window moves by whole months, and the label cut-off and the analysis date move with it.
4. **Dependence between events**: the test with a standard error clustered by day is printed with the verdict as a
   qualifier, not as a condition of SUPPORTED. With the design effects of the frozen study the unadjusted T1 would
   have a real size of 0.065 to 0.097 instead of 0.05. A window of two years holds two year-ends, and VALIDATION held
   none: 53 of the 466 past C2 alert events (DISCOVERY and VALIDATION) have their scheduled end on 31 December 2025.
   Applied to that calendar, the dependence that reproduces the design effect of VALIDATION (1.60) gives a design
   effect of 2.8 to 3.0; under no advantage, T1 then rejects 16.2 % to 17.2 % of the time, and the verdict
   rule as written (T1 and an observed excess of 5 points; T2 is not simulated and can only lower it) 6.4 % to
   7.2 %. Requiring D1 as well brings that to
   4.9 % to 5.2 %, and costs about 5 points of the chance of SUPPORTED (at a true 5 points, 0.51 without D1 and
   0.46 with it; 0.46 and 0.42 at the past estimate). Simulated outcomes only, the times and prices of the published
   alerts as a template, two models of dependence (`scripts/c2_dependence_stress.py`, `data/c2_dependence_stress.json`,
   written by an independent auditor on 15 November 2026). Recommended, for the owner to decide: D1 a condition of
   SUPPORTED. Without it, nothing in the plan limits the rate of a false SUPPORTED when events depend on one another:
   the controls measure that rate and the verdict prints it, and the sentence "T1 is under 0.05" is then made with a
   test whose real size can reach 17 %.
5. **The venue's new contracts**: `chainfund.INFRA` is frozen by hash and does not hold the AutoRedeemer of Protocol
   V2; the plan adds a dated list (`data/infra_additions.json`), empty if the check finds no such payer.
6. **Eight scripts and the positive controls are still to be written** (listed under Data and Positive controls), and
   the daily snapshot of open events has to start before the freeze. Nothing of that exists yet.
7. **Two long-running tasks** (a daily snapshot, a monthly raw collection) would run on one machine for 104 weeks, and
   the head of their hash chains would be published weekly in this repository.
8. Label cut-off 31 days after the last scheduled end of the window (31 December 2028 with the dates below), single
   analysis after it (from 1 January 2029). Both move with the window.
9. **Two readings made after the purchase stay in the plan as written**, both taken from the frozen study: the tags of
   an event are those of the final listing, and an entry made after the real close of its market is kept (the frozen
   table held none). The plan counts both and reports the primary comparison without them (Robustness variants);
   whether they stay in the primary population is the owner's decision, before the freeze.

# Analysis plan, written before the window opens and before any rate is computed

Question: on Polymarket, over the two years that follow this plan, does the first large purchase made in an event by a
dormant wallet that has just received money (class C2, DORMANT_REACTIVATION, exactly as defined by the frozen code of
the study of 14 November 2026) win more often than the price paid implies?

The plan tries to destroy that hypothesis, not to confirm it. It is fixed here, before any outcome of the window
exists; any later change is an amendment (amendements/NNN-*.md) and is listed at the end of results.md as a deviation.

Why this study. The frozen study found no class above its price. C2 had the smallest p of the 12 classes that raised alerts: +4.6 points
on 154 alert events, T1 p = 0.10, T2 p = 0.16, verdict NOT_SUPPORTED_UNDERPOWERED (RESULTS.md, table of verdicts).
Among 12 classes a best p of 0.10 does not separate C2 from chance, so that number is a reason to test C2 once on new
events, not a result. The same data cannot be used again. This plan replaces, for C2, the draft of FUTURE_HYPOTHESES.md; C4, C5
and M3 are not part of it.

What does not change, by decision of the owner: the definition and every threshold of C2 (frozen code, by hash), the
tests T1 and T2, the 5-point rule of the verdict, the window of 104 weeks.
What changes, by decision of the owner: the frozen study admitted a market when its volume reached 10,000 USD and its
event 50,000 USD, volumes read after the close (study/code/feat_10_universe.py line 21 and 62,
study/code/col_05_catalogue.py line 15), which include trading after the alert (STATISTICAL_AUDIT.md, "A selection
that looks ahead"). That selection is eliminated here.

## Data

- Sources: the public sources of the frozen pipeline and no other. Gamma event listings (catalogue), data API
  `v2/trades` by market with the size filter of 1,000 USD (fills), data API `v2/activity` with deposits (wallet
  histories), Polygon logs and receipts (money received on the chain, payers), Blockscout public name tags.
- Code reused byte for byte from the frozen study, checked by sha256 against its lock after amendment 002 (lock sha256
  6149a578934fbb84072cbd1b349848ed048e27f86a17aa97caa96de5ef56ed3b, data/amendment_002_manifest.json; the hashes of
  these files are the same in study/PROTOCOL.lock):
    code/asof.py            45ba24c9eeb21c28c5db2f9e57ecc37a6e2ce25ec08c04b23110b60695793ff0   DORMANT, FRESH, C2
    code/stats.py           e3cc201f8ddd36f8f159ae0666dbc97d36536b5c8d1c541ed2d1f7ff872e2489   T1, T2, strata, intervals
    code/tests_lib.py       1cf3df07a144f95d5e515b72056d94f8cf56192d0842af6abea6e36e8ad605a7   alerts, controls, verdict
    code/feat_20_entries.py c7e4be2ae260e418c4ae9e99235b5b21f2b5d9cae20caf5c8df4baaa2e5895ef   entries, eligibility, screen
    code/feat_30_wallet.py  f481aa89d183a3cc5fa343b9b56516b869268701b4201a93518893e91e219998   wallet features
    code/feat_40_groups.py  312ddf63c7c03d913c863d5100f5bb656cffe89e46cf8dc0c975e5d461401ccf   needed by ana_00 only
    code/ana_00_freeze.py   853e2442e7cde1eeaef7170f65ebb48e359a3355b47aa5734afd0ebf01e7b2aa   the analytic table
    code/col_20_fills.py    f17627efc932a175e885d47b60283964b251c182bdcd5405a9a28ab2295d0a82
    code/col_30_activity.py aa4c7acf3a33cbfdf2e7cce0456f7f4d113752559152b0ed46aa16dd19a0e585
    code/col_31_asof.py     b7dd4c0abb4fce9d2ed95145d287e9bed0ada3a57fafac9d9b7ed92cf57f41ba
    code/col_40_funding.py  adaeb1368d7c8b73929085881a0698d86e837c8dedb4dcd7f55150bd11988cb4
    code/col_41_inflows.py  187f6eb42d8e4c92d8ae3fc1b4d1cbcc67cc649a9a193c6e76a62b180fb58b08
    code/chainfund.py       796580b43c687bd94116c88124329a8063bbd611216e8a631d4ffa2bedd7e46a
    code/models.py          52b2557cf0ddabdb53e25400c9475b45c6a9b99f4e7b881b7e419862265f0736   imported by tests_lib
    code/net.py             76cae58a7dff0404273cc05dd4e7199cd9a249b160c9806dba58ec60effe44da
    code/registre.py        7cf1c70ef1f1ce14dda90be8c00329069432a8e5ce473652d0b33b06601c27a3
    code/feat_10_universe.py 1581e6e4fc71f451467a874fd628a0e2bd92fd696f92f725fbf536af25c26044  imported for its two tag
                            lists and its date parser only; its dates, split and volume floor are not used
  The first step of the analysis recomputes these hashes and stops on any difference.
- Code that cannot be reused, and why: `feat_10_universe.py` fixes the old dates, the old split and the market floor,
  and reads `clobTokenIds` only; `col_05_catalogue.py` asks the listing for events of 50,000 USD or more and reads a
  file of the previous study; `ana_50_tests.py` runs 14 classes and the edge model; `ana_90_verdict.py` divides 0.05
  by the number of comparisons of the registry; `ctrl_10_positive_controls.py` tests the threshold 0.05 / 63.
- New code, written and tested before the freeze, frozen with this plan:
    code/col_06_snapshots.py        once a day: the listing of OPEN events, with no volume condition; slim records (event
                                    id, slug, tags, volume; per market: condition id, outcomes, clobTokenIds,
                                    positionIds, version, endDate, startDate, createdAt, negRisk, volumeNum); no price
                                    and no outcome field; one file a day, each carrying the sha256 of the previous one
    code/col_07_catalogue_all.py    after the window: every event, closed and open, with no volume condition
    code/feat_11_universe_nofloor.py the universe rule below; writes the markets, one set (TEST) and, apart, the
                                    labels, in the formats feat_10 wrote
    code/ana_51_c2_tests.py         keeps the rows made after the freeze (alerts and controls alike, the others
                                    counted), then the declared tests of C2, once, with tests_lib and stats
    code/ana_91_c2_verdict.py       the verdict, by tests_lib.verdict called with 0.05
    code/ana_60_sensitivity.py      the descriptive variants (no p-value)
    code/ctrl_20_c2_controls.py     the positive controls
    code/chk_v2_sources.py          the check of the sources on Protocol V2 markets
- Collection during the window. Raw data only: the daily snapshots, and once a month the fills and chain reads of the
  markets closed in the month (the collectors are resumable; the final run completes what is missing).
- Wallet histories (`col_30`, `col_31`) are read by the final run only, after the label cut-off, as in the frozen
  study, where every read came after every entry. The frozen `col_30` reads a wallet once (it skips a wallet already
  stored with status `ok`), and the frozen `feat_30` takes a first page with `has_more` = 0 as the whole history
  (`view_ok = not has_more or t <= last_ts`): a history read in a monthly run would be used, short of its later rows,
  for a later entry of the same wallet. A sale made before that entry would be missing, and the wallet could be read
  as dormant: a false C2 (found by an independent audit on 15 November 2026 on synthetic rows). `ana_00_freeze.py`
  is reused unchanged, so the check is new code: `ana_51_c2_tests.py` first verifies that the history of every
  eligible entry was fetched (column `fetched` of the tables `activity` of `col_30` and `asof` of `col_31`) after the
  entry plus `asof.WATCH_S`; an entry whose history fails that is counted and left out.
  Reason: the route of the fills may change (the trade and order listings change their filters on 14 December 2026,
  SOURCES_AND_TOOLS.md, "Dates to watch") and may not serve 2027 markets in 2029. Collecting is not looking: no script
  that joins an alert with a resolution, or with a price after the entry, runs before the analysis date.
- A source that changes or disappears: a replacement collector is declared by an amendment with `resultats_vus: non`,
  before any label is joined, with an equivalence check on markets read by both the old and the new collector. An
  error is never an empty result, as in the frozen collectors.
- Collection accounting, reported in results: requested / answered / errored / rate-limited per run and per source;
  days without a snapshot; markets by protocol version.
- Known source traps: those of the frozen plan (study/analysis_plan.md, "Known source traps"), and four new ones
  tied to Polymarket Protocol V2, on which new single markets start trading from 23 November 2026, by phases
  (SYSTEM_AUDIT.md, "Contracts"). Checked by `code/chk_v2_sources.py` on real V2 single markets, before the freeze:
    1. a V2 market lists its two outcome ids in `positionIds` and may have a null `clobTokenIds`; read with the old
       rule it would be counted "not Yes/No" and dropped without an error;
    2. `v2/trades?condition=` serves the fills of a V2 market with the size filter and with those two ids
       (col_20 raises otherwise, so a failure is loud);
    3. `v2/activity` lists a wallet's trades on V2 markets (if it did not, wallets active there would look dormant);
    4. money sent to a wallet by a V2 contract (a redemption) is not counted as funding: the list of Polymarket's own
       contracts of `chainfund.py` holds ExchangeV3, PositionManager and Router and not the AutoRedeemer of the
       official contracts page (from the repository root:
       research_notes/github-tooling-audit-2026-11-06/audit_notes/polymarket_data.md, "Contracts page").
  Result of the four checks: [BEFORE THE FREEZE 1]. Combinatorial positions of V2 are not a side of one market and are
  outside, counted.
- Polymarket's own contracts, for FRESH: `chainfund.INFRA` by hash, every address whose public name tag names
  Polymarket (frozen rule), and the addresses of `data/infra_additions.json`: contracts of the official contracts
  page that are not in `chainfund.INFRA`, with the date the page was read. Content: [BEFORE THE FREEZE 2] (empty if
  check 4 finds no such payer). A contract deployed during the window is added from the same page as read at the
  analysis, by an amendment with `resultats_vus: non`, before the labels are joined. This is a list of the venue's
  contracts, not a threshold of C2.
- The live engine (`monitoring/phi_engine`) is a witness, not the source of the test. The alerts tested are rebuilt
  after the window by the frozen code from public data. Reasons: the engine's code will be corrected during 104
  weeks; it sees only what one machine caught; an entry whose history the data API does not show within about an
  hour is given up (monitoring/phi_engine/README.md); and it differs from the frozen rules on four points: the day
  after the scheduled end is always included, it reads the newest 1,000 rows of a wallet, it takes any market with two
  outcome ids, and "first fill" means first in its own store. What it gives: proof that alerts of this kind existed
  before the outcomes. Its file `<db>.alerts.jsonl`, where each line carries the hash of the previous one, is kept;
  once a week the number of lines and the hash of the last line (no address) are published in the repository, so
  that the dates do not rest on this machine alone. Before the labels are joined, the rebuilt C2 alerts are matched
  to that file by wallet, market and side: witnessed before the real close, rebuilt and not logged, logged and not
  rebuilt are counted.
- The analytic table is written once by `code/ana_00_freeze.py`. It cannot exist at the freeze: its sha256 is added
  to PROTOCOL.lock the day it is written, before `ana_51_c2_tests.py` runs. `ana_00_freeze.py` asks for the funding
  rows of every fresh entry of a thin or dormant wallet, so `col_40_funding.py` and `feat_40_groups.py` run too; the
  classes C4 and C5 are then flagged in the table and are not tested.

## Unit of analysis and effective n

- Entry: the first BUY fill of 1,000 USD or more of one wallet on one side (Yes or No) of one market, over the whole
  history of the market (frozen `feat_20_entries.py`).
- Alert: an eligible entry that is C2. Price of the alert: the price paid in that fill.
- Unit of every test: one alert per event, the earliest C2 alert of the event among the entries made after the freeze.
- Clusters: the event (collapsed into one alert). Between events a dependence remains: events that end the same day
  often turn on the same news. In the frozen study the design effect of C2 was 1.18 with alerts grouped by day of real
  close and 1.60 by day of scheduled end, on 86 and 70 days (STATISTICAL_AUDIT.md, table of dependence;
  data/audit_after_results.json). If those values held, the real size of T1 at 0.05 would be 0.065 to 0.097
  (`data/power_c2.json`). T1 ignores that dependence; the plan therefore always reports, next to it, the same comparison
  with a standard error clustered by day (Tests) and the interval with calendar weeks resampled.
- Every n is reported with its number of events and of distinct wallets.

## Population

Rule: no volume, no price and no outcome observed after the purchase decides whether a market, an event or an entry
is eligible. Two fields are still read after the purchase, and are named as such where they are used: the tags of the
event (final listing), and the `endDate` of a market that no snapshot listed while it was open.

- Window: markets whose scheduled end, as first seen, falls from 1 December 2026 00:00:00 UTC to 30 November 2028
  23:59:59 UTC (731 days, 104.4 weeks). These dates stand only if the freeze is made by 30 November 2026; if not,
  both move by whole months before the freeze, and the label cut-off (Labels) and the analysis date (Splits), which
  are counted from the end of the window, move by as much.
- Scheduled end as first seen: the `endDate` of the first daily snapshot that lists the market. It never changes
  afterwards, whatever the venue does to the field. A market never listed in a snapshot while open (created and
  closed between two snapshots, or during days without a snapshot) takes the `endDate` of the final listing and is
  counted. Reason: an end date can be moved when an event is postponed, and the window, the eligibility of an entry
  and the horizon all depend on it. How often the venue edits it is not known; the snapshots will tell.
- Events: none of the tags `games`, `esports`, `crypto-prices`, `hit-price`, `up-or-down`, `multi-strikes`, `weather`,
  `tweets-markets`, `mention-markets` (the list of the frozen `feat_10_universe.py`, imported). Tags are those of
  the final listing, as in the frozen study, because the tags of a new event can be incomplete on its first day.
  That reading comes after the purchase. The plan assumes that a tag edit does not depend on the outcome; it has no
  evidence for it, so the events whose family differs between first seen and final are counted, and the primary
  comparison is also reported with the tags as first seen (Robustness variants).
- Families, from the frozen tag lists: INFO (primary) and PUBLIC_PROCESS (negative control: season-long sports,
  listed prices, public counters). A tag absent from the lists leaves the event in INFO, as the frozen code does;
  INFO alert events that bear a tag absent from the frozen catalogue are counted.
- Markets: outcomes exactly Yes/No, two outcome ids (`clobTokenIds`, or `positionIds` when `version` is `v2`), a
  condition id, a scheduled end in the window. NO volume condition, on the market or on the event.
- Eligible entry: made strictly after the freeze timestamp (`gele_le_utc` of PROTOCOL.lock), at a price of 0.90 or
  less, before the scheduled end, or before the end of the day it names when it falls at 00:00 UTC (frozen rule).
  Entries made at or before the freeze are counted and left out: a wallet whose first large purchase of a side came
  before the freeze has no eligible entry on that side.
- Screen and reading of wallet histories: frozen (`feat_20_entries.py`, `col_30`, `col_31`): every screened wallet of
  INFO, and 25 % by hash of the wallets seen only in PUBLIC_PROCESS. The screen sees the fills of the markets of the
  window only, so it lets through more wallets than needed; the class is decided by the wallet's own history. A
  dormant wallet outside the screen is a control, as in the frozen study (stated limit).
- Options that were compared, and why this one. (A) no floor: chosen. It needs no new threshold, it is what a live
  alert can apply, and it contains the population of the frozen study. Its risk: purchases on thin markets may carry
  no advantage and dilute the class (bounded under Power). (B) floors as of the entry, 10,000 USD for the market and
  50,000 USD for the event in the latest snapshot taken at or before the entry: free of look-ahead and the closest to
  the frozen population (it lies inside it), but it needs the daily snapshot of every day, leaves out the first large
  buyers of every market and has a lower, unknown rate: reported as a descriptive variant. (C) what the live engine
  evaluated: not a population, for the reasons given under Data: reported as the descriptive variant "witnessed".
  The frozen floors themselves, read after the close, are reported as a descriptive variant because they are the
  only line directly comparable with the +4.6 points of the frozen study; they look ahead and decide nothing.
- Cost. In the frozen catalogue, 76,085 of the 124,124 markets of the non-excluded events of 50,000 USD or more
  were Yes/No markets under the market floor (study/derived/universe_counts.json: the floor is applied before the
  period, so their number inside a period is not known), and events under 50,000 USD were never listed. The fills of the 32,552 frozen
  markets took about one hour at 9 requests a second (SOURCES_AND_TOOLS.md). A market under 10,000 USD holds at most
  a few fills of 1,000 USD, that is one request. The size of the no-floor universe: [BEFORE THE FREEZE 3], measured
  by one run of `col_07_catalogue_all.py` and of the entry and class code on the PAST period with the floors removed,
  counting markets, entries and C2 alert events a week and their price bands. That run joins no outcome.
- Survivorship: only markets resolved 1/0 or 0/1 can be scored (Labels). No event is removed, moved or set apart
  because it is documented, in this repository or elsewhere, during the window.
- Outside: purchases split into fills under 1,000 USD, combinatorial positions, markets that are not Yes/No.

## Labels

- Label of an alert: win = 1 when the market resolved to the side bought (Gamma `outcomePrices` 1/0 or 0/1), else 0,
  with a closing time at or before the label cut-off: 31 days after the last scheduled end of the window, that is
  31 December 2028 23:59:59 UTC with the dates above. The frozen
  catalogue, read about two weeks after its last end, left 146 of 32,698 markets unscored
  (study/derived/universe_counts.json).
- Reference price: the price paid by the alerted wallet in the fill that makes the alert. Never a chart price.
- Excess of an alert: win minus reference price, in probability points.
- Resolved early: kept; the window is by scheduled end. A market whose real close is at or before the freeze is
  outside, and counted: its outcome existed when the plan was frozen (FUTURE_HYPOTHESES.md). Entries made after the
  real close of their market are kept and counted, as in the frozen study (the close is known only afterwards, and
  the frozen table held no such entry: `rows_entered_after_real_close` = 0, study/derived/table_counts.json); the
  primary comparison is also reported without them (Robustness variants).
- Postponed: the market stays in the window by its first-seen end; it is scored if it resolves by the cut-off;
  entries after the first-seen end are not eligible.
- Unresolved at the cut-off, resolved otherwise (50/50, void), or absent from the final listing after having been
  seen open: counted by reason and by family, never scored. If they exceed 1 % of the markets of the window, the
  entry and class code is also run on them and their C2 alert events are counted as losses in a descriptive
  pessimistic bound. If fewer than 95 % of the markets of the window are scored, the verdict is INCONCLUSIVE_COVERAGE.
- The labels are written apart by `feat_11_universe_nofloor.py`, read by no feature code, and joined last by
  `ana_00_freeze.py`.
- Missing histories or chain reads: complete-case, excluded and counted; an entry whose C2 membership is unknown is
  neither an alert nor a control (frozen rule).

## Features and point-in-time rule

- C2 = DORMANT and FRESH, computed by the frozen `asof.py` through the frozen `feat_30_wallet.py` and
  `ana_00_freeze.py`. DORMANT: at least one earlier trade on another market, the latest of them 60 days or more
  before the entry. FRESH: a deposit row, or a collateral transfer of 1 USD or more received on the chain from an
  address that is not one of Polymarket's contracts, in the 24 hours before the entry, with the exclusions of the
  frozen plan (study/analysis_plan.md, "FRESH in detail"). Nothing of this is restated as a new rule: the hash decides.
- Every quantity attached to an entry uses fills and wallet rows dated strictly before it, and the entry fill itself.
- Read after the fact, and why it cannot carry the outcome: the tags of the event (final listing); public name tags
  of addresses (they can only remove a FRESH); the list of the venue's contracts.
- The class has no fitted parameter: nothing is learnt from the outcomes of the frozen study except the choice of C2.

## Splits

- EXPLORATION: everything published on 14 November 2026 (the frozen study, both of its sets, and its audits).
- TEST: the window above. Read once, by the frozen code, at the analysis.
- Single analysis: on the first complete collection made after the label cut-off (from 1 January 2029 with the
  dates above). No interim look. Before it, only
  counts that join no resolution and no price after the entry may be computed (collection accounting, numbers of
  markets, entries and alerts); any tally of how live alerts ended is a test, goes to the registry, and is a deviation.
- Entities: a wallet of the frozen study can appear again; an event with markets ending before and inside the window
  counts here for its markets of the window only.

## Tests

- PRIMARY, one: T1 for C2 on TEST x INFO, one alert per event: exact one-sided test that the alerted sides win more
  often than their prices say (`stats.t1`, sum of independent Bernoulli with the alert prices), at 0.05.
  One class and one primary test, declared here: no correction for multiplicity applies to it.
- SECONDARY, each at 0.05 on its own, none of them able to replace the primary:
    T2 for C2 on TEST x INFO (`tests_lib.t2_adaptive`, seed 20261114): difference of mean excess between the alerts
      and the control entries (eligible entries of TEST x INFO that are not C2 alerts, one mean per event and
      stratum), inside the frozen strata of price (cuts 0.10, 0.25, 0.50, 0.75) and of hours to the scheduled end as
      first seen (cuts 24, 168, 720), events resampled whole; draws 2,000, then 20,000, 100,000, 500,000 by the
      frozen rule. Strata without a control are left out and counted.
    T1 for C2 on TEST x PUBLIC_PROCESS: the negative control.
    D1, dependence: one-sided normal test of the mean excess on TEST x INFO with the standard error clustered by UTC
      day of the first-seen scheduled end (the formula of scripts/audit_after_results.py, `cluster_se`).
- Declared comparisons on real data: 4, plus one registry line for the descriptive variants (no p-value). Every
  computed test goes into registre/tests.jsonl. The primary threshold is 0.05 by declaration; if the registry holds
  any other comparison on the holdout computed before the verdict, results.md lists it as a deviation and gives, next
  to the declared reading, the reading at 0.05 divided by the registry count.
- Interval reported for the primary: the 95 % interval of the mean excess with events resampled
  (`stats.boot_excess`, 5,000 draws, seed 20261114), two-sided, for C2 alone, uncorrected; the test decides, the
  interval describes. Every other interval is secondary, 95 % for its own quantity, uncorrected, and labelled so.
- A p with 0 hits is reported as a bound (p < 3/draws), never as an estimate.

Power, computed before the freeze from published tables only (`scripts/power_c2.py`, `data/power_c2.json`). C2 gave 154 alert events
over the 30.6 weeks of scheduled ends of VALIDATION, 5.04 a week (STATISTICAL_AUDIT.md, last table). With ends spread
evenly, 7.86 % of those alerts would have been made before a freeze placed at the start of 104 weeks; an event can
still give a later alert, so this loss is an upper estimate. With the past calendar instead (the 22 months of past C2
alerts as a template of the window, a freeze on 30 November 2026), 11.6 % of the events would be lost, since many
alerts come months before a year-end deadline, but the template holds more events: 487 remain, against 483 in the
central line (`scripts/c2_window_template.py`, `data/c2_window_template.json`, times only). Advantage = true excess,
in points.

| Scenario, 104 weeks | Alert events | +3 | +4.6 (past estimate) | +5 | +6.5 | +8 |
|---|---:|---:|---:|---:|---:|---:|
| T1, published assumption (no alert lost), normal approximation | 524 | 0.49 | 0.81 | 0.86 | 0.97 | 1.00 |
| T1, exact test: rate of VALIDATION minus 7.86 % (central) | 483 | 0.43 | 0.75 | 0.81 | 0.95 | 0.99 |
| T1, exact test: rate 25 % lower | 362 | 0.34 | 0.63 | 0.69 | 0.88 | 0.97 |
| T1, exact test: rate 25 % higher | 603 | 0.51 | 0.84 | 0.88 | 0.98 | 1.00 |
| T1, exact test: central, plus a third as many alert events with no advantage | 644 | 0.38 | 0.67 | 0.73 | 0.90 | 0.98 |
| T1, exact test: central, plus as many alert events again with no advantage | 966 | 0.29 | 0.52 | 0.57 | 0.77 | 0.90 |
| T1, exact test: central, every price at 0.50 (largest variance) | 483 | 0.34 | 0.62 | 0.68 | 0.87 | 0.96 |
| SUPPORTED, upper bound: central | 483 | 0.15 | 0.43 | 0.50 | 0.78 | 0.94 |
| SUPPORTED, upper bound: central, plus a third as many with no advantage | 644 | 0.05 | 0.19 | 0.24 | 0.49 | 0.74 |
| SUPPORTED, upper bound: central, plus as many again with no advantage | 966 | 0.01 | 0.03 | 0.03 | 0.10 | 0.24 |

- The published 0.81 (FUTURE_HYPOTHESES.md) is the first line at C2's own past estimate, +4.65 points: the power of
  T1 alone, by a normal approximation, with no alert lost and independent events. It is reproduced (0.807).
- The verdict SUPPORTED also needs an OBSERVED excess of 5 points or more. Whatever the sample, that happens about
  one time in two when the true advantage is 5 points, and less often under it. The "upper bound" lines give the
  chance that T1 is under 0.05 and the observed excess is 5 points or more; T2 can only lower it.
- C2 was the best of the 12 classes that raised alerts, so its past estimate is more likely too high than too low.
- What removing the floors does to the rate and to the prices is not known. Events of the frozen population stay
  in, so the rate should not fall for that reason; the alerts added on thin markets may carry no advantage, which is
  what the two dilution lines bound. The largest variance any mix of prices can give is the 0.50 line.
- With the dependence of the frozen study (design effects 1.18 and 1.60), a test adjusted for it would have a power
  of 0.72 and 0.60 at the past estimate, 0.77 and 0.66 at 5 points (central scenario, normal approximation).
- The negative control is weak: 36 alert events in VALIDATION (RESULTS.md), about 122 over 104 weeks; its T1 detects
  9.8 points at 80 % power.

## Positive controls (before freezing)

- `code/ctrl_20_c2_controls.py`: the whole chain, from a table to the verdict (`ana_51`, `ana_91`), on synthetic
  tables of the shape of the analytic table and of the size of the holdout: about 6,545 INFO events (1,924 in the
  30.6 weeks of VALIDATION, study/derived/universe_counts.json) and 362, 483 or 603 C2 alert events (`data/power_c2.json`),
  entries of one market side sharing one outcome:
    nothing planted                          200 seeds at 483 alert events, 50 at 362 and at 603
    3, 5 and 8 points planted on C2          50 seeds each at 483, 20 at 362 and at 603
    every entry 5 points above its price     60 seeds: T1 must fire, the verdict must not
    outcomes correlated by week              100 seeds, nothing planted: the rate of T1 and of SUPPORTED is reported
    half of the alerts with no advantage     20 seeds at 5 and at 8 points
    negative-control family                  about 122 alert events: nothing planted, and a class that wins in both
                                             families (NOT_SPECIFIC must appear)
- Fixtures for the new code, each with its expected count: a market under the old floors (kept); a V2 market with a
  null `clobTokenIds` (kept); an `endDate` edited after the first snapshot (the first one stands); a market resolved
  50/50 and one unresolved at the cut-off (counted, not scored); an entry made before the freeze (left out, counted);
  a wallet whose first large purchase of a side predates the freeze (no eligible entry on that side); a market never
  snapshotted while open (final `endDate`, counted); a market closed before the freeze with a scheduled end in the
  window (outside, counted); a broken link in the chain of snapshots (refused).
- The self-tests of the reused files (`asof.py`, `stats.py`) pass in the new folder, and `chk_v2_sources.py` passes.
- Freezing is allowed only if: with nothing planted at 483 alert events, T1 is under 0.05 in 3 to 17 runs of 200 and
  SUPPORTED appears in at most 3; the population 5 points above its price gives at most 7 SUPPORTED of 60; every
  fixture passes; and the power table of the controls is written (`controles/c2_controls.md`), with the rate
  measured under outcomes correlated by week, which is repeated next to the verdict. These ranges are those a correct
  chain leaves about 1 time in 100 on each side (binomial; exact size of T1 0.041 and chance of T1 with 5 observed
  points 0.0045 at 483 alert events with nothing planted, `data/power_c2.json`; T2 at 0.05 for the shifted population).

## Robustness variants (fixed now, reported, never used to pick)

Each gives an estimate, its n and a 95 % interval; none gives a p-value; all are labelled DESCRIPTIVE in results.md.

- Floors as of the entry (option B above); entries with no earlier snapshot of their market are outside it, counted.
- The frozen floors, read after the close (market 10,000 USD, event 50,000 USD), and its complement, the markets
  under them. This variant looks ahead. It is the line comparable with the frozen study.
- Witnessed: alerts also present in the engine's chained file before the real close.
- Without the markets never snapshotted while open; and with the `endDate` of the final listing instead of the
  first-seen one.
- With the tags of the first snapshot that lists the event instead of those of the final listing (an event never
  snapshotted while open keeps its final tags and is counted).
- Without the entries made after the real close of their market.
- The variants of the frozen `tests_lib.robustness`, unchanged: calendar weeks resampled; any single event removed;
  alerts strictly before the scheduled end; alerts at least 6 and 24 hours before the real close; the price a
  follower paid five minutes or more later; entry fills of 2,000 and of 5,000 USD or more; coarse category; halves of
  the period; alert events a week.
- By protocol version of the market (v1, v2).
- After the taker fee of the schedule in force at the analysis, by category of the market.
- The pessimistic bound of Labels, when it applies.
- FRESH with `chainfund.INFRA` alone, without `data/infra_additions.json`, if that file is not empty.

## Verdict

Computed by `code/ana_91_c2_verdict.py`, which calls the frozen `tests_lib.verdict` with a threshold of 0.05 and the
p of the negative control. Wording fixed now:

- INCONCLUSIVE_COVERAGE (decided before the labels are joined to the alerts): fewer than 95 % of the markets of the
  window scored, or a collection step left with errors.
- INCONCLUSIVE: fewer than 30 alert events on TEST x INFO.
- SUPPORTED: at least 30 alert events, T1 under 0.05, T2 under 0.05, and an observed excess of 5 points or more.
  It reads: over this window, the first C2 purchase of each event won more often than its price implied, by 5 points
  or more before fees, and more often than ordinary large purchases at the same price and horizon.
- NOT_SPECIFIC: the conditions of SUPPORTED hold and T1 on PUBLIC_PROCESS is also under 0.05: the class wins where
  nobody can hold the outcome in advance, so it is not detecting anything about information.
- NOT_SUPPORTED_EFFECT_EXCLUDED: not supported, and the upper end of the 95 % interval of the excess is under 5
  points: an advantage of 5 points is ruled out for C2 on this window.
- NOT_SUPPORTED_UNDERPOWERED: not supported, and that interval still contains 5 points. Two fixed sentences go with
  this label, because the frozen function gives it in both cases: "T1 is under 0.05: C2 was above its price over the
  window, without [T2 under 0.05 / an excess of 5 points]: not supported" or "C2 was not shown above its price; an
  advantage of 5 points is not ruled out".
- Qualifier, always printed with the verdict: "holds with events grouped by day of scheduled end: yes / no" (D1 under
  0.05 or not), and the rate of false SUPPORTED measured by the controls under outcomes correlated by week. A
  SUPPORTED with "no" is reported in those words everywhere it is cited.

What the verdict will not cover: identity, intent or private information of anybody; fees (the taker fee cost 0.20
to 0.44 points on average in the frozen study, STATISTICAL_AUDIT.md) and the price a follower could get after the
alert; purchases split under 1,000 USD; any other class; any period after the window.

What would not be evidence: a descriptive variant (floors as of the entry, the frozen floors, the witnessed subset,
a category, a half, a protocol version, a size of entry); a T1 under 0.05 without the verdict; anything computed on
entries made before the freeze; any reading made before the analysis date; C2 firing on a case that somebody
documents afterwards; a threshold or a population changed after the results.

What a positive result would mean, and would not. SUPPORTED at 0.05 on one holdout is a first replication of one
class of trades: it leaves one chance in twenty of a false positive if events are independent, and more if they are
not. It would say that, with every event counted once, the first C2 purchase of an event won more often than its
price implied over these two years, before fees: one share bought at each alert price would have paid. Each event
weighs the same whatever was spent on it, so it is neither the profit of the wallets that bought nor that of a
strategy staking the same amount each time. It would not say
that any wallet belongs to anybody, that any trader knew anything, that a deposit or a funding link identifies a
person, that an alerted purchase can be followed at that price, or that the advantage will last. A negative result
would not say that no account ever traded on private information.

## What this plan must not do

- No threshold, window, label or population chosen after looking at the TEST window.
- No removal of observations after seeing their outcome.
- No new test promoted to "primary" after results; no variant promoted to a verdict.
- No change of C2: its code is taken by hash.
- No outcome joined to an alert before the single analysis.

## Amendments

None at freeze. Later changes: `amendements/NNN-<date>.md`, each with the date, the reason and the line
`resultats_vus: oui|non`. Any analysis changed after results were seen is EXPLORATORY in results.md. Foreseen and
allowed before the labels are joined, each by an amendment with `resultats_vus: non`: the replacement of a collector
whose source changed, and the addition of a contract of the venue deployed during the window.
