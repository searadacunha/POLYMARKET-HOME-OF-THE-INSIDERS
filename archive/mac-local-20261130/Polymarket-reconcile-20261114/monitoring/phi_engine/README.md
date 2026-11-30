# phi_engine

Live surveillance of large purchases on Polymarket, from public data only. It follows each purchase through the steps
that can be observed: the funding of the wallet, the accumulation, the wallets paid by the same key, and it writes an
alert when a step fixed in advance is met.

It holds no key and no account, signs nothing and sends no order. It needs Python 3.10 or later and nothing else.

An alert is a reason to look. It describes trades and transfers. It never says who a trader is, and it never says that a
trader knew anything. What each kind of alert was worth on two years of markets is measured in [the study of 14 November
2026](../../research_notes/realtime-intelligence-2026-11-14/RESULTS.md), and every alert carries that result: no class
was shown to win more than its price, every alert is EXPLORATORY, and the interval it quotes is that of its class alone,
not corrected for the 63 comparisons of the study.

## Run it

```sh
cd monitoring
python3 -m phi_engine doctor                             # sources, decoder, and that no unknown exchange is trading
python3 -m phi_engine run --db ~/phi_engine.sqlite       # runs until stopped (Ctrl-C); safe to restart; --once: one pass, code 1 if it failed
python3 -m phi_engine status --db ~/phi_engine.sqlite
python3 -m phi_engine audit-collection --db ~/phi_engine.sqlite  # read-only ledger, coverage and projection reconciliation
python3 -m phi_engine alerts --db ~/phi_engine.sqlite    # --json, --class NAME, --last N
python3 -m phi_engine journal --db ~/phi_engine.sqlite   # lags, unknown exchanges, entries left without an answer
python3 -m phi_engine quarantine --db ~/phi_engine.sqlite  # logs that could not be decoded, kept whole; --replay reads them again
python3 -m phi_engine replay --db ~/phi_engine.sqlite    # every alert again, from the rows kept with it
python3 -m unittest discover -s tests -v                 # offline tests
```

Everything is in the one SQLite file given by `--db`. Alerts are also appended to `<db>.alerts.jsonl`, one JSON object
a line, each line carrying the hash of the previous one. A second `run` on the same file is refused by a lock.

## After a crash, a lagging node, or a log it cannot read

- **The checkpoint moves only over blocks proven read.** A node that is behind answers a range of blocks up to its own
  head and says nothing, and the finalized block and the logs can come from two nodes at different heights (one public
  endpoint was 238 blocks behind the three others on 14 November 2026). An empty answer therefore proves nothing. A
  block counts as read when the answer shows a log of that block or of a later one, or when its own logs were asked by
  its hash, which a node that does not hold the block refuses. A log that a node reports as removed proves nothing.
  Otherwise the checkpoint waits under it. The first start writes its first block with the journal entry that names
  it, so a start that dies before its first chunk resumes from that block. When 20 blocks
  show no fill, wider ranges are asked (up to 600 blocks): the next fill proves the silence before it. Blocks are read
  one by one by their hash only when no range shows anything, 40 a pass at most. The same reader serves `phi_monitor`
  (`phi_monitor/chain.py`, `proven_logs`).
- **The money a wallet received is read the same way.** The query for the transfers received before an entry also asks
  for the wallet's own fills, and the answer must show the entry itself, not reported as removed; the window before a deposit paid by a contract
  must show that deposit. An answer cut short by a node that is behind postpones the entry instead of reading as "no
  money received". One hop behind a key that paid the wallet, the answer must show that payment.
- **A log that cannot be decoded is kept whole** in the `quarantine` table, in the same transaction as the checkpoint
  that passes it. When the decoder has learnt its shape, `run` reads the quarantine again at its next start (or
  `quarantine --replay`): the fill is then counted and kept as a fresh one would be, once.
- **Every alert of the store is in the alert file once.** The alert row is committed first and its line appended
  afterwards. `run` compares the two at every start, and every pass does when the store holds more alerts than the
  file is known to hold: lines that a crash or a full disk left out are appended, a line cut short stays and is closed
  (the chain of hashes goes over it: the whole line that follows carries its hash and, since a torn line carries
  none, the hash of the last whole line before it), a line whose id the store does not hold is counted and never
  deleted. `status` shows all three and ends with code 1 while a line is missing or the chain is broken. A file that
  cannot be written stops nothing, at a start as in a pass: the next passes try again, and the failure is journaled
  once an hour (`alert_file_error`).
- **One failure does not stop the queue.** A token that the catalogue refuses waits alone, and when the catalogue
  itself fails no other token is asked in that pass; the time of an outage of the catalogue does not count towards giving
  a token up. The fills that wait for a token come back by turns, 400 a pass, so none waits behind the others. An entry
  whose sources answer in an unexpected shape is postponed, journaled (`entry_error`, then
  `entry_unavailable` when it is given up) and the others are evaluated; any other error of an evaluation is shown on
  the line of the pass (`EVALUATION ERRORS`). A chunk of blocks that every node refuses is read again as its first
  block alone, and an endpoint that just failed for load is asked last for 60 seconds.
- **A purchase is not lost because a source is late.** When the feed has stored a later purchase of a watched wallet
  that its public history does not show yet, the entry is read again later instead of being marked as seen. The
  purchases are matched by their transaction, which the data API gives for each trade (measured on 15 November 2026):
  two fills of one order are often one block apart, and times cannot tell them apart. An entry is closed when the feed
  has read 24 hours of chain after it, with or without fills in the last blocks, not when the clock says so: after an
  outage, what the catch-up stores is evaluated first.

## What it does

| Step | Source | What is kept |
|---|---|---|
| Fills | Polygon `eth_getLogs`, `OrderFilled` of any emitter, up to the finalized block | every decoded event and its original RPC log are archived in `collected_fills`; `fills` selects registered exchanges for analysis; unknown emitters remain archived with an exclusion reason |
| Entry | the fills just stored | the first BUY fill of 1,000 USD or more, at 0.90 or less, of a wallet on a side of a market, up to the end of the day after the scheduled end date, on a market whose outcome is not produced in public view |
| Market | Gamma `markets?clob_token_ids=`, then `position_ids=` for protocol V2 markets, and `events/slug/` | question, outcomes, tags, family, scheduled end; the outcome ids are read from `positionIds` when `version` is `v2` |
| History | data API `v2/activity` with deposits | the wallet's newest 1,000 rows, slim, with no profile field |
| Money received on chain | Polygon logs of USDC, USDC.e and pUSD sent to the wallet, kept by their block time, strictly before the entry | for a thin or dormant wallet with no deposit row in the 24 hours (the activity listing names only some ways of funding: about a quarter of the new wallets of August 2026 show none), and over 30 days for the age of `R1`; the day is read in slices of 9,000 blocks from an endpoint that caps ranges at 10,000, the 30 days in one call from the endpoint that accepts it |
| Funding | Polygon receipt of each deposit of the 24 hours before; logs of the collateral tokens when the payer is a contract | the apparent payer, what the wallet received in the 10,000 blocks before, and one hop behind a pass-through key |
| Links | the store | the plain keys behind the deposits of each wallet, with the transaction |
| Alert | the store | one record per class met, with its evidence and with what the class was worth out of sample |

An entry is watched for 24 hours: one class is met only when the wallet keeps buying. The history is read again when
the wallet buys more of the same side.

## Classes

The definitions are those of the frozen study, and the same file computes them here and there (`asof.py`).

| Class | Met when |
|---|---|
| `C1_FRESH_FUNDED_BET` | a wallet with almost no history (at most 2 other markets, 50 trades, fewer than 1,000 rows) got a deposit, or collateral on chain from outside Polymarket's contracts, in the 24 hours before its first large purchase |
| `C2_DORMANT_REACTIVATION` | the same, for a wallet whose last trade on another market is 60 days old or more |
| `C3_OUT_OF_CHARACTER` | the fill is 10 times the median of at least 20 earlier trades spread over at least 7 days, and larger than all of them |
| `C4_COFUNDED_GROUP` | a plain key behind a deposit of the wallet is behind a deposit of another wallet that entered the same event in the 7 days before |
| `C5_RECURRENT_FUNDER` | a plain key behind a deposit of the wallet was behind a deposit of a wallet that entered a different event at least 7 days earlier |
| `C6_QUIET_FRESH_LOW` | `C1`, nobody else traded 1,000 USD on the market in the 6 hours before, and the price is 0.50 or less |
| `C7_HEAVY_NEWCOMER` | `C1`, and the net buying of the side reaches 10,000 USD within 24 hours: the alert is the fill that reaches it |
| `R1_S_FRESH_REPLICATION` | wallet 48 hours old or less (age = first inflow of collateral, as pre-registered in phase 8: the earlier of its first activity row and the first transfer it received in the 30 days before) and at most two earlier large fills; not evaluated when the wallet has more than 1,000 rows (its first row is then not read) |
| `M1_RARITY_TOP1` | the rarity score is in the top 1 % of the reference population (against `reference/rarity_discovery.json.gz`, the discovery population of the study) |

A plain key has no code, no public name tag, fewer than 1,000 transactions, and has paid at most 10 wallets known to
the store. A contract, a tagged address or a busy key is a service used by many people and never links two wallets.
When the tags cannot be read, the address is kept out: unknown is never a link.

## An alert

Five parts, always.

- **MARKET**: question, side, price paid at the alert, family, scheduled end, identifiers.
- **WALLETS**: the wallet, what it bought, its deposits with their apparent payer and what kind of address that is,
  the plain keys behind them, and the linked wallet for the group classes.
- **ANOMALY**: what is unusual, in a sentence, then separate readings: the wallet against its own past, its funding,
  the wallet against the other traders of the market, the timing, and the rarity score with its parts. Then other
  explanations to rule out. There is no single score and no probability.
- **EVIDENCE**: the fills with transaction, log index and block; the receipts of the deposits with a hash of what was
  read; what the data cannot say (history capped, tags and transaction counts read at the time of the alert).
- **VALIDATION**: the verdict of the frozen study for this class, with its numbers, or `EXPLORATORY`. The 95 % interval
  is that of the class alone; `NOT_SUPPORTED_EFFECT_EXCLUDED` is the frozen label, and over the 63 comparisons it holds
  for C1, R1 and B2 only.

## What it refuses to conclude

- A wallet whose history does not show the entry yet is not "a wallet without history". The data API is a few minutes
  behind the chain: the entry waits and is read again, up to about an hour, then is journaled as left without an answer.
- A receipt that a node does not serve is not "no payer". The entry waits.
- A token the catalogue does not know yet is asked again later, and never holds back the fills behind it.
- A combinatorial position of Protocol V2 (several outcomes in one token) is not a side of a market: counted apart.
- A fill on a contract outside the registry cannot be read at all: a periodic query without any contract name finds
  such a contract and journals it as `unknown_exchange`.
- After an outage nothing is skipped: the blocks are read, 600 a pass, and the lag is journaled while it lasts.

## With the order-book collector

The engine sees who trades and not the books; `monitoring/livecollect` sees the books of a list of markets and not who
trades. `python3 -m phi_engine priority --db FILE --out markets.json` writes the markets where entries were opened in
the last hours, in the format the collector takes as `--markets`. A second collector started on that file, in its own
folder, follows the books where something is happening. Nothing starts it automatically.

## Limits

- Fills under 1,000 USD open no entry. A purchase split into small fills is seen only through the wallet's history,
  once a larger fill has opened an entry.
- The history of a wallet is its newest 1,000 rows. Above that, the wallet cannot be "thin", and "larger than every
  earlier trade" means every trade among those rows.
- Tags and transaction counts of a payer are read when the alert is built, not as of the trade.
- Funding is followed on Polygon. Money that arrives through a bridge or an exchange stops there.
- The engine only sees what happens while it runs or what it catches up afterwards. A Mac that sleeps is behind, and
  says so in the journal when it wakes.
- There is no list of informed accounts anywhere. No precision or recall "on insiders" exists, and none is claimed.
- The study keeps a market only if its volume reached 10,000 USD and its event 50,000 USD, volumes read after the close.
  The engine applies no volume floor (it cannot know the final volume), so its alerts include markets outside the
  study, and the validation they carry describes the study's universe. The direction of that selection was not
  measured ([RESULTS.md](../../research_notes/realtime-intelligence-2026-11-14/RESULTS.md), deviations).
- An alert is never earlier than the public data API: the engine reads only finalized blocks and evaluates an entry
  once the wallet's activity shows it. Measured on 14 November 2026 over 15 minutes (340 fills of 1,000 USD or more),
  the API without its cache showed a large fill a median 3.1 s after its block; the engine stored it after 7.7 s
  polling every 8 s, 4.1 s polling every 2 s. The plain listing a bot reads is cached and was 175 s behind the engine
  (`research_notes/realtime-intelligence-2026-11-14/LIVE_RUN.md`).
- No binary or negative-risk market of protocol V2 had traded on chain by 14 November 2026: their fills and the
  `position_ids` lookup are tested on synthetic data only.
- The read of logs names no contract, which one public node (publicnode) refuses; the others are tried in turn.
- The proof that a block was read rests on two behaviours of the nodes: a node that serves a block holds every block
  under it, and a node asked for the logs of a block hash it does not hold refuses instead of answering an empty list
  (measured on the four endpoints on 14 November 2026,
  `research_notes/realtime-intelligence-2026-11-14/data/engine_coverage_proof_20261115.json`). A stretch of more than
  600 blocks without any fill on the three exchanges is crossed 40 blocks a pass; when no endpoint answers by hash,
  the checkpoint waits at the last fill until a later one is read. Nothing is skipped in either case.
- With several slices of 9,000 blocks, only the slice that holds the entry is proven to reach it; the older slices are
  hours older than any lag measured.
- A history that names no transaction for its trades is checked by time instead, within one block: a purchase made in
  the next block can then pass for the one before it. The data API named the transaction of every trade on 15 November
  2026; this path is what remains if it stops.
- An entry given up after its last wait (`entry_unavailable`, about 68 minutes of failures) is not read again by
  itself, even when its sources come back: it stays in the store with its reason, and the line of the pass counts it.
- A replayed log opens an entry like any fill, but an entry already opened for the same wallet and side keeps its
  own, later, time.
- Small fills are archived even before an entry exists. Opening an entry also selects its wallet's collected fills
  from that entry's block/log index onward, including other chunks and delayed catalogue resolution. Entry insertion,
  context selection and queue removal commit together. Identical event replays do not increase coverage; conflicting
  observations with the same transaction/log index stop the batch without advancing its checkpoint.
- `audit-collection` checks raw hashes, selected contents, unique-event coverage and pending references. Each decoded
  event retains its selection decision; undecodable events remain in quarantine. This checks local conservation, not
  the completeness of an RPC provider's answer. A log omitted by every provider is not detectable from local counts.
- Collection storage now grows with **all** received events, including small fills and unknown emitters. No automatic
  deletion is performed. Existing databases retain their old coverage as a recorded baseline: discarded historical
  fills cannot be recreated from aggregate counts, and full event tracing starts at `collection_origin.block + 1`.
# Receipt durability and migration (16 November 2026)

Database-backed `watch` and `sentinel` calls now persist each parsed RPC result
before filtering logs, decoding fills or fetching timestamps. `received_logs`
holds each distinct raw payload once; `source_reads` and `read_logs` retain the
request, response hash and ordered occurrences, including repeated responses.
These receipt commits are separate from the atomic processing/checkpoint commit.
A failed decoder, conflicting fill or missing timestamp leaves the receipt on
disk and the chain cursor unchanged. A later read can process it without counting
the same `(transaction hash, log index)` twice. Hash case does not change identity.

`audit-collection` reports receipt integrity and `pending_watch` separately from
validated fills, quarantine and sentinel-only observations. Exit 1 means the
audit is incomplete or inconsistent; exit 2 means it could not be performed.
A retained but unproven log is not silently classified as processed. The audit
does not establish that an RPC provider returned every on-chain event. Diagnostic
calls without a database, HTTP wire bytes and enrichment API responses are outside
this receipt ledger. Process death before the first durable receipt commit, disk
failure and dishonest provider responses cannot be repaired by local deduplication.

Migration adds tables and indexes; existing rows and historical counts are kept.
Old observations lost before installation cannot be reconstructed from aggregate
coverage. The ledger states its collection boundary explicitly. WAL now uses
`synchronous=FULL`: each commit requests synchronization, with extra I/O and
latency. Storage grows with unique payloads, decoded fills, selected context and
every read occurrence. No automatic pruning is introduced. Before production,
make a SQLite-consistent backup, allow space for WAL and indexes, migrate a copy,
compare old rows and run the audit. `scripts/measure_phi_storage.py` measures two
explicitly synthetic workloads; it is not a production capacity or detection test.
