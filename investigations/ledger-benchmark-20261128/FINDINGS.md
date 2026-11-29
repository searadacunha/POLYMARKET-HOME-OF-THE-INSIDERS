## F-001 | CONFIRMED | On 93 held-out accounts the exact mode of phi_forensics is within one cent of the on-chain ledger on 47,503 of 47,504 resolved pairs, and the frozen verdict is EXACT_MODE_VALIDATED_OUT_OF_SAMPLE
- Sources: sources/results.md ; sources/derived/test/verdict.json ; sources/derived/test/summary.json ; sources/analysis_plan.md ; sources/PROTOCOL.lock
- Method: Protocol frozen before any held-out row was scored; one run of three frozen commands on archived inputs; verdict rule H1, H1a and H2 on the primary set, compared on whole counts; two reproductions from fresh copies, outputs identical byte for byte; every figure recounted by an independent audit.
- Limits: An acceptance check on one cohort of small accounts paid through one route, in one period, not a statement about other wallets. The pooled share weighs an account by its pairs (Kish effective number 6.5). On about 62 % of the primary markets the exact mode adds the same chain transfers the truth adds, so agreement there tests the list of transactions and the payout. The truth was built by the same author with separate code. Thresholds were chosen after the development figures. What the run can exclude: with one failing account in 93 the exact one-sided 95 % bound on the failure rate per account is 5.0 %, accounts taken as independent; the verdict rule would still have held with four failing accounts (closing audit of 2026-11-29, results/closure_audit_20261129.md).
- Links: none

## F-002 | CONFIRMED | Every wrong figure of the exact mode in the run sits in the six accounts that blind audits had named before the freeze, in the predicted numbers: 147 pairs with wrong holdings, 3 more and 1 wrong result
- Sources: sources/results.md ; sources/analysis_plan.md ; sources/derived/test/pairs.jsonl.gz
- Method: Defects D1 and D2 were found by reading the code and counting archived inputs, written into the frozen plan with their expected counts and accounts, and left in the evaluated commit; the generated results compare prediction and observation.
- Limits: The match is in counts and accounts. The pair lines do not record the cause of a wrong figure. The predictions used counts of the held-out accounts' inputs, never the truth.
- Links: none

## F-003 | CONFIRMED | Two strict checks fail as predicted: holdings are equal on 4,186 of the 4,331 pairs where the chain holds something, and 1 account of 93 has a wrong figure without a warning
- Sources: sources/results.md ; sources/derived/test/verdict.json
- Method: Checks S4 and S2a of the frozen plan, declared before the run knowing predictions D1 and D2, reported and not in the verdict.
- Limits: On all pairs with a known market the holdings check holds at 47,418 of 47,566, a figure diluted by the pairs where nothing is held: a method that lists no holding scores 43,235. The one wrong figure without a warning is off by 74.42.
- Links: none

## F-004 | CONFIRMED | With API amounts only the package is within one cent on 46,414 of 47,504 resolved pairs, the same pairs as a simple tracker that adds cash and values what is left at payout, and 1,088 of its 1,090 wrong figures carry a warning
- Sources: sources/results.md ; sources/derived/test/summary.json
- Method: Methods phi_api and ref_cash_payout of the frozen plan on the same archived inputs; the two sets of exact pairs were compared pair by pair by the audit of the results.
- Limits: The warning is broad: 9,931 warned pairs are exact. The reference methods are written from their one-line definition and are not the code of any project.
- Links: none

## F-005 | CONFIRMED | The exact mode is within one cent on 1,089 of the 1,090 resolved pairs that the best simple reference does not have
- Sources: sources/results.md ; sources/derived/test/verdict.json
- Method: Check H5 of the frozen plan against the reference with most exact pairs, ref_cash_payout, with the same count against each of the four references.
- Limits: Reported, not in the verdict. The pairs concerned are mostly markets where API sizes are gross of a fee taken in shares; they are 2.3 % of the resolved pairs of this cohort.
- Links: none

## F-006 | SUPPORTED | The deposits and withdrawals the package rebuilds agree with the ledger within one cent for 100 of 103 accounts
- Sources: sources/results.md ; sources/derived/test/flows_links.json
- Method: Check H6 of the frozen plan: funding.cash_flows over the whole window against the non-trading cash of the truth's account table.
- Limits: The funding rule and the comparison formula were fitted on the development accounts, and funding amounts by service had been published for every cohort account before. Reported, not in the verdict.
- Links: none

## F-007 | UNRESOLVED | Wallet links have no truth in this cohort: with no label the package joins 49 pairs of wallets, none through an address its registry names as a service, and the joined pairs were not reviewed
- Sources: sources/results.md ; sources/derived/test/flows_links.json
- Method: Check H7 of the frozen plan, next to the naive rule that links two wallets paid by one address (3,236 pairs of 5,253).
- Limits: The check judges one failure only, a named service taken for a person. The cohort was selected for a shared payment route, so a common payer is expected. 34 counterparties were not in the archive and were answered as unknown, which can only hide a join.
- Links: none

## F-008 | CONFIRMED | Five held-out accounts were scored apart because a result of theirs had been displayed before the freeze, and on the primary pairs that have no older published result the exact mode is within one cent on 45,751 of 45,751
- Sources: sources/results.md ; sources/analysis_plan.md ; sources/code/exposed_accounts.json
- Method: Exposure rule written before the split was scored; transcripts of the sessions scanned for the 108 held-out addresses; an older file of this repository publishes an API result per market for 30 primary accounts, handled by a declared variant.
- Limits: The scan cannot see a value shown without its address. The five exposed accounts are scored apart: 11,973 of 11,973 resolved pairs within one cent.
- Links: none

## F-009 | CONFIRMED | Run again offline from the files of this repository, the three frozen commands give the six outputs of the held-out run byte for byte
- Sources: scripts/recheck.py ; results/REDACTIONS.json ; sources/PROTOCOL.lock ; sources/derived/test/verdict.json ; sources/derived/test/pairs.jsonl.gz
- Method: Analysis made after the run, on 2026-11-29, outside the frozen plan and its registry. Every published frozen file is compared with the lock (739 of 989 are published); the 648 input archives of the 108 held-out accounts are the frozen files (631) or publication copies with the row field `name` emptied (17); the three frozen scripts run unchanged in a temporary folder and their outputs are compared with the published ones. Run on 2026-11-29 with Python 3.11, 3.12 and 3.14, and by continuous integration.
- Limits: A reproduction, not a second test: it shows that the published outputs follow from the published inputs and the frozen code. It does not show that the inputs are what the public sources returned. The freeze guard of the scripts is answered by the script's own check of the lock, and 17 archives are not the frozen bytes.
- Links: none

## F-010 | CONFIRMED | On the 108 held-out accounts the activity API lists 172,645 of the 172,765 chain transactions that move an outcome token, and the package had counted 117 of the 120 it does not list
- Sources: scripts/coverage.py ; results/coverage.json ; sources/derived/test/reports.json ; sources/analysis_plan.md
- Method: Analysis made after the run, on 2026-11-29, outside the frozen plan and its registry: a descriptive count, not a declared check. Recount from the published inputs alone: transactions of the raw token-transfer logs of each account against the transaction hashes of its activity rows; the count of unlisted transactions is compared, account by account, with the counter the package reported in the frozen run. The two counts differ in two accounts, by 3 transactions that happen 9 and 25 days after the account's last activity row.
- Limits: One cohort of small accounts and one period. The chain side is the transfer logs archived for the benchmark, not a second node. The 3 transactions the package missed are the ones defect D2 of the frozen plan predicted (block window of the evaluated version); the correction made after the run is not validated here.
- Links: none

## Missing to conclude

- Accounts unlike this cohort: large accounts, market makers, other periods, markets of the third exchange generation, neg-risk conversions.
- A truth built by another author, and the P&L code of other public projects run on the same inputs.
- A validation of the corrections made to the package after the run: the held-out accounts cannot serve again.
