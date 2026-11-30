# Recycled funds among the 108 benchmark accounts

**Question.** Among the 108 accounts of `investigations/ledger-benchmark-20261128`, does money withdrawn from one account fund another, directly or through one personal address?

**Result: zero cases.** No withdrawal of one account funds another, either directly or through a personal key. This is a result, not a failure of the run: all 108 accounts were read and none raised.

## Method

`verify.py` reads the published inputs of the benchmark. It does not copy them: `inputs.json` lists the 415 files with their SHA-256, and every hash equals the one in the benchmark's `data/MANIFEST.json`. The files are:

- `collateral_full/`: every collateral transfer of each account;
- `counterparties/`: the state of each counterparty;
- `api_rows/`: activity rows, published in their frozen form for 91 accounts (the other 17 are published as copies with a display-name field emptied, under the benchmark's `results/redacted_inputs/`, which this script does not read);
- `chain_rows/`: outcome-token transfers.

For each account, the script builds the cash flows with the working-tree `phi_forensics.funding.cash_flows`, the way `sources/code/run_20_flows_links.py` does. It uses the whole collateral window, and each counterparty is classified from its archived state. The trading transactions are those of the activity rows plus every transaction that moved the account's outcome tokens. This second source is a departure from the benchmark: it covers the 17 accounts whose frozen activity rows are not published. The script then runs `funding.recycling` once, on all 108 answers.

A withdrawal of A explains a funding of B in two cases:

- **Direct transfer.** The withdrawal and the funding are the same log: a withdrawal of A and a deposit of B. The grade is `TRANSFER_DEMONSTRATED`.
- **One intermediary.** A paid an address P, and P later paid B. P must be a personal key: not an account of the set, and not a service under `cluster.is_service`. Services are contracts, labelled services, protocol contracts, mints, keys with a nonce of 1,000 or more, keys of unknown kind, and any address that pays or is paid by more than ten accounts of the set. The funding must come strictly after the withdrawal (block, then log index), and within 30 days. The path is graded:
  - `PATH_TIGHT` when the funding came within a day and the two remaining amounts agree within 1 %;
  - `PATH_LOOSE` otherwise.

Each withdrawal is spent once. Pairs are taken direct first, then by shortest delay. A pair explains at most what is left of the withdrawal and of the funding. Payments under 1 USDC are ignored.

## Result in numbers (`summary.json`)

| | |
|---|---|
| accounts read, cash flows built | 108, 108 (no failure) |
| deposits, withdrawals of at least 1 USDC kept by cash_flows | 1,259, 3,720 (all sizes) |
| withdrawals paid to another account of the set | 0 |
| withdrawal-funding pairs through a service, refused | 1,952 |
| reported cases (`cases.csv`) | **0** |
| control: every counterparty taken for a key, fan-out rule kept | 43 paths (42 loose, 1 tight), all through 6 contracts |

Four addresses that at least one account reads as a personal key touch two accounts or more. Three of them only paid accounts, or were only paid by them. The fourth, `0xdc9c35bf…cad`, was paid by 24 accounts and paid 5. It is a service for two separate reasons: other accounts read it as a key with a long history or of unknown kind, and it touches far more than ten accounts. The function treats an address as a service as soon as one account's reading says so.

The control shows what the class rule removes. Without it, 43 paths would be reported. Every one goes through a contract that is not in the label list, and one such contract touches 9 accounts. A contract cannot be a personal intermediary, so the zero result follows from the data and is not an artefact of the threshold.

## On-chain check

There is no reported case, so there was no transfer to check with `phi_forensics.evidence.verify_transfer`. No node was queried.

## Limits

- The fan-out is counted inside these 108 accounts only. A key that pays thousands of wallets elsewhere but two accounts here would pass the fan-out rule. The nonce rule (1,000 or more) is the only guard against that.
- A path shows that P was paid by A and paid B. It does not show that the same money continued, and no case would say who controls either account. Collateral tokens count at par.
- The intermediary's own transfers are not read. A path is seen only through the transfers of the two accounts, so money that went through P to an address outside the set and back is not followed. Neither is any path with two intermediaries.
- The cohort was selected for one shared payment route, the commingled ChangeNOW route. Shared funders are therefore expected, and they are services.
- 34 counterparties are missing from the archive (collected before commit 5e94ab8, as the benchmark notes). They are of unknown kind and so can never be intermediaries.
- The 17 accounts whose frozen activity rows are not published rely on chain token transfers to recognise trades. A trade transaction that moved no outcome token of the account, and that pays an outside address, would be read as funding.
- `verify.py` reproduces the table from the inputs. It does not show that the inputs are what the chain holds.

Run `python3 -B verify.py` from anywhere. It exits 1 if an input hash or an output differs.
