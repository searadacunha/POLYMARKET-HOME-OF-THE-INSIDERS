"""Chain feed: every OrderFilled of every registered exchange, then the entries they open.

  watch     reads new blocks from the checkpoint to the finalized block, however long the engine was off. Nothing is
            skipped: a long outage is caught up over several passes, and the lag is journaled while it lasts. The query
            names no contract: unknown emitters are archived and counted, but excluded from the analysis projection.
            The checkpoint moves only over blocks proven read (read_fills), and a log that cannot be decoded is kept
            whole in the quarantine: replay_quarantine reads it again once the decoder knows its shape.
  sentinel  asks the chain for OrderFilled logs WITHOUT naming a contract, on a few blocks, and journals any emitter the
            registry does not know: a new exchange must never go unseen again.
  resolve   token -> market, outcome index, tags (Gamma). A token Gamma does not know yet is asked again later.
  entries   a BUY fill of 1,000 USD or more at 0.90 or less, on a market whose outcome is not produced in public view,
            before the end of the day that follows its scheduled end date: the first one of a wallet on a side of a
            market is an entry."""
import datetime as dt, json, time
from phi_monitor import chain, net
from . import collection, contracts, intake, store

GAMMA = "https://gamma-api.polymarket.com"
CONFIRMATIONS = 3
CHUNK = 20                      # blocks per eth_getLogs call
BY_HASH = 2 * CHUNK             # blocks a pass may prove one by one, two requests each: ten times the chain's pace at a pass every
                                # 8 s, and never a burst of requests when a node is behind or the exchanges are silent
# shortcut: a silence longer than chain.WIDE blocks is crossed BY_HASH blocks a pass, and when no endpoint answers a block by
# its hash it holds the checkpoint until a fill is read after it; upgrade with the bloom filter of the headers if a
# catch-up is ever seen waiting on it (journal: catching_up)
REJECT = (ValueError, KeyError, IndexError, TypeError, AttributeError)   # what a log of an unexpected shape raises
RETRY_UNKNOWN_S = 600           # a token unknown to Gamma is asked again after this long
UNKNOWN_EVERY_S = 3600          # an emitter outside the registry is journaled again after this long


def decode(log):
    """OrderFilled log -> fill dict. One log is one order being filled, seen from its owner; the taker's own order has the
    exchange as counterparty. Raises ValueError on an unexpected shape."""
    t, d = log["topics"], log["data"][2:]
    if t[0] != contracts.ORDER_FILLED or len(t) != 4 or len(d) < 64 * 4 or len(d) % 64:
        raise ValueError("not an OrderFilled log")
    w = [int(d[i:i + 64], 16) for i in range(0, min(len(d), 64 * 5), 64)]
    if w[0] not in (0, 1) or w[2] == 0 or w[3] == 0:
        raise ValueError(f"side {w[0]}, amounts {w[2]} and {w[3]}")
    cash, shares = (w[2], w[3]) if w[0] == 0 else (w[3], w[2])          # BUY: the order gives collateral and receives tokens
    return {"tx": log["transactionHash"], "log_index": int(log["logIndex"], 16), "block": int(log["blockNumber"], 16),
            "ts": int(log["blockTimestamp"], 16) if log.get("blockTimestamp") else None, "exchange": log["address"].lower(),
            "wallet": "0x" + t[2][-40:], "counterparty": "0x" + t[3][-40:], "token_id": str(w[1]), "side": "BUY" if w[0] == 0 else "SELL",
            "shares": shares / 1e6, "cash": cash / 1e6, "fee": (w[4] / 1e6 if len(w) > 4 else None), "price": cash / shares}


def head(rpc=net.rpc):
    return int(rpc("eth_blockNumber", []), 16)


def finalized(rpc=net.rpc):
    """Newest finalized block. Polygon finalizes by milestones, 1 to 4 blocks behind the head on 14 November 2026
    (median 3, measured on public nodes): reading only up to it keeps blocks that can still be reorganized out of the store."""
    b = rpc("eth_getBlockByNumber", ["finalized", False])
    if not b or not b.get("number"):
        raise net.SourceError("finalized block not served")
    return int(b["number"], 16)


def _fill(log):
    """The one gate a log passes to become a fill, at the first reading and at a replay."""
    if log.get("removed"):
        raise ValueError("removed: the node reports this log as reorganized away")
    f = decode(log)
    if not isinstance(f["tx"], str) or not all(0 <= n < 2 ** 63 for n in (f["log_index"], f["block"], f["ts"] or 0)):
        raise ValueError("a hash or a quantity that the store cannot hold")      # refused here, not by SQLite inside the chunk
    for key in ("wallet", "counterparty"):
        f[key] = f[key].lower()
    return f


def _block_ts(block, rpc, times):
    if block not in times:
        b = rpc("eth_getBlockByNumber", [hex(block), False])
        if not b or not b.get("timestamp"):
            raise net.SourceError(f"block {block} not served")
        times[block] = int(b["timestamp"], 16)
    return times[block]


def read_fills(lo, hi, rpc=net.rpc, tip=None, by_hash=0):
    """(fills, rejected, proven, hashed) of every OrderFilled emitter in [lo, proven], in chain order. proven is the last
    block proven read (it can be past hi; lo - 1 when none is) and hashed the number of blocks proven one by one: an empty
    answer proves nothing, see phi_monitor.chain.proven_logs. The query names no contract, so a fill of an exchange outside
    the registry is read too (its `exchange` is not in contracts.EXCHANGES): the caller counts it."""
    logs, proven, hashed = chain.proven_logs(lo, hi, {"topics": [contracts.ORDER_FILLED]}, tip, by_hash, rpc)
    fills, bad, times = [], [], {}
    for log in logs:
        try:
            f = _fill(log)
        except REJECT as e:                                            # one strange log must not stop the feed: it is kept whole
            get = log.get if isinstance(log, dict) else (lambda k: None)
            bad.append({"tx": get("transactionHash"), "log_index": get("logIndex"), "block": chain.block_of(log), "why": f"{type(e).__name__}: {e}"[:120], "raw": log}); continue
        if f["ts"] is None:
            f["ts"] = _block_ts(f["block"], rpc, times)
        f["_raw"] = log
        fills.append(f)
    return sorted(fills, key=lambda f: (f["block"], f["log_index"])), bad, proven, hashed


def _keep(con, fills, now, replay=False):
    """Archive every decoded event; count unique events and select analysis rows in one transaction.
    Small context is promoted from the archive when a delayed entry is opened. Returns projection rows added."""
    watched = {r[0] for r in con.execute("select distinct wallet from entries where state in ('new','watching')")}
    keep = [f for f in fills if f["exchange"] in contracts.EXCHANGES and (f["cash"] >= contracts.MIN_ENTRY_USD or f["wallet"] in watched)]
    cover = {}
    for f in collection.capture(con, fills, now, replay):
        c = cover.setdefault((f["ts"] // 3600 * 3600, f["exchange"]), [0, 0, 0.0])
        c[0] += 1; c[1] += f["cash"] >= contracts.MIN_ENTRY_USD; c[2] += f["cash"]
    for (hour, exchange), (n, large, cash) in cover.items():
        con.execute("insert into coverage values(?,?,?,?,?) on conflict(hour, exchange) do update set fills=fills+excluded.fills, "
                    "large=large+excluded.large, cash=cash+excluded.cash", (hour, exchange, n, large, cash))
    return collection.select(con, keep, now)


def replay_quarantine(con, rpc=net.rpc, now=time.time):
    """Read again, with today's decoder, every quarantined log not replayed yet. A log that decodes now is counted and kept
    as a fresh fill would be: its row, its count, its mark and its journal entry commit together, so a crash in the middle
    counts it once. Returns {"replayed", "still_bad"}.
    shortcut: an entry stays the first fill the engine saw of a wallet on a side; a replayed fill older than an entry
    already opened does not move that entry back. Upgrade if a replay ever concerns a wallet under alert."""
    out, times = {"replayed": 0, "still_bad": 0}, {}
    for qid, raw in con.execute("select id, raw from quarantine where replayed is null order by block, id").fetchall():
        try:
            f = _fill(json.loads(raw))
            f["_raw"] = json.loads(raw)
        except REJECT:
            out["still_bad"] += 1; continue
        if f["ts"] is None:
            f["ts"] = _block_ts(f["block"], rpc, times)
        with con:
            _keep(con, [f], now, replay=True)
            con.execute("update quarantine set replayed=? where id=?", (now(), qid))
            store.journal(con, "quarantine_replayed", {"id": qid, "tx": f["tx"], "log_index": f["log_index"], "block": f["block"]})
        out["replayed"] += 1
    return out


def watch(con, max_chunks=30, rpc=net.rpc, now=time.time):
    """Advance the chain checkpoint by at most max_chunks chunks, up to the finalized block. Returns counts; never skips
    a block: the checkpoint stops at the last block proven read. Fills of an emitter outside the registry are counted
    (coverage, journal) and archived without analysis; an undecodable log is kept whole in quarantine."""
    rpc = intake.observe(con, rpc, "watch", now)
    tip = finalized(rpc)
    cp = store.checkpoint(con, "chain") or {}; last, read_ts = cp.get("block"), cp.get("block_ts")
    if last is None:
        last = tip - 1                                                 # first start: history before it is not claimed
        with con:                                                      # the boundary is kept with its journal entry: a first pass
            store.journal(con, "start", {"first_block": tip})          # that dies before its first chunk resumes from it, not from a later tip
            store.checkpoint(con, "chain", {"block": last, "t": now(), "block_ts": None})
    out = {"fills": 0, "stored": 0, "big_buys": 0, "unknown": 0, "from": last + 1, "to": last, "behind": max(0, tip - last)}
    for _ in range(max_chunks):
        if last >= tip:
            break
        every, bad, proven, hashed = read_fills(last + 1, min(tip, last + CHUNK), rpc, tip, BY_HASH)
        if proven <= last:
            break                                                      # nothing proven read: the next pass asks again
        other = [f for f in every if f["exchange"] not in contracts.EXCHANGES]
        fills = [f for f in every if f["exchange"] in contracts.EXCHANGES]
        if every:
            read_ts = every[-1]["ts"]                                  # time of the last fill read: how far the feed has seen the chain
        else:                                                          # blocks proven read without any fill: their own time, or the watch
            try:                                                       # of an entry would not close while the exchanges are silent
                read_ts = _block_ts(proven, rpc, {})
            except net.SourceError:
                break                                                  # not kept without its time: the next pass reads these blocks again
        with con:                                                      # rows, counts, quarantine, journal and checkpoint commit together
            out["stored"] += _keep(con, every, now)
            for b in bad:
                qid = store.quarantine(con, b, now())
                store.journal(con, "removed_log" if b["why"].startswith("ValueError: removed") else "undecodable_log",
                              {"tx": b["tx"], "log_index": b["log_index"], "block": b["block"], "why": b["why"], "quarantine": qid})
            said = store.checkpoint(con, "unknown_journaled") or {}; new = {}
            for f in other:                                            # each emitter journaled once an hour while it lasts
                if f["exchange"] not in said or now() - said[f["exchange"]] > UNKNOWN_EVERY_S:
                    new[f["exchange"]] = new.get(f["exchange"], 0) + 1
            if new:
                store.journal(con, "unknown_exchange", {"blocks": [last + 1, proven], "emitters": new})
                store.checkpoint(con, "unknown_journaled", dict(said, **{a: now() for a in new}))
            store.checkpoint(con, "chain", {"block": proven, "t": now(), "block_ts": read_ts})
        out["fills"] += len(fills); out["unknown"] += len(other)
        out["big_buys"] += sum(1 for f in fills if f["side"] == "BUY" and f["cash"] >= contracts.MIN_ENTRY_USD and f["price"] <= contracts.PRICE_MAX)
        last = out["to"] = proven
        if hashed:
            break                                                      # no range showed a fill: one such step a pass
    out["behind"] = max(0, tip - last)
    if out["behind"] > 4 * CHUNK * max_chunks:                         # far behind: said once an hour while it lasts
        seen = store.checkpoint(con, "lag_journaled") or {}
        if now() - seen.get("t", 0) > 3600:
            with con:
                store.journal(con, "catching_up", {"blocks_behind": out["behind"], "at_block": last})
                store.checkpoint(con, "lag_journaled", {"t": now()})
    return out


def sentinel(con, rpc=net.rpc, blocks=4):
    """Journal any OrderFilled emitter that the registry does not list. Returns {address: logs}."""
    rpc = intake.observe(con, rpc, "sentinel")
    tip = head(rpc) - CONFIRMATIONS
    logs = rpc("eth_getLogs", [{"fromBlock": hex(tip - blocks + 1), "toBlock": hex(tip), "topics": [contracts.ORDER_FILLED]}])
    unknown = contracts.unknown_emitters(logs if isinstance(logs, list) else [])
    if unknown:
        with con:
            store.journal(con, "unknown_exchange", {"blocks": [tip - blocks + 1, tip], "emitters": unknown})
    return unknown


def _ts(s):
    return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()) if s else None


def resolve(con, token_id, get_json=net.get_json, now=time.time, exchange=None):
    """Market of a token, stored. Returns the token row, with status ok, unknown (asked again later), not_binary, or combo
    (a combinatorial position of Protocol V2: not a side of one market, never asked to the catalogue)."""
    r = con.execute("select * from tokens where token_id=?", (token_id,)).fetchone()
    if r is not None and (r["status"] != "unknown" or now() - r["checked"] < RETRY_UNKNOWN_S):
        return r
    if exchange is not None and contracts.is_combo(exchange, token_id):
        with con:
            con.execute("insert or replace into tokens values(?,?,?,?,?)", (token_id, None, None, "combo", now()))
        return con.execute("select * from tokens where token_id=?", (token_id,)).fetchone()
    j = (get_json(f"{GAMMA}/markets?clob_token_ids={token_id}") or get_json(f"{GAMMA}/markets?clob_token_ids={token_id}&closed=true")
         or get_json(f"{GAMMA}/markets?position_ids={token_id}&closed=any"))
    with con:
        if not j:
            con.execute("insert or replace into tokens values(?,?,?,?,?)", (token_id, None, None, "unknown", now()))
        else:
            # Protocol V2 markets list their outcomes in `positionIds` (a list; `clobTokenIds` may be null): the field is chosen
            # by `version`, as docs.polymarket.com/migrate/polymarket-v2/api-integrations says (read 2026-11-14)
            m = j[0]; ids = m.get("positionIds") if m.get("version") == "v2" else m.get("clobTokenIds")
            toks = [str(x) for x in (json.loads(ids) if isinstance(ids, str) else ids or [])]; outs = json.loads(m.get("outcomes") or "[]")
            if len(toks) != 2 or token_id not in toks:
                con.execute("insert or replace into tokens values(?,?,?,?,?)", (token_id, m.get("conditionId"), None, "not_binary", now()))
            else:
                slug = (m.get("events") or [{}])[0].get("slug")
                tags = [t.get("slug") for t in ((get_json(f"{GAMMA}/events/slug/{slug}") or {}).get("tags") or [])] if slug else []
                con.execute("insert or replace into markets values(?,?,?,?,?,?,?,?,?,?)",
                            (m["conditionId"], slug, m.get("question"), json.dumps(outs), json.dumps(tags), contracts.family(tags) if slug else "UNKNOWN",
                             int(bool(m.get("negRisk"))), m.get("version"), _ts(m.get("endDate")), now()))
                for i, tok in enumerate(toks):
                    con.execute("insert or replace into tokens values(?,?,?,?,?)", (tok, m["conditionId"], i, "ok", now()))
    return con.execute("select * from tokens where token_id=?", (token_id,)).fetchone()


GIVE_UP_UNKNOWN_S = 2 * 3600    # a token still unknown to the catalogue after this long is journaled and left


def _catalogue_down(url):
    raise net.SourceError("the catalogue failed earlier in this pass", 503)


def open_entries(con, since_rowid=0, get_json=net.get_json, limit=400, now=time.time):
    """Turn the large BUY fills stored after `since_rowid` into entries. A fill whose token the catalogue does not know yet
    is put aside and looked at again at the next passes: it never holds back the fills behind it.
    Returns (new entries, last rowid seen, counts)."""
    q = "select f.rowid as rowid, f.* from fills f %s and f.side='BUY' and f.cash>=? and f.price<=? order by f.rowid limit ?"
    large = (contracts.MIN_ENTRY_USD, contracts.PRICE_MAX)
    waiting = dict(con.execute("select rowid_fill, first_seen from pending_fills").fetchall())
    cursor = (store.checkpoint(con, "pending_fills") or {}).get("rowid", 0)
    # Rotate over due fills so a permanently failing first batch cannot starve
    # later ones. Process each batch oldest first; the older-pending guard below
    # also protects purchases across the rotation boundary and the batch limit.
    pending_q = q.replace("order by f.rowid", "order by (f.rowid<=?), f.rowid")
    rows = con.execute(pending_q % "join pending_fills p on p.rowid_fill=f.rowid left join tokens t on t.token_id=f.token_id "
                           "where (t.status is null or t.status!='unknown' or t.checked<=?)", (now() - RETRY_UNKNOWN_S, *large, cursor, limit)).fetchall()
    next_cursor = rows[-1]["rowid"] if rows else cursor
    rows = sorted(rows, key=lambda f: f["rowid"])
    rows += con.execute(q % "where f.rowid>?", (since_rowid, *large, limit)).fetchall()
    new, c = 0, {"large_buys": 0, "excluded_family": 0, "unknown_token": 0, "not_binary": 0, "after_scheduled_end": 0, "not_first": 0, "given_up": 0, "combo": 0,
                 "behind_older": 0}
    last = since_rowid
    for f in rows:
        fresh = f["rowid"] not in waiting
        c["large_buys"] += fresh; last = max(last, f["rowid"])
        try:
            tok = resolve(con, f["token_id"], get_json, now, exchange=f["exchange"])
        except (net.SourceError,) + REJECT as err:         # this fill waits (asked again later); the fills behind it go on
            status = getattr(err, "status", 400)           # an answer of an unexpected shape: refused for this token, like an HTTP 4xx
            down = status is None or status == 429 or not 400 <= status < 500
            if down:
                get_json = _catalogue_down                 # the catalogue itself is failing: one failed request a pass, not one per fill
            with con:
                con.execute("insert or replace into tokens values(?,?,?,?,?)", (f["token_id"], None, None, "unknown", now()))
                if down and not fresh:                     # GIVE_UP_UNKNOWN_S counts the time the catalogue answered, not its outages
                    waiting[f["rowid"]] = now(); con.execute("update pending_fills set first_seen=? where rowid_fill=?", (waiting[f["rowid"]], f["rowid"]))
                if not isinstance(err, net.SourceError):
                    store.journal(con, "catalogue_answer", {"token_id": f["token_id"], "why": f"{type(err).__name__}: {err}"[:200]})
            tok = con.execute("select * from tokens where token_id=?", (f["token_id"],)).fetchone()
        older = con.execute("select 1 from pending_fills p join fills g on g.rowid=p.rowid_fill where p.token_id=? and g.wallet=? and p.rowid_fill<? limit 1",
                            (f["token_id"], f["wallet"], f["rowid"])).fetchone()
        if tok["status"] == "unknown" or older:                         # an older purchase of the same side still waits: it opens the entry
            c["unknown_token" if tok["status"] == "unknown" else "behind_older"] += 1
            with con:
                collection.decide(con, f, "pending_token" if tok["status"] == "unknown" else "pending_older")
                if fresh:
                    con.execute("insert or ignore into pending_fills values(?,?,?)", (f["rowid"], f["token_id"], now()))
                elif tok["status"] == "unknown" and now() - waiting[f["rowid"]] > GIVE_UP_UNKNOWN_S:
                    con.execute("delete from pending_fills where rowid_fill=?", (f["rowid"],)); c["given_up"] += 1
                    store.journal(con, "token_never_resolved", {"token_id": f["token_id"], "tx": f["tx"], "exchange": f["exchange"]})
                    collection.decide(con, f, "token_unresolved")
            continue
        entry = None
        if tok["status"] == "combo":
            c["combo"] += 1
            decision = "combo"
        elif tok["status"] != "ok":
            c["not_binary"] += 1
            decision = "not_binary"
        else:
            m = con.execute("select family, end_ts from markets where condition_id=?", (tok["condition_id"],)).fetchone()
            if m["family"] == "EXCLUDED":                               # checked at every fill, not only the first time the token is seen
                c["excluded_family"] += 1
                decision = "excluded_family"
            elif m["end_ts"] is not None and f["ts"] >= m["end_ts"] + contracts.END_GRACE_S:
                c["after_scheduled_end"] += 1
                decision = "after_scheduled_end"
            else:
                entry = (f["wallet"], tok["condition_id"], tok["oi"], f["ts"], f["block"], f["price"], f["cash"], f["tx"], f["log_index"], "new")
        with con:                                                       # a fill put aside leaves the queue with the entry it opens:
            if not fresh:                                               # a crash between the two lost the purchase for ever
                con.execute("delete from pending_fills where rowid_fill=?", (f["rowid"],))
            if entry:
                cur = con.execute("insert or ignore into entries(wallet, condition_id, oi, t, block, price, cash, tx, log_index, state) values(?,?,?,?,?,?,?,?,?,?)", entry)
                new += cur.rowcount; c["not_first"] += 1 - cur.rowcount
                decision = "entry_created" if cur.rowcount else "entry_exists"
                collection.promote(con, f["wallet"], tok["condition_id"], tok["oi"], now)
            collection.decide(con, f, decision)
    with con:
        store.checkpoint(con, "pending_fills", {"rowid": next_cursor})
    return new, last, c
