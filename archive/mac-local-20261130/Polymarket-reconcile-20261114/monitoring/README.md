# phi_monitor

Read-only surveillance of public Polymarket activity. It watches every fill of the exchanges on Polygon, notices when a
quiet, low-priced outcome is suddenly bought up, works out who did the buying, and writes an alert that states its reasons.

It holds no key and no account, signs nothing and sends no order. It needs Python 3.10 or later and nothing else.

An alert is a reason to look. It describes a pattern of trades in public data. It never says who a trader is, and it never
says that a trader knew anything.

## Run it

```sh
cd monitoring
python3 -m phi_monitor doctor                                   # checks each source and the on-chain decoder
python3 -m phi_monitor run --db ~/phi_monitor.sqlite            # runs until stopped (Ctrl-C); safe to restart
python3 -m phi_monitor status --db ~/phi_monitor.sqlite
python3 -m phi_monitor alerts --db ~/phi_monitor.sqlite
python3 -m unittest discover -s tests -v                        # offline tests
```

`run --minutes 30` stops by itself; `run --once` does a single pass. Everything is kept in the one SQLite file given by
`--db`. Stopping and restarting loses nothing: the position in the chain and every page already read are checkpointed
with the rows they produced. After an outage the missing blocks are read, 600 at a pass, and the lag is written to the
journal while it lasts. (Until 14 November 2026 an outage of more than 45 minutes was skipped whole.)

To replay a past market in the order things happened:

```sh
python3 -m phi_monitor backtest --db /tmp/nobel.sqlite \
    --token 75406677405586796507165996816755205915219135539748390183994296030461533919844 \
    --start "2025-10-09 12:00" --end "2025-10-10 09:00"
python3 -m phi_monitor replay --db /tmp/nobel.sqlite            # same result again, from stored rows, no network
```

## What it does, step by step

| Step | Source | What is kept |
|---|---|---|
| Watch | Polygon `eth_getLogs` on the three exchange contracts, `OrderFilled` | every fill: wallet, token, side, shares, cash, price, block, transaction |
| Trigger | the fills just stored | a candidate when a buy of 100 USD or more prints at three times a low reference price |
| Resolve | Gamma `markets?clob_token_ids=` and `events/slug/` | the market, its two tokens, its tags (sports matches, price ladders and similar are dropped) |
| Confirm | CLOB `prices-history`, 10-minute points | the official rule: 6-hour median at 0.15 or less, then three times that and at least 0.10 more |
| Tape | data API `v2/trades?condition=...&taker_only=false` | every buy and sell of that market since just before the move |
| History | data API `v2/activity?user=...&end=...` | what the leading buyer had done strictly before its first buy |
| Funding | Polygon logs of USDC, USDC.e and pUSD received by that wallet | who paid it in the 72 hours before, described by behaviour only |
| Alert | the local store | one record with reasons, transaction hashes and the other explanations to rule out; one journal entry |

The decision itself (`detect.evaluate`) reads only the local store, and only rows dated at or before the time it is asked
about. Run it again on the same store and it gives the same answer; `replay` does exactly that.

## Alert levels

| Level | Meaning |
|---|---|
| `LONELY_THIN` | one wallet supplied at least half of the buying in the first 15 minutes of the move, and that wallet had traded two markets or fewer before |
| `LONELY` | the same concentration, by a wallet with a trading history |
| `THIN` | a wallet with almost no history led the buying, but supplied less than half of it |

A move bought by many established wallets raises nothing: that is what public news looks like on the tape.

When a second wallet of the same event was paid by the same plain key, the alert lists it under `cluster`. Only a direct
transfer from a key with few transactions counts. A bridge, a contract, an exchange hot wallet or any key with a
thousand transactions or more is a service used by many people and is never treated as a link between two accounts.

How often each level was followed by a win, and how that compares with the price at the time of the alert, is measured
in [BACKTEST_RESULTS.md](../BACKTEST_RESULTS.md) and [PATTERN_RESEARCH.md](../PATTERN_RESEARCH.md). Those rates describe a
class of trades over a past period. They are not the probability that a given account is informed.

## What was measured about the sources

Measured on 13 November 2026; details and limits in [LIVE_DETECTION.md](../LIVE_DETECTION.md).

- One `OrderFilled` log is one row of the data API (`taker_only=false`): identical wallet, token, side, size and price on
  every transaction compared. The `doctor` command repeats that comparison.
- Reading the chain every few seconds sees every fill, about 2.5 seconds after its block.
- The data API answers from a 5-minute cache. Polled plainly, its global trade feed showed about one fill in six.
- The public market WebSocket carries prices and sizes but no wallet. The authenticated user channel shows only one's own
  orders and is not used here.

## Limits

- The pattern covers Yes/No markets whose outcome is not produced in public view. It is not validated: on 570 unselected
  price ignitions its alert named the winning side no more often than the price did
  ([BACKTEST_RESULTS.md](../BACKTEST_RESULTS.md)). Match-level sports, price ladders, weather and counting markets are
  excluded on purpose.
- A market is examined when a buy prints far above its recent prices. A slow accumulation that never moves the price
  raises nothing.
- Wallet history comes from the data API and is capped at the last 500 rows before the buy.
- Funding is read one hop back, on Polygon. Money that arrives through a bridge or an exchange is marked as such and its
  origin is left unknown.
- There is no ground truth about private information. No precision or recall "on insiders" exists, and none is claimed.
- The monitor only sees what happens while it runs. A Mac that is asleep collects nothing.
- Public RPC endpoints can fail or throttle. Calls fall back across several endpoints; a failed pass leaves the checkpoint
  where it was and is retried.
- The cash of a fill is before the taker fee.
- The monitor follows one mechanism, a quiet price lifted by one wallet. Large purchases that do not move the price,
  funding links and bets out of a wallet's character are followed by [phi_engine](phi_engine/README.md), which reads
  the same chain feed.

## Changes of 14 November 2026

Found by an audit on a copy, each re-derived by a second reader
([findings](../research_notes/realtime-intelligence-2026-11-14/SYSTEM_AUDIT.md)), each with a test:

- the third exchange (ExchangeV3 of Polymarket Protocol V2) is read;
- a fill held both from the chain and from the data API counts once;
- an outage is caught up instead of being skipped;
- an excluded kind of market stays excluded after its token is known;
- an empty answer about a wallet that has just traded is a failed source, not a wallet without history;
- a log that cannot be decoded, or an unexpected error, is journaled and no longer stops the monitor;
- prices are asked again only when a new 10-minute point can exist, and new candidates are no longer kept waiting by
  old ones.

## Changes of 15 November 2026

An independent review of the six files changed the day before, with a test for each point
(`tests/test_monitor_regressions.py`, run against the version before, the version after and the corrected one):

- the rows of one second keep their chain order in the de-duplicated tape: the price at the alert is again the price of
  the last buy (it could be another row's);
- candidates whose source keeps failing no longer hold the places of the oldest, so a new candidate is still looked at;
- a buyer of exactly 1,000 USD is followed (the product shares x price could come back one float step under it);
- `run --once` returns 1 after a pass that ended on an unexpected error (after a source error it returns 0, as on the
  main branch: nothing moved, the next pass resumes);
- the chain checkpoint moves only over blocks proven read, with the reader that `phi_engine` uses
  (`phi_monitor/chain.py`, `proven_logs`): a node that is behind used to move it past blocks it had not served;
- a log that cannot be decoded is journaled whole (its block and its raw content), whatever the error.

Still true, and tested as such: a permanent programming error is journaled at every pass without any backoff; a
candidate whose source always fails never expires; the public-profile read does not treat an HTML page as a failed
source.

A second review the same day, by two reviewers who had not seen those fixes, attacked the corrected engine on crash
consistency and on the proof of coverage. Each point below failed a test of theirs on the version before
(`tests/test_review_crash.py`, `tests/test_review_coverage.py`, now regression tests) and is fixed:

- an alert file that cannot be written (a full disk) no longer stops the evaluation: the alert is a row of the store,
  every later pass tries the file again, `status` ends with 1 meanwhile, and the failure is journaled once an hour
  (`alert_file_error`);
- an alert row whose body cannot be read is filed under its id as stored, instead of stopping every start;
- a programming error during an evaluation is shown on the line of the pass (`EVALUATION ERRORS`), not as waiting;
- an outage of the catalogue no longer counts towards giving up a token it does not know, and an answer of an
  unexpected shape is refused for that token alone instead of holding back every entry;
- `verify` no longer accepts a whole line of the alert file that carries no hash;
- a log whose values the store cannot hold (a log index of 2**64, a hash that is a list) is quarantined instead of
  stopping the feed;
- a clock that steps back can no longer date a purchase before the last evaluation, which hid it;
- the alerts that an evaluation committed before it raised are returned and printed;
- the window read one hop behind a key that paid a wallet must show that payment, so a node that is behind postpones
  the entry instead of reading as "nobody paid that key";
- `phi_monitor` no longer freezes the funding of a range that ends less than 2,400 blocks (an hour) under the head: a
  node that is behind could have answered it short (shortcut: no proof by a log, the range is read again at each look);
- a chunk that every node refuses is read again as its first block alone instead of stopping the feed for ever, an
  endpoint that just timed out or refused for load is asked last for 60 seconds, and no range wider than 600 blocks is
  asked.

The same reviewers also attacked, without breaking them, the claims that every fill is counted once whatever node
answers each request, that a log outside the range never moves the proof, and that headers and logs from two nodes
never prove a block the logs node lacks. Their `Assumption` tests pass and say what the proof cannot see: a node that
cuts its answer inside a block, or answers an empty list for an unknown hash, would still pass unread blocks (the four
public endpoints refused an unknown hash on 14 November 2026; an answer cut inside a block was not measured).

A counter-review by another model closed the day: GPT, through the Codex CLI, in sessions without any tool, reading the
corrected code and trying to break what it claims (Grok was asked first and had no usage left). It made thirteen
findings on the code. Each was first reproduced by a test written by a reviewer that did not write the fix
(`tests/test_counter_review_*.py`, now regression tests), then corrected:

- the first start of `phi_engine` writes its first block with the journal entry that names it: a start that died
  before its first chunk used to resume from a later block and leave the ones in between unread;
- an alert file that cannot be written no longer stops `phi_engine run` at its start either;
- a line of the alert file cut short by a crash carries no hash, so an edit of the line before it passed the
  verification: the whole line that follows a torn one now also carries the hash of the last whole line before it;
- the fills that wait for a token the catalogue does not know come back by turns: more than 400 of them used to hold
  back every later one, for up to two hours;
- `phi_engine run --once` ends with code 1 after a pass that failed;
- the public history of a wallet must show the transaction of the entry and of every later purchase the feed stored
  (the data API names the transaction of each trade, measured on 15 November 2026): matched by time, the row of one
  purchase passed for another made in the next block, and the class of the heavy buyer could be missed;
- blocks proven read without any fill move the time the feed has read to, so an entry closes after 24 hours of
  chain even when the exchanges are silent;
- a log that a node reports as removed is no proof that its block was read, nor that an answer reaches an entry;
- `phi_monitor` asks the head before it writes the funding rows, not inside their transaction, and asks the funding
  of the initiator again before it records an alert: a request that failed between the baseline and the funding
  used to leave the alert without the money its initiator received;
- the de-duplicated tape keeps the copy read from the chain, at its place in the block and with its exact cash, and
  adds a copy of the data API only where the API holds more rows: with a partial API copy, rows A, B, A of one second
  came back A, A, B, and a buyer of exactly 1,000 USD was missed (the API rounds the price to six decimals).

One finding is left as it is: `phi_monitor run --once` ends with code 0 after a source error. That is the behaviour of
the main branch, and it stays tested as such.
