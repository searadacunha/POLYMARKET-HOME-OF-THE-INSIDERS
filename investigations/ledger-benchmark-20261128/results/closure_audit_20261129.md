# Closing audits of the ledger benchmark, 29 November 2026

Two audits read the frozen files and the outputs of the single held-out run after its publication: one looked for
failures that could make a published number wrong without anyone being told, the other checked that the published
statistics say what the data support and no more. They ran nothing of the study on the held-out accounts and wrote
nothing in it; they recounted the published figures from the outputs with their own scripts.

Outcome: no published figure of the verdict is wrong and the verdict follows from the frozen rule. The audits found
0 blocking problems, 2 major ones, both about wording and about what the run can exclude, and 14 minor ones. This
page records them, what was corrected on the pages of this investigation, and what stands uncorrected because the
frozen results are not rewritten.

## Recounts, all equal to the published figures

- 357,600 pair lines, no duplicate, every one of a held-out account; no method raised on any account; for each of
  the 100 held-out accounts of the truth table the pair lines equal its truth rows (59,600 rows).
- Verdict: H1 47,503 of 47,504, H1a 1 account of 93, H2 1 of 47,504.
- Reported checks: H3 2 of 47,504; H4 47,418 of 47,566 (floor 43,235); H5 1,089 of 1,090, and the same counts
  against the four references; H6 100 of 103; S2a 1 of 93; S4 4,186 of 4,331.
- The 32 variant cells, the 12 registry lines, the per-account interval [0.000272, 0.058458], the counts of the two
  predicted defects by account. The lock (989 files) and the input manifest (918 files) were intact on the day.

## Failures without warning: 0 blocking, 0 major, 4 minor

- N1. The variant "pairs without a published per-market result" counts as unpublished 944 resolved pairs of two
  accounts scored apart whose per-market results the note `f2020-bet-reconstruction-2026-11-22` publishes (905 and
  39 pairs). `sources/results.md`, section 4, gives 11,418 pairs for the accounts scored apart and 57,169 for all
  held-out accounts; the right counts are 10,474 and 56,225. The shares stay 1.0, the primary row (45,751) is not
  affected and the variant is not in the verdict.
- N2. In the cash-flow script a duplicate row of the account table would overwrite the earlier one without a
  counter. Counted: 0 duplicates, 0 account missing of 108.
- N3. A variant with an empty denominator would drop out of the verdict sentence without notice. Counted: every
  variant has a non-zero denominator.
- N4. An unreadable token list is skipped and an unknown token becomes an unnamed market, without a counter.
  Counted: 0 of each.

Of the 23 findings of the audit made before the freeze: 9 were fixed before the freeze, 11 are declared in the
frozen plan as limits or predictions, and 3 minor ones were not addressed; each of the 3 was counted in the outputs
and has no effect (a wrong comment, a missing count check that the files satisfy, an archived flag that the replay
ignores and that no archive sets).

## Statistics: 0 blocking, 2 major, 10 minor

Major:

- M1. The verdict and its finding F-001 were published without saying what the run could detect.
- M2. The README called the truth "an independent on-chain ledger". The frozen plan says it is not independent: it
  was built by the same author, with separate code.

What the audit measured, on the primary set:

| | |
|---|---|
| Effective number of accounts behind the pooled share (Kish) | 6.48 |
| Share of the resolved pairs held by the largest 1, 3 and 5 accounts | 33.8 %, 56.0 %, 69.0 % |
| Accounts exact on every pair | 92 of 93 |
| Mean over accounts of the share of exact pairs | 0.999870 |
| Failure rate per account the run excludes (exact one-sided 95 % bound, 1 failing account in 93, accounts independent) | above 5.0 % |
| The same bound if the 93 accounts are at most 89 independent units, as the package's own links suggest | above 5.2 % |
| Failing accounts with which the per-account check of the verdict would still hold | 4 (bound 9.6 %) |
| Resolved pairs where the exact mode adds the same chain transfers the truth adds | 29,540 of 47,504 (62.2 %) |
| The other 17,964 pairs: share held by one account, effective number of accounts | 82.8 %, 1.44 |
| Effective number of accounts behind H5 (1,090 pairs in 17 accounts) and behind S4 | 3.4 and 9.7 |
| Comparisons against a threshold: registered checks, variant cells | 12 and 32, all declared; no p-value |

Minor:

- The pooled share is printed with six decimals and no reminder that pairs are not independent trials.
- The verdict sentences of `sources/results.md` do not carry the 62 % limit nor the same-author limit; both appear
  later in the same file.
- The effective number behind the pairs that test the ledger's arithmetic (1.44) is not given there.
- Computed by the run and not reported there: the resampled range of the holdings share, [0.987003, 0.99997], whose
  low end is under the 0.995 threshold; with API amounts only, a wrong figure in 17 of the 93 accounts; cash flows
  agreeing for 3 of the 5 accounts scored apart.
- `sources/results.md` names H1 to H5 as thresholds chosen after the development figures. Not named there: S1 and
  S2 were set just under perfect development figures, S2a and S4 were declared knowing they would fail, and the
  threshold of H6 was set with 45 of 45 development accounts agreeing.
- The effective numbers stored in the registry for H5, S4 and H7 are those of all resolved pairs, not of their own
  denominators.
- The per-account interval assumes independent accounts, while the run's own link output joins up to 12 primary
  wallets through one key.
- Finding F-002 said "every wrong figure of the run"; that is true of the exact mode only. With API amounts the
  package has 3,851 resolved pairs not within one cent, over both sets.
- Finding F-010 is an analysis made after the run. It is not in the frozen plan or its registry.
- A sentence of the plan about the 40 smallest accounts fitting inside the tolerance of H1 is 39 on the realised
  pairs.

## Corrected on 29 November 2026

- `README.md`: the truth is described as what it is; a section says what the run can and cannot exclude, gives the
  three unreported figures and the mislabelled variant row.
- `FINDINGS.md`: the limits of F-001 give the bound; the claim of F-002 is narrowed to the exact mode; F-009 and
  F-010 say that they are analyses made after the run, outside the frozen plan and its registry.
- `STATUS.md`: the limits give the bound and the effective number.

## Standing uncorrected

`sources/results.md` and the registry are frozen with the run and are not rewritten: the variant row of N1, the
wording of the verdict sentences, the thresholds not named as chosen after the development figures and the stored
effective numbers stay as they were written on 28 November 2026. This page is their correction.

## Not checked by these audits

The cause of the single wrong pair; whether the truth table itself is right; the labels pair by pair against the
truth values (that would be scoring the held-out accounts again; the offline re-run of `scripts/recheck.py` covers
it); the behaviour of the sources during collection (pagination, truncation, refusals); the numerator of H7 and
the link counts, which need the package to be run; the positive controls, whose report was read but not re-run.

The two full reports and their scripts quote paths of the author's machine and are not published; this page is
their summary.
