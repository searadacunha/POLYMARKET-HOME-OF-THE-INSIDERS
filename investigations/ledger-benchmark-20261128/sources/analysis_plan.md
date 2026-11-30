# Analysis plan, frozen before any held-out truth row is scored

Question: on accounts never used to develop it, does `phi_forensics` at commit `ef18117` rebuild the trading result
and the holdings of a Polymarket wallet, market by market, as the chain records them?

The plan tries to destroy that claim, not to confirm it. It is fixed here; any later change is an amendment
(`amendements/NNN-*.md`) and is listed at the end of `results.md` as a deviation.

State of knowledge at the freeze (2026-11-28; the time is the one written in `PROTOCOL.lock`). The code was
developed and corrected on the 45 development accounts only. Their figures are known and are restated below so
that nobody mistakes them for a validation. No row of a held-out account has been scored: `derived/` holds
development outputs only, and the two scripts that read the held-out truth refuse to run before this freeze.
Five held-out accounts are kept out of the primary figures because one of their results was displayed or
displayed before the freeze. Four blind audits read the code, the first draft of this plan and the archived inputs
before the freeze, never a result; three delivered a report (`audit/prefreeze_*.txt`) and the fourth was cut by a
restart. Two more (leakage; conformity and closure of the earlier findings) read this rewritten text and the code
on 2026-11-28 and found nothing blocking; what they asked for was applied before the freeze (`audit/final_*.md`).
What the audits counted on the inputs of held-out accounts is declared below.

## Data

- Cohort: the 153 distinct trading addresses of the archived f2020 cohort (158 bettor records, file
  `investigations/changenow-polymarket/sources/state/pm_traders.csv` of the repository). It is the cohort the
  data-completion investigation of 2026-11-23 rebuilt from chain logs. It is not a sample of Polymarket: every
  account was selected because it was paid through one commingled payment route of a swap service, the accounts
  are small, and most of their markets are short crypto price markets. 144 of the 153 hold at least one position.
- Truth for P&L and holdings: `investigations/data-completion-20261123/results/wallet_position_summary.csv.gz` at
  commit `f1bdbbc`, SHA-256 `d01b011e4bd373bb41a82c7d07304ee8fe24622ec024bffd5604dabcd7b9f6ea`. One row per
  account and market, built by `scripts/ledger_build.py` of that investigation from 1,060,865 Polygon logs (window:
  block 33,605,403 to block 97,836,049, 2026-11-23T18:45:43Z). That investigation reconciled the collateral of the
  153 accounts to the micro-unit against `balanceOf`, a sample of 600 position balances, every evaluable redemption
  against the official payout, and every trade against the fee rules.
- Truth for cash flows: columns `non_trading_cash_in` and `non_trading_cash_out` of
  `investigations/data-completion-20261123/results/wallet_summary.csv`, SHA-256
  `c57f9b113b9853f370a816e10e8497751ab0cc68e16a5d543666e3c5613732b4`, one row per account.
- The two evaluation scripts refuse any other file than these two.
- Inputs, the same bytes for every method, collected with the readers of the package and cut at the truth's end
  (rows later than the end block time are dropped, logs stop at the end block). Times are UTC, read from the files.
  - `data/api_rows/` (`code/col_10_api_rows.py`, 2026-11-27 08:35 to 08:47): every activity row, the fills with
    maker fills, and the fills as the trades endpoint returns them by default (taker fills only).
  - `data/chain_rows/` (`code/col_30_chain_rows.py`, 27/11 17:04 to 17:17): the collateral and outcome-token
    transfer logs of each account, with block, time, log index and counterparty, from a block certainly earlier
    than its first activity row (1.5 seconds per block and a margin of 500,000 blocks) to the end block.
  - `data/catalogue/` (`code/col_40_catalogue.py`, 27/11 17:07 to 17:18): the public catalogue record of every
    market the account has a row in, and of every outcome token moved by a transaction that the API lists as a
    conversion or does not list.
  - `data/chain_deltas/` (`code/col_20_chain_deltas.py`, 27/11 08:43 to 09:16): a first collection of the net
    amounts per transaction, kept as a cross-check and to draw the token list of the catalogue collection.
  - `data/collateral_full/` (`code/col_31_collateral_full.py`, 27/11 17:17 to 17:43): every collateral transfer
    of each account from the truth's start block to its end block. Used by the cash-flow task only.
  - `data/counterparties/` (`code/col_50_counterparties.py`, 28/11 08:46 to 08:48): contract code and
    transaction count of each funding or withdrawal counterparty at the block of its first payment, read from a
    public node, and the owner keys of the account when it is a Safe. Used by the link task only.
  - `data/published_pairs.json` (`code/prep_20_published_pairs.py`, 28/11): the keys, account and market, of the
    per-market results that an older file of the repository publishes (see "Population"). No value is copied.
  - The first two collections were made with the readers of the working tree before the package had a commit, the
    others with the tree as it stood at their time. What is frozen is their output, the input files.
- Collection accounting (`code/chk_10_inputs.py`, counts and hashes only, no truth read): 153 accounts requested,
  153 saved and 0 error in each of the six collections; no API read incomplete; no row later than the cutoff;
  325,016 activity rows, 212,808 fills with maker fills, 92,215 by default; 303,559 transactions with a transfer;
  the net amounts recomputed from the raw logs are identical to the first collection for all 153 accounts;
  103,292 catalogue records. The catalogue does not know 2 of the market ids asked and 10 outcome tokens; the
  collector did not ask 7 more ids of one development account because they are 31 bytes long (see defect D3).
  Size and SHA-256 of the 918 input files: `data/MANIFEST.json`. The six folders are frozen with this plan, and
  each evaluation script checks every file it opens against the manifest before reading the truth.
- 9 accounts have no activity row (1 development, 8 held-out). For them the chain collection covers the end block
  only, as an interactive call would read nothing. If the truth holds pairs for them, every method misses them.
- Known source traps, checked on the development accounts:
  - the trades endpoint returns taker fills only unless asked otherwise;
  - API amounts of markets traded up to the last fill of the first-generation exchanges (2026-04-28T11:00:40Z)
    can be gross of a fee taken in shares;
  - a neg-risk conversion is one API row for shares that move in many markets;
  - the neg-risk adapter can redeem fewer shares than held;
  - the two public sources do not write outcome names alike (apostrophes), so holdings are compared on names
    reduced to letters and digits;
  - the catalogue is read as it stood on 2026-11-27, four days after the truth's end: a market resolved in
    between is not in the P&L denominator, because the denominator is the truth's own list of resolved markets.
    The opposite case is not removed: a market the chain had resolved before the end and the catalogue had not
    yet. On the primary set 1 market closed after the end and 6 in the week before it (catalogue close times): an
    advantage of at most 7 pairs for the methods that value at payout.

## The package under test

`code/pkg/` is a copy of `phi_forensics` and of `monitoring/phi_monitor` (tests left out) at commit
`ef1811776917340ff3ba1c5a307d6a098a495778`, the head of the pushed branch `feat/reference-platform-20261127` on
2026-11-28. The copy was compared with `git archive` of that commit: identical. The evaluation imports that copy
and nothing from a working tree. The functions under test are `investigate.wallet_ledger` (API amounts, and exact
amounts with `exact=True`), `funding.cash_flows` and `cluster.links`, run through `code/replay.py`, which answers
the readers the package calls from the archived inputs.

What differs from an interactive call, and is part of the method evaluated:
- `valuation_cap=None`: every market with inventory is priced; the interactive default prices 400.
- `max_rows=10**9`: no cap on the history; the largest history of the cohort has 57,427 rows.
- The block search. The package asks a node for the blocks of the first and last activity rows. The replay
  answers with the block of the account's own latest archived log at or before that time, which is what a search
  on a live node returns for a row of the account. The window read is therefore the one of a real call, including
  its cut: for a wallet silent for 30 days the package stops 400,000 blocks after its last row.
- The platform's list of current positions was not archived: the ledger's check against it is not evaluated.
- The replay answers "absent" for a market id that the live reader refuses (defect D3). No held-out account has
  such an id (count on the archived rows); one development account has 7.
- The evaluation scripts unset `PHI_REPO_ROOT`: the package reads the data files of its own copy only.

What was changed on the evidence of the development accounts, and is therefore fitted to them:
1. the per-market flag `API_AMOUNTS_MAY_BE_GROSS_OF_FEES` in API mode;
2. chain transactions that the API does not list are booked from the chain when their market is known;
3. a redemption that burns fewer shares than held leaves the rest held;
4. the catalogue collection also asks the markets of converted tokens (a gap of the harness, not of the package);
5. the comparison of holdings ignores punctuation in outcome names and leaves out the tokens the truth itself
   could not attach to a market;
6. the deposit and withdrawal rule (commit `5e94ab8`), rewritten after only 8 of the 45 development accounts
   agreed with the truth: it dropped deposits wrapped into the collateral token in their own transaction,
   withdrawals unwrapped before leaving, collateral minted through the onramp and collateral sent to its own
   contract to be unwrapped. The formula that compares the package's buckets with the truth's two buckets
   (section "Cash flows and links") was chosen on those accounts too.

What was changed after the blind audits counted the inputs of held-out accounts (never the truth). The evaluated
package was not changed for any of it:
- `code/replay.py`, the block search described above. The first draft answered a fixed block for any time at or
  before the first row; for six held-out accounts with a single activity row (none in development) the window
  then ended before their own transaction and the exact mode would have run without chain data. One audit
  recommended the other correction, the whole archived scan, which is what the draft said; the window of the real
  call was kept instead because it is what a user gets, and it gives the package less: it reproduces the cut that
  loses three transfers of two held-out accounts (defect D2).
- one synthetic control for that case, and the harness corrections listed in "History of this plan".

Defects of the frozen package that the audits found by reading the code. They are left as they are for this run,
and what the audits predict from them is written here before any result exists. Each prediction comes from code
reading and input counts; no method was run on a held-out account.
- D1. A redemption clears every share of the market when the shares burned equal the holding of the outcome
  redeemed, even when the other outcome is not burned, and grouped redemption rows are not placed per row.
  Prediction: 147 held-out pairs where the package states no holding while the chain keeps a remainder, 143 of
  them in one account, 2 in an account now in the exposed stratum, 1 and 1 in two others; 93 remainders of one
  share or more; no remainder worth more than a cent at payout, so no effect on P&L. Expected effect on holdings:
  about 0.25 point of all pairs and about 1.9 points of the pairs where the chain holds something. H4 is therefore
  expected to hold and the strict check S4 to fail. No development account shows the case.
- D2. For a wallet silent for 30 days, transfers later than 400,000 blocks after its last activity row are not
  read, and the result does not say so. Three such transfers exist, in two held-out accounts. Prediction: three
  pairs wrong in holdings. One of the three moves a token that pays: one resolved pair wrong without a warning is
  predicted in one account. The thresholds of H1, H1a and H2 tolerate it; S2a does not, and `results.md` says in
  the verdict sentence how many wrong figures carry no warning.
- D3. The live market reader raises on an id that is not 32 bytes, which stops the whole ledger of that wallet.
  One development account (7 such ids, 3 still held), no held-out account. The development figures below count
  that account as the replay answers it.
- D4. Two conversions of one neg-risk event overwrite each other in `investigate.wallet_ledger`. There is 1
  conversion row in development and none in the held-out accounts: conversions are not validated here.
- D5. In exact mode three fallbacks keep API amounts without a per-market flag: a row without a chain record (1
  held-out row, a merge of size 0), a transaction with both directions (53 transactions, 33 markets, 3 held-out
  accounts, where the API net cash equals the chain in all 53), and sizes kept when only cash is found.
- Smaller reader limits: a response without a pagination object is taken as complete; a log read truncated by a
  provider would not be seen, and the two chain collections share the reader.

Development figures, restated so that they are not mistaken for results (re-run on 2026-11-28 with the pinned
copy): 45 accounts, 44 with pairs, 43,672 resolved pairs, 43,725 pairs with a known market of which 2,615 where
the chain holds something. Exact mode: 43,672 within one cent, no account with a wrong figure, holdings equal on
43,725 pairs. API mode: 42,410 within one cent, 1,211 wrong figures with a warning and 1 without, 38 missing.
Reference methods: 3,164 (taker fills), 20,425 (all fills), 42,794 (cash only), 42,420 (cash plus what is left at
payout: it repairs the positions still held and is wrong where the API sizes are gross of a fee). A method that
lists no holding at all matches the holdings of 41,110 of the 43,725 pairs, because the chain holds nothing in
most of them. The exact mode is within one cent on the 5,936 pairs, in 14 accounts, that the chain transfers do
not settle alone. Cash flows: 45 of 45 accounts agree. Links: 990 pairs of wallets, the naive rule links 604, the
package joins 9 through 6 plain keys with and without labels, none through a named service; 17 counterparties
were not in the archive. Before changes 1 to 3 the exact mode had 43,631.

## Unit of analysis and what the figures can bear

- Unit: a pair, one account and one market of the truth table. P&L is judged on pairs whose truth status is
  `RESOLVED` and whose `net_position_pnl` is a number (a resolved row without a figure is counted apart);
  holdings on pairs whose market the truth knows (`RESOLVED` or `OPEN_OR_UNRESOLVED`). A token the truth could not
  attach to a market (`UNKNOWN_MARKET`) is counted apart and is in no denominator.
- Pairs of one account are not independent: on the development accounts two accounts hold 94 % of the wrong
  API-mode figures.
- The pooled shares weigh an account by its pairs. In the primary set the largest account holds about 34 % of the
  catalogue markets, the five largest 69 %, and the Kish effective number of accounts is about 6.5 (catalogue
  counts, inputs only, computed before the freeze). The 40 smallest accounts together fit inside the 0.5 % that H1
  tolerates: they could all be entirely wrong and H1 would hold. The number of accounts is the effective n only
  for figures counted per account, which is why H1a exists.
- The range printed with a pooled share (2.5th and 97.5th percentiles over 10,000 resamples of accounts, seed
  20261127) describes how the share moves when these accounts are redrawn. It is not a 95 % confidence interval:
  on synthetic cohorts as unequal as this one it covers the rate of the process far less often when a defect is
  carried by a few accounts (control in `code/ctl_10_synthetic.py`), and when no error is observed it is a point.
- The figure that keeps its level is per account: k accounts of G with at least one wrong figure, with its exact
  binomial interval, two-sided, as the code prints it (with no error its upper end is 1 - 0.025^(1/G), 3.8 % for
  G = 95). When no error is observed the statement added is the one-sided one: 0 of N pairs on G accounts; at
  95 %, fewer than 1 - 0.05^(1/G) of accounts like these would show an error (3.1 % for G = 95). `results.md`
  gives both and says which is which. The bound per pair, 3/N, assumes independent pairs and is not claimed.
- Scope in time and markets (catalogue counts of the primary set, inputs only): 89 % of its 47,582 markets end
  between April and July 2026, one regime; 30 % are markets that a development account also holds, so the set is
  held out by account, not by market. A variant reports the pairs on markets no development account holds.

## Population

- Split, fixed at 08:34:07 UTC on 2026-11-27 by `code/split.py`: an account is DEV when the first 8 hex digits of
  the SHA-256 of its lower-case address are divisible by 3 (45 accounts), TEST otherwise (108). The rule reads the
  address only. The cohort file ties no development address and no held-out address to one owner record.
- Exposed accounts (`code/exposed_accounts.json`, 5 accounts, 11,985 catalogue markets). The rule, written on
  2026-11-27 and the same for every account: a held-out account of which a result (a row of a truth table, or a
  result per account or per market of any method) was displayed in a session transcript of this study before the
  freeze, main loop or sub-agent, is scored apart and never pooled into a primary figure.
  - `0x00af67cf…`: its summary row of the truth, displayed on 27/11 at 08:19:54 and 08:27:47, before the split
    existed, by a `head` of the table, and again at 09:03:37.
  - `0x01877dcb…`: fills and trading P&L of its summary row, displayed on 27/11 at 09:03:37 by a trial of a
    dataset tool.
  - `0x2139eb85…`: its row of the older archived table `pm_traders.csv` (trade count, volume and dates, no
    on-chain truth value), displayed on 27/11 at 08:24:56 to a mapping sub-agent.
  - `0xadd9ab62…` and `0x9fed84d8…`: lines of the report of the note
    `research_notes/f2020-bet-reconstruction-2026-11-22`, which gives per-bet results of these two accounts, were
    displayed to scoring sub-agents on 28/11 at 09:09:45 and 09:10:26. That note publishes 911 and 39 per-market
    result rows of them, and the truth's own builder was regression-tested against it. `0xadd9ab62…` is the
    second largest held-out account (8,840 catalogue markets). No main loop displayed these results.
  - No truth row of any other held-out account was displayed.
- What the scan covers. `audit/exposure_scan.py` reads the transcripts of the eight Claude sessions that worked on
  this study since 2026-11-27, main loops and sub-agents, for the 108 held-out addresses written in full, by their
  first 10 characters or in short form (0x, 4 to 9 digits, an ellipsis). Its last run is the last step before the
  freeze (`audit/exposure_scan_final.json`, digits masked). It does not see an alias, a value shown without its
  address, a file that is not one of those transcripts, sessions before 2026-11-27 or of another agent, nor the
  publications of the repository. The commands that read a truth file are listed in the scan reports; those issued
  after the first scan read development copies, cohort-level counters, hashes or column names.
- Results of held-out accounts that exist outside the truth and were not displayed. They are declared, and one
  variant handles the first:
  - `investigations/changenow-polymarket/sources/nonupdown_positions.json` (in the repository since 2026-11-02)
    publishes an API-based cost and P&L per market for 30 accounts of the primary set (1,795 pairs, 7 of the
    accounts being among those an audit names), 1 exposed account (555 pairs) and 15 development accounts. The
    package neither reads nor names it. Setting those 30 accounts apart would leave about 73 accounts, under the
    80 the coverage guard needs; they stay, and the variant "pairs without a published per-market result" reports
    the primary figure without those pairs. Whether an earlier ledger of the same author was ever tuned against
    that file cannot be shown either way.
  - `investigations/weekly-funding-intelligence/results/wallet_funding.csv` (2026-11-22) publishes the funding
    amounts by service, transfer by transfer, and an API-based P&L per account for every cohort account: H6 is
    not blind to the size of those deposits.
  - an older API-based total per account (`pm_traders.csv` and the tables derived from it), published for the
    whole cohort since before this study.
  - agent memory notes written between June and October 2026 cite older API-based results per account of at most
    17 accounts of the primary set. They hold no figure per market and no truth value, and the scan finds none of
    them displayed in the sessions of this study.
- Primary set: the held-out accounts minus those five, 103 accounts, 95 of them with a catalogue market, 47,582
  catalogue markets. Only accounts with at least one pair weigh in a figure.
- Accounts named in a blind audit report (`code/exposed_accounts.json`, second list, 10 accounts of the primary
  set, 1,949 catalogue markets). The audits printed facts of their archived inputs (row counts, blocks, one
  difference between an API size and the shares received), never a truth value. They stay in the primary set,
  because several are the accounts on which the audits predict the package fails and removing them would favour
  it. One declared variant leaves them out.
- Also known before the freeze, and declared: cohort-level totals of the truth (fills, positions, the sum of the
  trading P&L, winners and losers), which the repository published on 2026-11-23; an older API-based total per
  account that the repository has published for the whole cohort since before this study; the size of the
  archived input files of every account; that two accounts needed the catalogue top-up of change 4, one of them
  held out; from the audits, for the held-out accounts and from inputs only: markets per account, end and close
  dates, neg-risk counts, the number of rows per type, 58 chain transactions with cash that the API does not
  list, 117 markets that carry the flag of change 2, the pairs the chain transfers do not settle alone, and the
  counts quoted under D1, D2 and D5.
- No hard-coded account: no cohort address, market, transaction, token or block, development or held-out, appears
  in the pinned package, in the study code or in the files the branch adds to the repository (search on 28/11 by
  the main session and by the leakage audit). The only files of the study that name held-out accounts are this
  plan, `code/exposed_accounts.json`, the audit reports and the exposure scan reports (digits masked). The one
  amount of a test fixture that comes from a cohort account comes from a development account.
- Nothing is removed after scoring. An account without any pair has no weight and is counted.
- Survivorship: none by construction, the cohort is closed and every account is kept.

## How independent the truth is

- Same author, separate code written in separate sessions: the truth's ledger decodes exchange and token events
  from raw logs; the package's ledger books API activity rows and, in exact mode, replaces their amounts with the
  transfers of the same transactions. The package ledger was written on 2026-11-27 without reading the truth's
  code; a mapping sub-agent had read extracts of it to describe the repository.
- Not independent: in exact mode both sides take amounts from the same chain transfers, so agreement on amounts
  is expected whenever both attribute a transaction to the same market. What the comparison tests is the
  attribution of every transaction to a market, the handling of rows the API lists and the chain does not match,
  the valuation at payout from the catalogue (the truth uses the on-chain payout), and the code.
- The truth's own builder was regression-tested against the note of 2026-11-22 (`scripts/regression_pr111.py` of
  the truth investigation), which covers two held-out accounts; they are in the exposed stratum.
- How much of the agreement is by construction (inputs only, counted before the freeze). On 29,618 of the 47,582
  primary catalogue markets (62 %; 86 % in development) every transaction the API lists for the market touches
  that market alone and has a chain record, and no transaction absent from the API moves its tokens. There the
  exact mode adds the same chain transfers the truth adds: agreement tests only that the API lists the same
  transactions the truth's decoding of events attributes to the market, and that the catalogue pays what the
  chain paid. The work of the ledger itself (a transaction shared between markets, a conversion, a row without a
  chain record, a transaction the API does not list) is tested on the other 17,964, of which 14,871 belong to one
  account. A variant reports those pairs alone.
- The package does not descend from the truth's code nor from the note of 22/11: the leakage audit found no long
  line in common, only the same conventions (integers of 1e-6, exact fractions, the same accounting identity).
- An error shared by both ledgers (the same misreading of an event by the same author) would not be seen here.

## Labels

- For a resolved pair and a method: `EXACT` when the method states a net result and it differs from the truth's
  `net_position_pnl` by at most 0.01 collateral unit (inclusive, exact fractions); `OFF` when it states one that
  differs by more; `NOT_VALUED` when it lists the market without a net result; `MISSING` when it does not list
  the market. A method that raises on an account has every pair of that account `MISSING`; the run goes on and
  the count of such accounts is reported for every method.
- A wrong figure (`OFF`) is `warned` when the method attaches to that market at least one of the flags that tell
  the reader the figure may be wrong: `API_AMOUNTS_MAY_BE_GROSS_OF_FEES`, `CONVERSION_INVENTORY_NOT_RECONSTRUCTED`,
  `IN_A_CONVERTED_NEG_RISK_EVENT`, `MERGE_OF_SHARES_NOT_SEEN_IN_ROWS`, `CONVERTED_MORE_THAN_HELD`,
  `OUTCOME_NOT_IN_CATALOGUE`, `TRADE_ROW_WITHOUT_SIDE_OR_TOKEN`. It is `silent` otherwise. A flag that only says
  what was done (`CONVERSION`, `CHAIN_TRANSACTION_WITHOUT_API_ROW`) is not a warning. The reference methods have
  no flags: all their wrong figures are silent. `MISSING` and `NOT_VALUED` are neither warned nor silent; they
  count against H1 and are printed next to H2.
- In API mode the first warning flag is set on every market first traded before the fee change, right or wrong:
  an audit counted it on about a third of the held-out markets (inputs only). H3 therefore measures mostly the
  absence of errors outside that regime. The number of warned pairs that are exact is reported next to it.
- Holdings match when, for every outcome the truth or the method lists, the number of shares is equal to 1e-6.
  A complete set held by the method counts on each outcome the truth names and the method does not list; when
  fewer than two outcomes are named in all, a set cannot be compared and counts as a mismatch. A method that does
  not list a market matches only when the truth holds nothing in it; a method that raised matches nothing.
- The net result of a market is its cash (received minus paid, fees inside) plus the value of what is still held
  at the official payout. This is the truth's `net_position_pnl`; shares sent to another wallet are an outflow.
- Markets a method lists that the truth does not have are counted for every account, those with a non-zero
  result apart. They are in no check.

## Methods compared

Defined in `code/methods.py`, each a function of the archived inputs of one account. None receives a field of
the truth.

- `phi_exact` (primary) and `phi_api`: the package, as described above. What is still held is valued at payout
  when the catalogue says the market is closed and resolved, at the catalogue mark otherwise.
- `ref_taker`: size times price of the fills the trades endpoint returns by default (taker fills only), with no
  fee, remaining shares at the catalogue payout; no figure when shares remain and the catalogue has no payout.
  That endpoint has no cash field: before the fee change its size is net of a fee in shares, after it the cash
  fee is absent. Its low score measures that substitute as much as the missing maker fills.
- `ref_fills`: the same with maker fills.
- `ref_cash`: signed cash of the activity rows of type trade, split, merge and redeem; nothing for shares still
  held.
- `ref_cash_payout`: `ref_cash` plus the shares those rows leave (a split gives one share of each of two
  outcomes, a merge takes them back, a redemption closes the position), at the catalogue payout; no figure when
  shares remain and the catalogue has no payout. It is what a careful simple tracker computes, added on
  2026-11-28 at the request of the leakage audit so that H5 does not credit the package with a valuation any tool
  makes. The comparison with what the platform itself reports per position is missing: it was not archived.

The four reference methods are written from their one-line definition. They stand for what a simple tracker
computes; they are not the code of any project and no project is named from them.

## Features and point-in-time rule

Every input is cut at the truth's end block. The catalogue is the exception stated above. Payouts come from the
catalogue, not from the truth.

## Splits and the single run

DEV: development, read as often as needed, figures above. TEST: read once, after this freeze, by three commands
run from the folder of the study, in this order, each once (REPO is the clone that holds the two truth files):

```
python3.12 -B -I code/run_10_pnl_positions.py REPO TEST FINAL
python3.12 -B -I code/run_20_flows_links.py REPO TEST FINAL
python3.12 -B -I code/ana_90_verdict.py derived/test
```

The first two refuse to read the held-out truth unless the freeze exists, names the script itself, no frozen file
has changed, the truth file has the hash above, and no earlier output of the script exists (for the first, its
pair lines, which exist from the first scored account on). The third refuses while the second has not written
its file, and refuses to write a second verdict. `run_10` reads every truth row once before it scores any: a row
it cannot read stops it before anything is written.

Each command is launched detached from the session and waited for until its exit code. An interruption by the
machine (power, sleep, a killed process) before `summary.json` or `flows_links.json` exists is not a result: the
partial folder is moved aside unread to `derived/test_interrupted_N/`, the fact is recorded as a deviation, and
the same command is run again. The run is deterministic, so the pair lines of an interrupted run must be the
first lines of the complete one, which anyone can check. An exception inside the link computation stops `run_20`
before it writes anything; correcting it would be an amendment, stated as such.

There is one held-out set. A change made to the package after its results are seen cannot be validated on it
again: it needs accounts outside this cohort, with a truth built the same way.

## Checks

No p-value is computed. Each check is one line of the registry, compared on whole counts, computed and reported
whatever the others and the coverage guard give. All are on the primary set.

In the verdict:
- H1: `phi_exact`, resolved pairs `EXACT`, at least 0.995 of them.
- H1a: `phi_exact`, accounts with at least one resolved pair that is not `EXACT`, at most 0.05 of the accounts
  with resolved pairs.
- H2: `phi_exact`, resolved pairs wrong and without a warning, at most 0.001 of them.

Reported, without effect on the verdict:
- H3: `phi_api`, resolved pairs wrong and without a warning, at most 0.005.
- H4: `phi_exact`, pairs with a known market whose holdings match, at least 0.995. Printed with the score a
  method that lists no holding obtains on the same pairs (`ref_cash`), which is the floor of this check.
- H5: `phi_exact` is `EXACT` on at least 0.95 of the resolved pairs that the best reference method does not have
  `EXACT`. The best reference is the one of the four with most `EXACT` pairs; a tie goes to the first of
  `ref_cash_payout`, `ref_cash`, `ref_fills`, `ref_taker`. Not evaluated when a reference raised on an account or
  misses nothing. The same counts are printed against each reference, with the pairs it has and the package has
  not.
- H6: accounts whose deposits and withdrawals both agree with the truth within 0.01, at least 0.95 of the
  accounts that have a row in the truth's account table. An account on which the package raises agrees with
  nothing.
- H7: with no label given, no pair of wallets joined through an address the registry names as a service.
- Strict checks, declared so that a narrow pass is visible: S1, `EXACT` on at least 0.9995 of the resolved pairs;
  S2, wrong without a warning on at most 0.0001; S2a, no account with a wrong figure that carries no warning; S4,
  holdings equal on at least 0.995 of the pairs where the chain holds something.

The thresholds of H1 to H5 were chosen after the development figures were seen and leave a margin under them.
They are not derived from a requirement outside this study. H1a, H5 in this form, S1, S2, S2a and S4 were added
on 2026-11-28 after the audits, without any held-out result; S4 was added knowing prediction D1 and S2a knowing
prediction D2: both are expected to fail. The
package as it stood before changes 1 to 3 already met H1 and H2 on the development accounts (41 misses in
43,672), so a pass does not show that those changes generalise. H1 at 0.995 is 1.5 points above the cash-only
method on the development accounts.

## Cash flows and links

- Method (`code/run_20_flows_links.py`): `funding.cash_flows` over the whole window, the trading transactions
  being those of the activity rows. The truth has two buckets; the package separates deposits, rebates and
  rewards, and the net of transactions that pass money through the wallet. They are compared as: in = deposits +
  rebates and rewards + positive pass-through nets; out = withdrawals + negative pass-through nets. An account
  agrees when both differ from the truth by at most 0.01. The unit is the account; k of n is reported.
- Links have no truth here. The cohort was selected for a shared payment route: a common payer inside it is
  expected and is not evidence of a relation. `cluster.links` runs on all accounts of the stratum, once with the
  package's label list and once with no label at all (behaviour of each counterparty at the block of its payment
  only), next to the naive rule "two wallets paid by one address are linked". Reported: pairs, pairs the naive
  rule links, pairs the package joins, and the joining addresses, for a reader to review.
- H7 judges one failure only: a named service taken for a person. It says nothing about the pairs the package
  does join, which stay unreviewed, and nothing about relations it misses. With the label list the count is zero
  by construction and is not a test. Known limits of the collection: a node failure is recorded as "not a
  contract"; owner keys were read at the latest block; the counterparty states were collected minutes before the
  commit of the funding rule evaluated here, so a counterparty that rule names and the archive lacks is answered
  "unknown", which the package treats as a service: it can never join two wallets nor fail H7. Their number is
  reported next to H7.

## Positive controls (before freezing)

`code/ctl_10_synthetic.py` (56 controls) and `code/ana_90_verdict.py selftest` (31 controls), synthetic data only:
the one-cent rule at its edge, every label, warning and non-warning flags, holdings including complete sets and
a method that raised, the per-account interval and its coverage on cohorts as unequal as this one (with the
resampled range and a pair-level interval as witnesses that fail), the whole pipeline (archives, replay, five
methods, scoring) on one hand-computed account with a fee in shares, a maker fill, a split and a redemption, a
single-row account silent for months, every branch of the verdict at its thresholds on whole counts, the
variants and the strata, and the guards: in a copy of the scripts without a freeze both evaluation scripts refuse
`TEST FINAL` before they open anything, and the verdict is refused while `run_20` has not written its file. The
scoring of a whole split through `run_10` is exercised on the development accounts, not on synthetic ones.
Report: `controles/synthetic.md`. All pass.

Power is not the right notion here; the resolution is. A defect carried by 1, 2, 3 or 5 % of accounts is present
among 95 accounts with probability 0.62, 0.85, 0.94 and 0.99. It changes H1 or H2 only if it weighs more than
their tolerance in pooled pairs, and H1a only if more than 5 % of the accounts show it.

## Robustness variants (fixed now)

Computed by `code/ana_90_verdict.py` from the pair lines, reported, never used to choose. For `phi_exact`, on the
resolved pairs of each of four sets (primary; exposed; all held-out accounts; primary without the accounts an
audit names): tolerance of 0.001, 0.01 and 0.10; the mean of the per-account shares; neg-risk markets alone, with
their number of accounts; the pairs on markets no development account holds; the pairs the chain transfers do
not settle alone (defined in "How independent the truth is", computed from the inputs by
`pairs_not_settled_alone`); the pairs without a published per-market result. Also reported: the resolved pairs
by flag set by the package, with their labels, so that the markets where the package took a special path are
visible; and, in `summary.json`, the share with each account left out in turn (minimum and maximum) and who
holds the errors. A variant below 0.995 is named in the same sentence as the verdict.

## Verdict

Computed by `code/ana_90_verdict.py` from `derived/test/summary.json`, on the primary set:

- `INCONCLUSIVE` if fewer than 80 accounts have pairs or fewer than 30,000 pairs are resolved.
- `EXACT_MODE_VALIDATED_OUT_OF_SAMPLE` if H1, H1a and H2 hold.
- `EXACT_MODE_NOT_VALIDATED` otherwise.

What a pass means: the pooled figures and the per-account count of these held-out accounts met the thresholds
declared here. It is an acceptance check on these accounts, not a confidence statement about other accounts or
periods. For about six pairs in ten it says that the API lists the transactions the chain events show and that
the catalogue pays what the chain paid; the arithmetic of the ledger is tested on the rest, most of it in one
account, and that variant is to be read with the verdict.

What the verdict will not cover: accounts unlike this cohort (large accounts, market makers, other periods,
markets traded mainly on the third exchange generation, which has 12 fills in the whole cohort); neg-risk
conversions (none in the held-out accounts); the valuation of open positions; the interactive call with its cap
of 400 priced markets; the availability, completeness and speed of the public sources; the truth itself, built
by the same author with separate code; the three reference methods as stand-ins for real projects; the five
exposed accounts.

## Reporting, fixed now

`code/rep_10_results.py`, frozen with this plan and tried on the development outputs, writes the body of
`results.md` from the output files. It states, in this order and whatever they give:
1. The verdict sentence: G accounts with resolved pairs, N resolved pairs, Kish number, pairs within one cent, k
   accounts of G with a pair that is not and its exact interval, wrong figures without a warning, the verdict,
   then every variant below 0.995 or "none". With no error: the sentence of the section on units.
2. The twelve checks (H1, H1a, H2, H3, H4 with its floor, H5 against each reference, H6, H7 with the
   counterparties the archive lacked, S1, S2, S2a, S4): numerator, denominator, holds.
3. The six methods on the primary set: each label, silent and warned errors, warned pairs that are exact, both
   holdings shares, accounts on which the method raised, extra markets.
4. The other three sets, the variants, the pairs by flag.
5. Predictions D1 and D2 against what was observed.
6. Coverage and anomalies: accounts without truth rows, truth accounts without inputs, duplicate truth rows,
   resolved rows without a figure, unknown-market tokens.
7. Compute time per account and method on the machine of the run (`timing.json`).
8. Deviations from this plan.

No interval is printed for the exposed stratum, which five accounts make.

## Frozen with this plan

The plan; `code/pkg/`; the evaluation code (`run_10_pnl_positions.py`, `run_20_flows_links.py`,
`ana_90_verdict.py`, `rep_10_results.py`, `score.py`, `methods.py`, `replay.py`, `split.py`, `split.written.txt`,
`exposed_accounts.json`, `registre.py`); the controls and the input check (`ctl_10_synthetic.py`,
`chk_10_inputs.py`); the collectors (`col_10`, `col_20`, `col_30`, `col_31`, `col_40`, `col_50`,
`prep_10_dev_view.py`, `prep_20_published_pairs.py`); `data/MANIFEST.json`, the 918 archives of the six input
folders and `data/published_pairs.json`; the exposure scan and its three reports; the five audit reports;
`controles/synthetic.md`. Not frozen: the development-only scripts
`dev_10_compare.py` and `dev_20_failures.py`, `data/dev/`, `derived/`. The truth tables stay in the repository,
pinned by their hashes in the two evaluation scripts.

Reproducibility: `repro.py`, two runs from fresh copies of the frozen files with `PROTOCOL.lock` linked into
each copy (the study is not a git repository of its own, and the guards need the lock), outputs compared byte for
byte, `timing.json` left out. The copies read the held-out truth again to recompute the same figures; that is
said in `results.md`.

## After the run

- The defects D1 to D5 are corrected in the package after the run, each with its own test. Those corrections are
  not validated by this benchmark and will be reported as such.
- The P&L code of named public projects, run unmodified in a sandbox without network on the same archived rows,
  is a separate addition with its own freeze. The results of this plan will be known by then and that will be
  stated.

## What this plan must not do

- No threshold, tolerance, label, method or exclusion changed after a held-out row is scored.
- No account removed after its result is seen.
- No held-out result used to change the package and then reported as its validation.

## History of this plan before the freeze

A first draft was written on 2026-11-27 at 17:27 UTC and read by the blind audits. It was never frozen and no
held-out row was scored under it. What changed since, all before any held-out result:
- the package copy moved from `cfe91a9` to `ef18117` (the ledger path is unchanged between them; the funding rule
  of change 6 is new);
- the replay's block search, as described;
- the verdict gained H1a; H5 was a difference of at least 0.01 between two pooled shares and became the share of
  the pairs the reference misses, because the difference was capped by the reference's own score; thresholds are
  compared on whole counts, not on shares rounded to six decimals;
- the range of a pooled share is no longer called a confidence interval, and per-account figures with an exact
  interval were added;
- only warning flags make a wrong figure "warned"; any flag did in the draft;
- S1, S2, S4, the floor of H4, the counts of accounts on which a method raised, the pairs by flag and three
  variants (markets no development account holds, each account left out in turn instead of the largest one,
  primary without the accounts an audit names) were added;
- the cash-flow and link tasks, announced as later additions, are in this freeze with H6 and H7;
- a method that raises no longer stops the run; a resolved truth row without a figure is counted apart; complete
  sets are not matched against fewer than two named outcomes; the guards check the freeze itself, the manifest
  and any earlier output;
- the exposed stratum went from three accounts to five;
- after the two final audits: the reference `ref_cash_payout`, S2a, the variants on the pairs the chain
  transfers do not settle alone and on the pairs without a published result, the count of counterparties the
  archive lacks, the guard on the order of the three commands, the reading of every truth row before scoring,
  the procedure for an interrupted run, the scan of short forms of addresses, and the declarations of the
  published files.

## Amendments

None at freeze.
