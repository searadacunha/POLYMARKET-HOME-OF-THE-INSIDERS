# Results of the benchmark, held-out accounts

Everything below the next heading is the output of `code/rep_10_results.py derived/test`, a script frozen with the plan
before any held-out row was scored. It is pasted unchanged. The reading that follows it adds no figure that is not in
that output, in `derived/test/` or in the registry.

- Protocol: `analysis_plan.md`, frozen on 2026-11-28 at 14:32:27 UTC (989 files, freeze fingerprint `6607272d6790c5e0`).
- Package evaluated: `phi_forensics` at commit `ef1811776917340ff3ba1c5a307d6a098a495778` (pinned copy `code/pkg`).
- The single run: 2026-11-28, 14:33:08 to 14:33:48 UTC, three commands in the order of the plan, each once, each exit 0
  (`run_10_pnl_positions.py REPO TEST FINAL`, `run_20_flows_links.py REPO TEST FINAL`, `ana_90_verdict.py derived/test`).
- Registry: 12 lines, all after the freeze, all declared in the plan, written by frozen code; none exploratory.
- Reproduction: `repro.py`, two fresh copies of the frozen files with `PROTOCOL.lock` linked, on 2026-11-28 from 14:34:48 to
  14:36:09 UTC. `pairs.jsonl.gz`, `accounts.json`, `reports.json`, `summary.json`, `flows_links.json` and `verdict.json` are
  identical byte for byte in both passes; `timing.json` is left out as planned. The copies read the held-out truth again to
  recompute the same figures; nothing else was looked at. `repro.py` prints its standard warning that `PROTOCOL.lock`
  itself is not one of the frozen files; this does not touch the comparison of the outputs.
- An independent audit of this document recounted every figure from `derived/test/` and asked for the wording
  corrections that are applied below; no figure, threshold or population changed.

## Results of the split TEST, stratum `primary`, package commit `ef1811776917`

### 1. Verdict

On 93 accounts with resolved pairs (47,504 resolved pairs, Kish effective number 6.5), the exact mode is within one cent on 47,503 pairs (0.999979); 1 of the 93 accounts have at least one pair that is not (exact two-sided 95 % interval of that share: [0.000272, 0.058458]); 1 wrong figures carry no warning, in 1 accounts. Verdict: `EXACT_MODE_VALIDATED_OUT_OF_SAMPLE`. Variants below 0.995: none.

Coverage guard: 95 accounts with pairs (needs 80), 47,504 resolved pairs (needs 30,000).

### 2. Checks

| check | statement | numerator | denominator | share | holds | in the verdict |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | exact mode: resolved pairs within one cent, at least 0.995 of them | 47503 | 47504 | 0.999979 | True | yes |
| H1a | exact mode: accounts with a resolved pair not within one cent, at most 0.05 of the accounts | 1 | 93 | 0.010753 | True | yes |
| H2 | exact mode: wrong figures without a warning flag, at most 0.001 of the resolved pairs | 1 | 47504 | 0.000021 | True | yes |
| H3 | API mode: wrong figures without a warning flag, at most 0.005 of the resolved pairs | 2 | 47504 | 0.000042 | True | no |
| H4 | exact mode: holdings equal to the chain, at least 0.995 of the pairs with a known market | 47418 | 47566 | 0.996889 | True | no |
| H5 | exact mode within one cent on at least 0.95 of the resolved pairs the best reference method (ref_cash_payout) misses | 1089 | 1090 | 0.999083 | True | no |
| H6 | cash flows: accounts whose deposits and withdrawals both agree with the ledger within one cent, at least 0.95 | 100 | 103 | 0.970874 | True | no |
| H7 | links, no label given: no pair of wallets joined through an address the registry names as a service | 0 | 5253 | 0.000000 | True | no |
| S1 | strict, reported: exact mode within one cent on at least 0.9995 of the resolved pairs | 47503 | 47504 | 0.999979 | True | no |
| S2 | strict, reported: exact mode wrong without a warning on at most 0.0001 of the resolved pairs | 1 | 47504 | 0.000021 | True | no |
| S2a | strict, reported: no account with a wrong figure that carries no warning | 1 | 93 | 0.010753 | False | no |
| S4 | strict, reported: exact mode holdings equal to the chain on at least 0.995 of the pairs where the chain holds something | 4186 | 4331 | 0.966520 | False | no |

Floor of H4: a method that lists no holding matches 43,235 of 47,566 pairs (0.908948).
H5: best reference `ref_cash_payout` (46414 pairs exact); pairs it has and the package has not: 0; reference methods that raised: none.

The same count against each reference method (resolved pairs the reference does not have within one cent, those of them the exact mode has, and the pairs the reference has and the exact mode has not):

| reference | pairs it misses | of which the exact mode has | pairs only the reference has |
| --- | --- | --- | --- |
| ref_cash | 1193 | 1193 | 1 |
| ref_cash_payout | 1090 | 1089 | 0 |
| ref_fills | 16845 | 16844 | 0 |
| ref_taker | 43065 | 43064 | 0 |

Cash flows (H6): 103 accounts with a truth row, deposits within one cent for 101, withdrawals for 102, both for 100; accounts without a truth row 0; accounts on which the package raised 0.
Links (H7): 103 wallets, 5,253 pairs; the naive rule links 3,236; the package joins 40 with its labels and 49 without any, 0 of them through a named service; 34 counterparties were not in the archive and were answered as unknown, which can only hide a join.

### 3. Methods on this stratum

| method | resolved | EXACT | OFF | NOT_VALUED | MISSING | silent | warned wrong | warned and exact | holdings equal / pairs | holdings equal / pairs the chain holds | accounts where it raised | extra markets (with a result) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| phi_api | 47504 | 46414 (0.977055) | 1090 | 0 | 0 | 2 | 1088 | 9931 | 46564 / 47566 | 3442 / 4331 | 0 | 16 (0) |
| phi_exact | 47504 | 47503 (0.999979) | 1 | 0 | 0 | 1 | 0 | 0 | 47418 / 47566 | 4186 / 4331 | 0 | 16 (0) |
| ref_cash | 47504 | 46311 (0.974886) | 1193 | 0 | 0 | 1193 | 0 | 0 | 43235 / 47566 | 0 / 4331 | 0 | 16 (1) |
| ref_cash_payout | 47504 | 46414 (0.977055) | 1090 | 0 | 0 | 1090 | 0 | 0 | 46564 / 47566 | 3442 / 4331 | 0 | 16 (0) |
| ref_fills | 47504 | 30659 (0.645398) | 12052 | 0 | 4793 | 12052 | 0 | 0 | 9159 / 47566 | 3341 / 4331 | 0 | 0 (0) |
| ref_taker | 47504 | 4439 (0.093445) | 12362 | 0 | 30703 | 12362 | 0 | 0 | 33284 / 47566 | 2524 / 4331 | 0 | 0 (0) |

Exact mode, resampled range of the share within one cent (not a confidence interval): [0.999899, 1.0]; with each account left out in turn: [0.999968, 1.0]; the account with most wrong figures holds 1.0 of them, the two largest 1.0.

### 4. Other sets and variants (exact mode, resolved pairs)

| set | tolerance 0.001 | tolerance 0.01 | tolerance 0.10 | mean of account shares | neg-risk markets | markets no development account holds | pairs the chain transfers do not settle alone | pairs without a published per-market result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_held_out | 0.99995 (59477 pairs, 98 accounts) | 0.999983 (59477 pairs, 98 accounts) | 0.999983 (59477 pairs, 98 accounts) | 0.999877 (98 accounts) | 1.0 (3907 pairs, 36 accounts) | 1.0 (43902 pairs, 92 accounts) | 0.999945 (18154 pairs, 29 accounts) | 1.0 (57169 pairs, 86 accounts) |
| exposed | 1.0 (11973 pairs, 5 accounts) | 1.0 (11973 pairs, 5 accounts) | 1.0 (11973 pairs, 5 accounts) | 1.0 (5 accounts) | 1.0 (2242 pairs, 1 accounts) | 1.0 (10850 pairs, 5 accounts) | 1.0 (190 pairs, 2 accounts) | 1.0 (11418 pairs, 5 accounts) |
| primary | 0.999937 (47504 pairs, 93 accounts) | 0.999979 (47504 pairs, 93 accounts) | 0.999979 (47504 pairs, 93 accounts) | 0.99987 (93 accounts) | 1.0 (1665 pairs, 35 accounts) | 1.0 (33052 pairs, 87 accounts) | 0.999944 (17964 pairs, 27 accounts) | 1.0 (45751 pairs, 81 accounts) |
| primary_without_the_accounts_an_audit_names | 1.0 (45563 pairs, 84 accounts) | 1.0 (45563 pairs, 84 accounts) | 1.0 (45563 pairs, 84 accounts) | 1.0 (84 accounts) | 1.0 (1031 pairs, 29 accounts) | 1.0 (31195 pairs, 79 accounts) | 1.0 (17451 pairs, 24 accounts) | 1.0 (44729 pairs, 76 accounts) |

Resolved pairs by flag set by the package (one pair is counted under each of its flags):

| set | flag | labels |
| --- | --- | --- |
| all_held_out | (no flag) | EXACT 59362, OFF 1 |
| all_held_out | CHAIN_TRANSACTION_WITHOUT_API_ROW | EXACT 114 |
| exposed | (no flag) | EXACT 11963 |
| exposed | CHAIN_TRANSACTION_WITHOUT_API_ROW | EXACT 10 |
| primary | (no flag) | EXACT 47399, OFF 1 |
| primary | CHAIN_TRANSACTION_WITHOUT_API_ROW | EXACT 104 |
| primary_without_the_accounts_an_audit_names | (no flag) | EXACT 45459 |
| primary_without_the_accounts_an_audit_names | CHAIN_TRANSACTION_WITHOUT_API_ROW | EXACT 104 |

Stratum `exposed`, exact mode: 5 accounts with resolved pairs, 11973 of 11973 within one cent, 0 wrong without a warning, holdings equal on 11983 of 11985 pairs (3506 of the 3508 the chain holds).

### 5. Predictions written before the run, and what is observed (exact mode, every stratum of this split)

| defect | predicted | observed |
| --- | --- | --- |
| D1, redemptions that leave a balance | 147 pairs with wrong holdings in four named accounts (143, 2, 1, 1); no P&L effect | 147 pairs with wrong holdings and 0 resolved pairs not within one cent in those accounts |
| D2, transfers after the quiet cut | 3 pairs with wrong holdings in two named accounts, P&L wrong if the token paid | 3 pairs with wrong holdings and 1 resolved pairs not within one cent in those accounts |
| everything else | no prediction | 0 pairs with wrong holdings in 0 other accounts; 0 resolved pairs not within one cent in 0 other accounts |

### 6. Coverage and anomalies

- Accounts of the split: 108; without any truth row: 8; accounts of the truth without archived inputs: 0; duplicate truth rows: 0.
- Resolved truth rows without a figure: 0; tokens the truth could not attach to a market: 48.
- Accounts kept out of the primary set: 5; accounts a pre-freeze audit report names, kept in the primary set and left out by one variant: 10 (both lists in `code/exposed_accounts.json`).

### 7. Compute time on the machine of the run, from the archived inputs

| method | accounts | total seconds | median per account | slowest account |
| --- | --- | --- | --- | --- |
| phi_api | 108 | 6.0 | 0.0034 | 1.43 |
| phi_exact | 108 | 7.6 | 0.0026 | 1.81 |
| ref_cash | 108 | 2.0 | 0.0011 | 0.39 |
| ref_cash_payout | 108 | 2.3 | 0.0012 | 0.48 |
| ref_fills | 108 | 2.6 | 0.0013 | 0.56 |
| ref_taker | 108 | 2.3 | 0.0013 | 0.37 |

### 8. Deviations from the plan

Amendments: none.

## Reading, with the limits the plan fixed

What the verdict says. On the 93 primary accounts that have resolved pairs, the exact mode met the three thresholds of the
verdict (H1, H1a, H2). It is an acceptance check on these accounts, not a confidence statement about other accounts or
periods. One figure is wrong and carries no warning: it is off by 74.42 (`abs_diff` 3721/50 in `pairs.jsonl.gz`) and the
same pair also has wrong holdings. A pair of this kind, in one of the two accounts named for defect D2, was predicted
before the run. It is why S2a fails.

Everything else in this section is reported and is not in the verdict: H3 to H7, the strict checks and the variants.

What failed, and how it compares with the predictions.
- S4 fails: holdings equal on 4,186 of the 4,331 pairs where the chain holds something (0.966520). H4, on all pairs, holds
  at 0.996889, against 0.908948 for a method that lists no holding at all. The 145 primary pairs that fail S4 are all in
  the three primary accounts named for defect D1 (143, 1, 1), and the fourth named account, now in the exposed stratum,
  has 2 more: 147, split by account as predicted, all on pairs where the chain holds something. None of these accounts has
  a resolved pair beyond one cent. The pair lines do not record the cause: the match with D1 is in counts and accounts.
- S2a fails: 1 account of 93 has a wrong figure without a warning. The two accounts named for defect D2 have 3 holdings
  mismatches (2 and 1, all on pairs where the chain holds nothing) and the only resolved pair beyond one cent. This is the
  count and the accounts predicted for D2. The run does not show which transfer caused it; the difference, 74.42, is the
  size of one of the two transfers that the pre-freeze audit report names for that account
  (`audit/prefreeze_silent_20261128.txt`, M2).
- Outside the six accounts named for D1 and D2 the run shows no wrong holding and no resolved pair beyond one cent, in any
  stratum. The predictions were made by reading the code and counting inputs, before the freeze and without any held-out
  result.

How much of the agreement is by construction. About 62 % of the primary catalogue markets are pairs on which the exact mode
adds the same chain transfers the truth adds (plan, "How independent the truth is"). On the pairs the chain transfers do
not settle alone, the exact mode is within one cent on 17,963 of 17,964, in 27 accounts; the plan counted that 14,871 of
the catalogue markets of that kind belong to one account. That variant, not the pooled share, is the test of the ledger's
own work, and it rests on few accounts.

What the exact amounts add (H5, reported). The best reference is `ref_cash_payout` (cash plus what the rows leave, at the
catalogue payout): 46,414 of 47,504 resolved pairs within one cent, all its 1,090 wrong figures silent. The exact mode is
within one cent on 1,089 of those 1,090. The API mode of the package (H3, reported) has the same 46,414 exact pairs as that
reference; its difference is that 1,088 of its 1,090 wrong figures carry a warning. That warning is broad: 9,931 warned
pairs are exact.

Cash flows and links (H6 and H7, reported). Deposits and withdrawals both agree with the truth for 100 of 103 accounts (H6
holds at 0.970874; the funding rule was fitted on the development accounts, and funding amounts by service were public
before, as the plan says). With no label the package joins 49 pairs of wallets, none through an address the registry names
as a service (H7); with its labels it joins 40. The joined pairs were not reviewed and links have no truth here. 34
counterparties were not in the archive and were answered as unknown, which can only hide a join.

Per-account reading. 1 account of 93 has a pair that is not within one cent; the exact two-sided 95 % interval of that share
is [0.000272, 0.058458]. The pooled shares weigh an account by its pairs: the Kish effective number of accounts is 6.5.
The resampled range of the pooled share is not a confidence interval.

Scope written in the plan before the run.
- One regime: 89 % of the primary catalogue markets end between April and July 2026.
- Held out by account, not by market: 30 % of the primary catalogue markets are also held by a development account. On the
  markets no development account holds the exact mode is within one cent on 33,052 of 33,052 resolved pairs.
- The thresholds of H1 to H5 were chosen after the development figures were seen, and the package as it stood before
  changes 1 to 3 of the plan already met H1 and H2 on the development accounts: a pass does not show that those changes
  generalise.
- Not covered: accounts unlike this cohort (large accounts, market makers, other periods, the third exchange generation);
  neg-risk conversions (none in the held-out accounts); the valuation of open positions; the interactive call with its cap
  of 400 priced markets; the availability, completeness and speed of the public sources; the truth itself, built by the
  same author with separate code; the reference methods as stand-ins for real projects; the five exposed accounts, scored
  apart (11,973 of 11,973 resolved pairs within one cent).

A note on section 6 of the generated output: the 48 tokens that the truth could not attach to a market are those of the
primary stratum; the whole split has 49. The other figures of that line (108 accounts, 8 without a truth row) are for the
split.

## Deviations from the plan

- Amendments: none. No threshold, label, method, exclusion or file of the freeze changed after the freeze
  (`gel.py verifier`: 989 files intact).
- Process note, not a change of method. At 14:34:30 UTC, after the run, the session issued one shell command that copied
  the generated output to `derived/test/results_body.md`, hashed the outputs, called `code/registre.py verifier` and
  `compter`, and launched the reproduction. The freeze guard refused the whole command and nothing of it ran. The outputs
  were then hashed alone, the reproduction was launched alone (14:34:48 UTC), the registry was read with the copy of the
  same tool kept outside the study, and the generated output was kept in the session's log folder instead.
- The corrections of defects D1 to D5 were written in an isolated copy of the package before the run: the hashes of the
  four changed files and the time (14:12:56 UTC) are in `build/fixes/PREPARED.txt` of the session's local working folder,
  which is not published, and the session ran their unit tests then without keeping a log file. They were committed
  unchanged after the run (commit `9f61934`; 335 package tests pass on three Python versions). They are not validated by
  this benchmark: the held-out accounts cannot serve again.
