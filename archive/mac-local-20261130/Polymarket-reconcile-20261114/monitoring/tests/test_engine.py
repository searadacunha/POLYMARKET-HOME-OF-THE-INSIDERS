"""Offline tests of phi_engine: decoder, registry, journal, catch-up without a hole, entries, evaluation of an entry with
a fake network, the group classes, the alert text. Run from the monitoring folder:
    python3 -m unittest discover -s tests -v"""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from phi_monitor import chain, net                                                     # noqa: E402
from phi_engine import asof, chainfund, contracts, enrich, feed, models, report, store   # noqa: E402
from phi_engine import __main__ as cli                                                 # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")
T0 = 1_800_000_000
W1, W2, FUNDER, POOL, RELAY = ("0x" + c * 40 for c in "1234a")
COND, TOK_YES, TOK_NO = "0xc0", "111", "222"


def db(case):
    path = os.path.join(tempfile.mkdtemp(), "e.sqlite")
    con = store.connect(path); case.addCleanup(con.close)
    return con, path


def log(wallet, token, cash, shares, block, index, exchange="0xe111180000d2663c0091e4f400237545b87b996b", side=0, ts=None, fee=0):
    pad = lambda a: "0x" + "0" * 24 + a[2:]
    w = lambda n: f"{n:064x}"
    a, b = (cash, shares) if side == 0 else (shares, cash)
    return {"address": exchange, "topics": [contracts.ORDER_FILLED, "0x" + "ab" * 32, pad(wallet), pad(exchange)],
            "data": "0x" + w(side) + w(int(token)) + w(int(a * 1e6)) + w(int(b * 1e6)) + w(int(fee * 1e6)) + "00" * 64,
            "transactionHash": "0x" + f"{block:060x}" + f"{index:04x}", "logIndex": hex(index), "blockNumber": hex(block),
            "blockTimestamp": hex(ts if ts is not None else T0 + block)}


class FakeChain:
    """eth_blockNumber, the finalized block (three behind the head unless set), the block headers, and eth_getLogs over a
    list of logs, by range or by block hash; counts calls. `served` is the head of the node that answers the ranges: past
    it, the answer stops without saying so, as drpc does. `by_hash` is the head of the node that answers a block asked by
    its hash (the same node unless set; -1 = no node serves logs by hash): past it, the query is refused. From the call
    `fail_at` on, `fail_n` reads of logs in a row fail."""
    def __init__(self, logs, head, final=None, served=None, fail_at=None, by_hash=None, fail_n=1):
        self.logs, self.head, self.final, self.served, self.fail_at, self.by_hash, self.calls = logs, head, final, served, fail_at, by_hash, 0
        self.fail_n = fail_n

    def __call__(self, method, params, urls=None):
        self.calls += 1
        if method == "eth_blockNumber":
            return hex(self.head)
        if method == "eth_getBlockByNumber" and params[0] == "finalized":
            return {"number": hex(self.head - 3 if self.final is None else self.final)}
        if method == "eth_getBlockByNumber":
            b = int(params[0], 16)
            return {"number": hex(b), "hash": "0x" + f"{b:064x}", "timestamp": hex(T0 + b)} if b <= self.head else None
        if method == "eth_getLogs":
            if self.fail_at is not None and self.calls >= self.fail_at:
                self.fail_n -= 1; self.fail_at = self.fail_at if self.fail_n > 0 else None
                raise net.SourceError("node went away")
            q = params[0]; addrs = q.get("address")
            if "blockHash" in q:
                lo = hi = int(q["blockHash"], 16); known = self.served if self.by_hash is None else self.by_hash
                if known is not None and lo > known:
                    raise net.SourceError("unknown block")
            else:
                lo, hi = int(q["fromBlock"], 16), int(q["toBlock"], 16)
                hi = hi if self.served is None else min(hi, self.served)
            return [l for l in self.logs if lo <= int(l["blockNumber"], 16) <= hi and (addrs is None or l["address"] in addrs)]
        raise AssertionError(method)


def gamma(tags=("politics",), end="2030-01-01T00:00:00Z", known=True):
    def get_json(url):
        if "markets?clob_token_ids" in url or "markets?position_ids" in url:
            return [{"conditionId": COND, "clobTokenIds": json.dumps([TOK_YES, TOK_NO]), "outcomes": '["Yes", "No"]', "question": "Will X happen?",
                     "events": [{"slug": "event-x"}], "negRisk": False, "endDate": end, "version": "v1"}] if known else []
        if "/events/slug/" in url:
            return {"tags": [{"slug": t} for t in tags]}
        raise AssertionError(url)
    return get_json


class Decoder(unittest.TestCase):
    def test_same_reading_as_the_monitor_on_real_logs_and_the_fee_is_kept(self):
        with open(os.path.join(FIX, "orderfilled_20261113.json")) as f:
            logs = json.load(f)["logs"]
        for l in logs:
            a, b = feed.decode(l), chain.decode_fill(l)
            self.assertEqual({k: a[k] for k in b}, b)
            self.assertIsNotNone(a["fee"])
        f = feed.decode(log(W1, TOK_YES, 2000.0, 10000.0, 5, 1, fee=12.5))
        self.assertEqual((f["side"], f["cash"], f["shares"], f["price"], f["fee"], f["wallet"]), ("BUY", 2000.0, 10000.0, 0.2, 12.5, W1))

    def test_registry_and_unknown_emitters(self):
        self.assertIn("0xe3333700ca9d93003f00f0f71f8515005f6c00aa", contracts.EXCHANGES)        # Protocol V2 exchange
        stranger = log(W1, TOK_YES, 5.0, 10.0, 1, 0, exchange="0x" + "ee" * 20)
        self.assertEqual(contracts.unknown_emitters([log(W1, TOK_YES, 5.0, 10.0, 1, 0), stranger, stranger]), {"0x" + "ee" * 20: 2})
        self.assertEqual((contracts.family(["games", "politics"]), contracts.family(["sports"]), contracts.family(["politics"])),
                         ("EXCLUDED", "PUBLIC_PROCESS", "INFO"))


class Journal(unittest.TestCase):
    def test_edit_of_time_or_body_and_deletion_are_all_seen(self):
        con, _ = db(self)
        with con:
            for i in range(4):
                store.journal(con, "note", {"i": i}, now=1000.0 + i)
        self.assertEqual(store.verify_journal(con), (4, None))
        con.execute("update journal set t=5.0 where seq=2"); self.assertEqual(store.verify_journal(con)[1], 2)
        con.rollback()
        con.execute("delete from journal where seq=3"); self.assertEqual(store.verify_journal(con)[1], 4)      # a hole in the sequence
        con.rollback()
        con.execute("update journal set body='{\"i\": 9}' where seq=4"); self.assertEqual(store.verify_journal(con)[1], 4)


class AlertFile(unittest.TestCase):
    """The alert row commits first and its line is appended afterwards: what a crash leaves is made good at the next start."""
    def alert(self, con, i, created):
        body = {"id": f"a{i:02d}", "class": "C1_FRESH_FUNDED_BET", "t_alert": T0 + i}
        con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", (body["id"], body["class"], T0 + i, created, W1, COND, 0, json.dumps(body, sort_keys=True))); con.commit()
        return body

    def lines(self, path):
        with open(path + ".alerts.jsonl", "rb") as f:
            return f.read().split(b"\n")

    def test_an_alert_committed_before_a_crash_gets_its_line_at_the_next_start_and_only_once(self):
        con, path = db(self)
        a = [self.alert(con, i, 100.0 + i) for i in range(3)]
        store.append_alert_file(path, a[0])                               # one line written, then the process died
        self.assertEqual(store.reconcile_alert_file(con, path, write=False), {"appended": 2, "torn": False, "orphans": 0})   # what `status` shows, writing nothing
        self.assertEqual(len(self.lines(path)), 2)
        self.assertEqual(store.reconcile_alert_file(con, path), {"appended": 2, "torn": False, "orphans": 0})
        self.assertEqual(store.reconcile_alert_file(con, path), {"appended": 0, "torn": False, "orphans": 0})                # a second start appends nothing
        self.assertEqual(([json.loads(l)["id"] for l in self.lines(path)[:-1]], store.verify_alert_file(path)), (["a00", "a01", "a02"], (3, None)))

    def test_a_torn_line_stays_and_the_chain_goes_over_it(self):
        con, path = db(self)
        a = [self.alert(con, i, 100.0 + i) for i in range(2)]
        store.append_alert_file(path, a[0])
        whole = json.dumps(dict(a[1], previous_line_sha256="x"), sort_keys=True).encode()
        with open(path + ".alerts.jsonl", "ab") as f:
            f.write(whole[:len(whole) // 2])                              # the process died in the middle of the second line
        self.assertEqual(store.reconcile_alert_file(con, path), {"appended": 1, "torn": True, "orphans": 0})
        lines = self.lines(path)
        self.assertEqual((len(lines), lines[1], json.loads(lines[2])["id"], lines[3]), (4, whole[:len(whole) // 2], "a01", b""))
        self.assertEqual(store.verify_alert_file(path), (3, None))
        self.assertEqual(store.reconcile_alert_file(con, path), {"appended": 0, "torn": False, "orphans": 0})
        con2, path2 = db(self); b = self.alert(con2, 7, 1.0)                # a write cut just before its newline: the alert is whole,
        with open(path2 + ".alerts.jsonl", "wb") as f:                     # it is closed and not written a second time
            f.write(json.dumps(dict(b, previous_line_sha256="0" * 64), sort_keys=True).encode())
        self.assertEqual(store.reconcile_alert_file(con2, path2), {"appended": 0, "torn": True, "orphans": 0})
        self.assertEqual((len(self.lines(path2)), store.verify_alert_file(path2)), (2, (1, None)))

    def test_a_line_the_store_does_not_hold_is_counted_never_deleted_and_an_edited_line_breaks_the_chain(self):
        con, path = db(self)
        store.append_alert_file(path, {"id": "ghost"}); self.alert(con, 1, 5.0)
        self.assertEqual(store.reconcile_alert_file(con, path), {"appended": 1, "torn": False, "orphans": 1})
        self.assertEqual([json.loads(l)["id"] for l in self.lines(path)[:-1]], ["ghost", "a01"])
        with open(path + ".alerts.jsonl", "rb") as f:
            data = f.read()
        with open(path + ".alerts.jsonl", "wb") as f:
            f.write(data.replace(b"ghost", b"guest"))
        self.assertEqual(store.verify_alert_file(path), (2, 1))


class Feed(unittest.TestCase):
    def test_a_long_outage_is_caught_up_without_a_hole(self):
        con, _ = db(self)
        logs = [log(W1, TOK_YES, 50.0, 100.0, b, 0) for b in range(1000, 6000, 7)]
        rpc = FakeChain(logs, head=1003)
        feed.watch(con, rpc=rpc)                                         # first start at block 1000
        rpc.head = 6003                                                  # then the machine was off for 5,000 blocks
        seen = 0
        for _ in range(40):
            out = feed.watch(con, max_chunks=30, rpc=rpc); seen += out["fills"]
            if out["behind"] == 0:
                break
        expected = sum(1 for l in logs if 1001 <= int(l["blockNumber"], 16) <= 6000)
        self.assertEqual((seen, out["to"]), (expected, 6000))           # 5999 and 6000 hold no fill: each is read by its hash
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0], expected + 1)  # every fill is counted (one more: the block read at the start)
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 0)                  # small fills of unwatched wallets are not kept as rows
        self.assertEqual(store.checkpoint(con, "chain")["block"], 6000)
        kinds = [r[0] for r in con.execute("select kind from journal")]
        self.assertIn("catching_up", kinds)                              # the lag was written down while it lasted

    def test_a_strange_log_is_journaled_and_the_feed_goes_on(self):
        con, _ = db(self)
        bad = log(W1, TOK_YES, 50.0, 100.0, 12, 0); bad["data"] = "0x" + "00" * 64          # too short to be a fill
        rpc = FakeChain([log(W1, TOK_YES, 50.0, 100.0, 11, 0), bad, log(W1, TOK_YES, 50.0, 100.0, 13, 0)], head=13)
        store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit()
        self.assertEqual(feed.watch(con, rpc=rpc)["fills"], 0)           # three confirmations: blocks 11 to 13 are not read yet
        rpc.head = 16; out = feed.watch(con, rpc=rpc)
        self.assertEqual((out["fills"], store.checkpoint(con, "chain")["block"]), (2, 13))   # the two good fills are read, the feed went past the bad one
        self.assertEqual(con.execute("select count(*) from journal where kind='undecodable_log'").fetchone()[0], 1)

    def test_reading_the_same_blocks_twice_stores_nothing_twice(self):
        con, _ = db(self)
        rpc = FakeChain([log(W1, TOK_YES, 5000.0, 10000.0, 11, 0), log(W2, TOK_YES, 6000.0, 10000.0, 11, 1), log(W2, TOK_YES, 60.0, 100.0, 11, 2)], head=14)
        for _ in range(2):
            store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit(); feed.watch(con, rpc=rpc)
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 2)                  # the two large fills, once each

    def test_every_fill_of_a_watched_wallet_is_kept(self):
        con, _ = db(self)
        con.execute("insert into entries(wallet, condition_id, oi, t, state) values(?,?,?,?,?)", (W2, COND, 0, T0, "watching")); con.commit()
        rpc = FakeChain([log(W1, TOK_YES, 60.0, 100.0, 11, 0), log(W2, TOK_YES, 60.0, 100.0, 11, 1)], head=14)
        store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit(); out = feed.watch(con, rpc=rpc)
        self.assertEqual((out["fills"], out["stored"], [r[0] for r in con.execute("select wallet from fills")]), (2, 1, [W2]))

    def test_only_finalized_blocks_are_read_so_a_reorganized_block_never_enters_the_store(self):
        con, _ = db(self)
        orphan = [log(W1, TOK_YES, 5000.0, 10000.0, b, 0) for b in range(141, 201)]
        rpc = FakeChain(orphan, head=200, final=150)
        store.checkpoint(con, "chain", {"block": 140, "t": 0}); con.commit()
        out = feed.watch(con, rpc=rpc)
        self.assertEqual((out["to"], store.checkpoint(con, "chain")["block"]), (150, 150))      # the head is 200: nothing above 150 is read
        canonical = [log(W2, TOK_YES, 6000.0, 10000.0, b, 1) for b in range(151, 201)]           # blocks 151-200 replaced by a reorganization
        rpc.logs = orphan[:10] + canonical; rpc.final = 200
        feed.watch(con, rpc=rpc)
        self.assertEqual(con.execute("select count(*) from fills where block>150 and wallet=?", (W1,)).fetchone()[0], 0)
        self.assertEqual((con.execute("select count(*) from fills").fetchone()[0], con.execute("select sum(fills) from coverage").fetchone()[0]), (60, 60))

    def test_a_node_behind_the_others_does_not_move_the_checkpoint_past_its_answer(self):
        con, _ = db(self)
        logs = [log(W1, TOK_YES, 2000.0, 10000.0, b, 0) for b in range(81, 101)]
        rpc = FakeChain(logs, head=103, served=95)                                               # finalized 100, the logs node is at 95
        store.checkpoint(con, "chain", {"block": 80, "t": 0}); con.commit()
        self.assertEqual(feed.watch(con, rpc=rpc)["to"], 95)
        rpc.served = None; feed.watch(con, rpc=rpc)
        self.assertEqual((store.checkpoint(con, "chain")["block"], con.execute("select count(*) from fills").fetchone()[0],
                          con.execute("select sum(fills) from coverage").fetchone()[0]), (100, 20, 20))     # no hole, nothing twice

    def test_a_node_far_behind_never_moves_the_checkpoint_past_what_it_served(self):
        """However far behind the logs node is (the guard of ten blocks let the checkpoint reach 90 here), and whichever node
        gave the finalized block: with no proof that blocks 86 to 100 were read, the checkpoint stays at 85."""
        con, _ = db(self)
        logs = [log(W1, TOK_YES, 2000.0, 10000.0, b, 0) for b in range(81, 101)]
        rpc = FakeChain(logs, head=103, served=85)                                               # finalized 100, the logs node is at 85
        store.checkpoint(con, "chain", {"block": 80, "t": 0}); con.commit()
        out = feed.watch(con, rpc=rpc)
        self.assertEqual((out["to"], out["behind"], con.execute("select sum(fills) from coverage").fetchone()[0]), (85, 15, 5))
        self.assertEqual(feed.watch(con, rpc=rpc)["to"], 85)                                     # still behind: nothing moves, nothing is lost
        rpc.served = 238                                                                         # the node caught up
        feed.watch(con, rpc=rpc)
        self.assertEqual((store.checkpoint(con, "chain")["block"], con.execute("select count(*) from fills").fetchone()[0],
                          con.execute("select sum(fills) from coverage").fetchone()[0]), (100, 20, 20))

    def test_blocks_that_a_lagging_node_does_not_show_are_read_by_their_hash_from_a_node_that_holds_them(self):
        con, _ = db(self)
        logs = [log(W1, TOK_YES, 2000.0, 10000.0, b, 0) for b in range(81, 101)]
        rpc = FakeChain(logs, head=103, served=85, by_hash=103)                                  # ranges from a node at 85, another node is up to date
        store.checkpoint(con, "chain", {"block": 80, "t": 0}); con.commit()
        self.assertEqual(feed.watch(con, rpc=rpc)["to"], 100)                                    # 86 to 100, each with its fills, from the other node
        self.assertEqual((store.checkpoint(con, "chain")["block"], con.execute("select count(*) from fills").fetchone()[0],
                          con.execute("select sum(fills) from coverage").fetchone()[0]), (100, 20, 20))     # no hole, nothing twice

    def test_a_stretch_without_any_fill_is_crossed_and_no_block_of_it_is_assumed_empty(self):
        con, _ = db(self)
        logs = [log(W1, TOK_YES, 2000.0, 10000.0, 101, 0), log(W2, TOK_YES, 3000.0, 10000.0, 260, 0)]      # 158 blocks without any fill
        rpc = FakeChain(logs, head=303)
        store.checkpoint(con, "chain", {"block": 100, "t": 0}); con.commit()
        out = feed.watch(con, rpc=rpc)                       # a wider range shows the fill of block 260: it proves the silence before it
        self.assertEqual((out["to"], out["behind"], con.execute("select sum(fills) from coverage").fetchone()[0]), (300, 0, 2))
        self.assertLess(rpc.calls, 100)                      # and the 40 silent blocks after it are read one by one: no burst of requests
        # the same chain when no node answers a block by its hash: the silence before the fill is still proven by the fill,
        # the silence after it by nothing, so the checkpoint waits at the fill
        con2, _ = db(self); quiet = FakeChain(logs, head=303, by_hash=-1)
        store.checkpoint(con2, "chain", {"block": 100, "t": 0}); con2.commit()
        for _ in range(3):
            feed.watch(con2, rpc=quiet)
        self.assertEqual((store.checkpoint(con2, "chain")["block"], con2.execute("select sum(fills) from coverage").fetchone()[0]), (260, 2))
        quiet.logs = logs + [log(W1, TOK_YES, 50.0, 100.0, 299, 0)]; feed.watch(con2, rpc=quiet)     # a later fill proves it in turn
        self.assertEqual((store.checkpoint(con2, "chain")["block"], con2.execute("select sum(fills) from coverage").fetchone()[0]), (299, 3))

    def test_a_long_silence_costs_a_bounded_number_of_requests_a_pass(self):
        con, _ = db(self)
        rpc = FakeChain([log(W1, TOK_YES, 2000.0, 10000.0, 101, 0)], head=1003)                   # then 899 blocks without any fill
        store.checkpoint(con, "chain", {"block": 100, "t": 0}); con.commit()
        seen = []
        for _ in range(4):
            before = rpc.calls; seen.append((feed.watch(con, rpc=rpc)["to"], rpc.calls - before))
        self.assertEqual([to for to, _ in seen], [141, 181, 221, 261])                             # BY_HASH blocks a pass, each one read
        self.assertTrue(all(calls <= 2 * feed.BY_HASH + 10 for _, calls in seen), seen)

    def test_a_log_that_cannot_be_decoded_is_kept_whole_and_read_again_once_the_decoder_knows_it(self):
        con, _ = db(self)
        odd = log(W2, TOK_YES, 5000.0, 10000.0, 12, 0); odd["data"] = "0x" + "11" * 64          # a shape the decoder does not know
        rpc = FakeChain([log(W1, TOK_YES, 50.0, 100.0, 11, 0), odd, log(W1, TOK_YES, 50.0, 100.0, 13, 0)], head=16)
        store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit(); feed.watch(con, rpc=rpc)
        self.assertEqual(store.checkpoint(con, "chain")["block"], 13)                           # the checkpoint is past the log
        kept = con.execute("select tx, block, raw, replayed from quarantine").fetchall()
        self.assertEqual([(r[0], r[1], json.loads(r[2]), r[3]) for r in kept], [(odd["transactionHash"], 12, odd, None)])   # nothing of it is lost
        self.assertEqual(feed.replay_quarantine(con, rpc=rpc), {"replayed": 0, "still_bad": 1})  # today's decoder still refuses it
        known = feed.decode
        self.addCleanup(setattr, feed, "decode", known)
        feed.decode = lambda l: known(dict(l, data=log(W2, TOK_YES, 5000.0, 10000.0, 12, 0)["data"])) if l["data"] == odd["data"] else known(l)
        boom = store.journal
        def crash(con_, kind, body, now=None):                                                  # the process dies inside the replay
            raise RuntimeError("killed") if kind == "quarantine_replayed" else boom(con_, kind, body, now)
        store.journal = crash
        with self.assertRaises(RuntimeError):
            feed.replay_quarantine(con, rpc=rpc)
        store.journal = boom
        self.assertEqual((con.execute("select count(*) from fills").fetchone()[0], con.execute("select sum(fills) from coverage").fetchone()[0],
                          con.execute("select replayed from quarantine").fetchone()[0]), (0, 2, None))     # nothing half done
        self.assertEqual(feed.replay_quarantine(con, rpc=rpc), {"replayed": 1, "still_bad": 0})
        self.assertEqual(feed.replay_quarantine(con, rpc=rpc), {"replayed": 0, "still_bad": 0})  # once
        self.assertEqual((con.execute("select wallet, cash, block from fills").fetchall()[0][:], con.execute("select sum(fills), sum(large) from coverage").fetchone()[:],
                          con.execute("select count(*) from journal where kind='quarantine_replayed'").fetchone()[0]), ((W2, 5000.0, 12), (3, 1), 1))
        self.assertEqual(store.verify_journal(con)[1], None)

    def test_a_crash_inside_the_commit_of_a_chunk_leaves_nothing_of_it_and_the_restart_counts_it_once(self):
        con, _ = db(self)
        odd = log(W2, TOK_YES, 5000.0, 10000.0, 12, 0); odd["data"] = "0x" + "11" * 64
        rpc = FakeChain([log(W1, TOK_YES, 5000.0, 10000.0, 11, 0), odd, log(W1, TOK_YES, 50.0, 100.0, 13, 0)], head=16)
        store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit()
        real = store.checkpoint
        def dies(con_, key, value=None):                                                        # killed after the rows, before the checkpoint
            if key == "chain" and value is not None:
                raise RuntimeError("killed")
            return real(con_, key, value)
        store.checkpoint = dies; self.addCleanup(setattr, store, "checkpoint", real)
        with self.assertRaises(RuntimeError):
            feed.watch(con, rpc=rpc)
        store.checkpoint = real
        self.assertEqual([con.execute(f"select count(*) from {t}").fetchone()[0] for t in ("fills", "coverage", "quarantine")] + [real(con, "chain")["block"]], [0, 0, 0, 10])
        feed.watch(con, rpc=rpc); store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit(); feed.watch(con, rpc=rpc)   # and the same blocks read twice
        self.assertEqual([con.execute(f"select count(*) from {t}").fetchone()[0] for t in ("fills", "quarantine")], [1, 1])       # the rejected log is kept once

    def test_a_removed_log_is_journaled_and_never_stored(self):
        con, _ = db(self)
        gone = log(W1, TOK_YES, 5000.0, 10000.0, 12, 0); gone["removed"] = True
        rpc = FakeChain([log(W2, TOK_YES, 5000.0, 10000.0, 11, 0), gone, log(W2, TOK_YES, 5000.0, 10000.0, 13, 0)], head=16)
        store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit(); feed.watch(con, rpc=rpc)
        self.assertEqual((con.execute("select count(*) from fills").fetchone()[0], con.execute("select sum(fills) from coverage").fetchone()[0],
                          con.execute("select count(*) from journal where kind='removed_log'").fetchone()[0]), (2, 2, 1))

    def test_fills_of_an_unknown_emitter_are_counted_and_journaled_never_kept(self):
        con, _ = db(self); other = "0x" + "ee" * 20
        rpc = FakeChain([log(W1, TOK_YES, 5000.0, 10000.0, 11, 0), log(W2, TOK_YES, 5000.0, 10000.0, 11, 1, exchange=other),
                         log(W2, TOK_YES, 50.0, 100.0, 12, 0, exchange=other), log(W2, TOK_YES, 9000.0, 10000.0, 14, 0, exchange=other)], head=16)
        store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit()
        out = feed.watch(con, rpc=rpc, now=lambda: 1000.0)
        rpc.head = 17; feed.watch(con, rpc=rpc, now=lambda: 1500.0)                              # still there half an hour later
        self.assertEqual((out["fills"], out["unknown"], [r[0] for r in con.execute("select exchange from fills")]), (1, 2, ["0xe111180000d2663c0091e4f400237545b87b996b"]))
        self.assertEqual(dict(con.execute("select exchange, sum(fills) from coverage group by exchange").fetchall()),
                         {"0xe111180000d2663c0091e4f400237545b87b996b": 1, other: 3})
        j = con.execute("select body from journal where kind='unknown_exchange'").fetchall()
        self.assertEqual((len(j), json.loads(j[0][0])["emitters"]), (1, {other: 2}))              # journaled once an hour, not at every pass

    def test_a_crash_during_a_catch_up_counts_every_fill_once(self):
        con, _ = db(self)
        logs = [log(W1 if b % 2 else W2, TOK_YES, 1500.0 if b % 3 == 0 else 40.0, 3000.0, b, 0) for b in range(101, 301)]
        rpc = FakeChain(logs, head=303, fail_at=4, fail_n=2)                                     # the third read of the pass fails, and its retry on one block
        store.checkpoint(con, "chain", {"block": 100, "t": 0}); con.commit()
        with self.assertRaises(net.SourceError):
            feed.watch(con, rpc=rpc)
        self.assertEqual(store.checkpoint(con, "chain")["block"], 140)                          # the two chunks read before are kept
        while feed.watch(con, rpc=rpc)["behind"]:                                               # the restart resumes from the checkpoint
            pass
        self.assertEqual((con.execute("select sum(fills) from coverage").fetchone()[0], con.execute("select count(*) from fills").fetchone()[0]),
                         (200, sum(1 for b in range(101, 301) if b % 3 == 0)))

    def test_one_transaction_with_several_orders_counts_each_order_once(self):
        con, _ = db(self); maker_a, maker_b = W2, "0x" + "5" * 40
        pad = lambda a: "0x" + "0" * 24 + a[2:]
        taker = log(W1, TOK_YES, 3000.0, 10000.0, 11, 0)                                       # the taker's own order: the exchange is its counterparty
        sell = log(maker_a, TOK_YES, 1000.0, 3333.0, 11, 1, side=1)                             # a maker selling YES to it
        mint = log(maker_b, TOK_NO, 2000.0, 6667.0, 11, 2)                                      # a maker buying NO: both sides minted together
        for l in (sell, mint):
            l["topics"][3] = pad(W1)
        for l in (taker, sell, mint):
            l["transactionHash"] = "0x" + "77" * 32
        rpc = FakeChain([taker, sell, mint], head=14)
        for _ in range(2):                                                                      # the same range read twice, the queue run twice
            store.checkpoint(con, "chain", {"block": 10, "t": 0}); con.commit(); feed.watch(con, rpc=rpc)
            feed.open_entries(con, 0, get_json=gamma())
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 3)
        self.assertEqual(sorted(tuple(r) for r in con.execute("select wallet, oi, cash from entries")), sorted([(W1, 0, 3000.0), (maker_b, 1, 2000.0)]))

    def test_sentinel_names_an_exchange_the_registry_does_not_know(self):
        con, _ = db(self)
        rpc = FakeChain([log(W1, TOK_YES, 50.0, 100.0, 97, 0, exchange="0x" + "ee" * 20), log(W1, TOK_YES, 50.0, 100.0, 97, 1)], head=100)
        self.assertEqual(feed.sentinel(con, rpc=rpc), {"0x" + "ee" * 20: 1})
        self.assertEqual(con.execute("select count(*) from journal where kind='unknown_exchange'").fetchone()[0], 1)


class Entries(unittest.TestCase):
    def fill(self, con, wallet, token, cash, price, ts, n):
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (f"0xt{n}", n, n, ts, "0xe111180000d2663c0091e4f400237545b87b996b", wallet, "0x0", token, "BUY",
                                                                         cash / price, cash, 0.0, price, ts + 5.0)); con.commit()

    def test_first_large_buy_is_an_entry_once(self):
        con, _ = db(self)
        self.fill(con, W1, TOK_YES, 1500.0, 0.2, T0, 1); self.fill(con, W1, TOK_YES, 3000.0, 0.25, T0 + 60, 2)
        self.fill(con, W1, TOK_YES, 900.0, 0.2, T0 + 70, 3); self.fill(con, W2, TOK_NO, 5000.0, 0.95, T0 + 80, 4)       # too small; price above 0.90
        new, last, c = feed.open_entries(con, 0, get_json=gamma())
        self.assertEqual((new, c["not_first"], c["large_buys"]), (1, 1, 2))
        e = con.execute("select wallet, oi, t, cash, state from entries").fetchall()
        self.assertEqual([tuple(x) for x in e], [(W1, 0, T0, 1500.0, "new")])

    def test_excluded_tags_are_checked_at_every_fill_not_only_the_first(self):
        con, _ = db(self)
        self.fill(con, W1, TOK_YES, 1500.0, 0.2, T0, 1)
        self.assertEqual(feed.open_entries(con, 0, get_json=gamma(tags=("games",)))[0], 0)
        self.fill(con, W2, TOK_YES, 2500.0, 0.3, T0 + 10, 2)                                # the market is known now: still no entry
        new, _, c = feed.open_entries(con, 1, get_json=gamma(tags=("games",)))
        self.assertEqual((new, c["excluded_family"]), (0, 1))

    def test_a_token_unknown_to_the_catalogue_is_asked_again_later(self):
        con, _ = db(self)
        self.fill(con, W1, TOK_YES, 1500.0, 0.2, T0, 1)
        self.fill(con, W2, TOK_NO, 2500.0, 0.3, T0 + 5, 2)
        new, last, c = feed.open_entries(con, 0, get_json=gamma(known=False))
        self.assertEqual((new, last, c["unknown_token"]), (0, 2, 2))                         # put aside; the cursor moves on, nothing is held back
        self.assertEqual(feed.open_entries(con, last, get_json=gamma())[0], 0)               # asked again only after the retry delay
        con.execute("update tokens set checked=0"); con.commit()                             # the delay has passed and the catalogue knows the market
        new, last2, c = feed.open_entries(con, last, get_json=gamma())
        self.assertEqual((new, last2, con.execute("select count(*) from pending_fills").fetchone()[0]), (2, 2, 0))
        # a token that never appears in the catalogue is journaled after two hours, once
        con3, _ = db(self); self.fill(con3, W1, TOK_YES, 1500.0, 0.2, T0, 1)
        feed.open_entries(con3, 0, get_json=gamma(known=False), now=lambda: 1000.0)
        c = feed.open_entries(con3, 1, get_json=gamma(known=False), now=lambda: 1000.0 + 3 * 3600)[2]
        self.assertEqual((c["given_up"], con3.execute("select count(*) from journal where kind='token_never_resolved'").fetchone()[0]), (1, 1))

    def test_a_combinatorial_position_is_counted_apart_and_never_asked_to_the_catalogue(self):
        con, _ = db(self); combo = str((3 << 248) + 12345)
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("0xtc", 1, 1, T0, contracts.EXCHANGE_V3, W1, "0x0", combo, "BUY", 10000.0, 2000.0, 0.0, 0.2, T0 + 5.0)); con.commit()
        self.fill(con, W2, TOK_YES, 1500.0, 0.2, T0 + 1, 2)
        def no_combo(url):
            self.assertNotIn(combo, url); return gamma()(url)
        new, last, c = feed.open_entries(con, 0, get_json=no_combo)
        self.assertEqual((new, last, c["combo"], c["unknown_token"]), (1, 2, 1, 0))            # the fill behind it became an entry
        self.assertFalse(contracts.is_combo(contracts.EXCHANGE_V3, str((1 << 248) + 5)))      # a binary Protocol V2 position is a market side

    def test_a_protocol_v2_market_is_found_by_its_position_ids(self):
        """As the V2 migration page documents it: `clobTokenIds` null, outcomes in `positionIds`, asked with position_ids."""
        con, _ = db(self); base = (1 << 248) + (987654321 << 120); yes, no = str(base), str(base + 1)   # BinaryModule, outcomes 0 and 1
        def v2(url):
            if "markets?clob_token_ids" in url:
                return []
            if "markets?position_ids=" + no in url:
                return [{"conditionId": "0xc2", "version": "v2", "clobTokenIds": None, "positionIds": [yes, no], "outcomes": '["Yes", "No"]',
                         "question": "Will Y happen?", "events": [{"slug": "event-y"}], "negRisk": False, "endDate": "2030-01-01T00:00:00Z"}]
            return gamma()(url)
        f = feed.decode(log(W1, no, 2000.0, 10000.0, 5, 1, exchange=contracts.EXCHANGE_V3))
        self.assertEqual((f["exchange"], f["token_id"], f["side"], f["cash"], contracts.is_combo(f["exchange"], f["token_id"])), (contracts.EXCHANGE_V3, no, "BUY", 2000.0, False))
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("0xv2", 1, 5, T0, contracts.EXCHANGE_V3, W1, "0x0", no, "BUY", 10000.0, 2000.0, 0.0, 0.2, T0 + 5.0)); con.commit()
        self.assertEqual(feed.open_entries(con, 0, get_json=v2)[0], 1)
        self.assertEqual(tuple(con.execute("select condition_id, oi from entries").fetchone()), ("0xc2", 1))

    def test_no_entry_after_the_scheduled_end(self):
        con, _ = db(self)
        self.fill(con, W1, TOK_YES, 1500.0, 0.2, T0, 1)
        self.assertEqual(feed.open_entries(con, 0, get_json=gamma(end="2020-01-01T00:00:00Z"))[2]["after_scheduled_end"], 1)


def activity(rows):
    """Data API answer for slim rows [ts, type, cond, side, usdc, price, oi, tx], newest first as the API serves them."""
    name = {"T": "TRADE", "D": "DEPOSIT", "W": "WITHDRAWAL"}
    def get_json(url):
        if "/v2/activity" in url:
            w = url.split("user=")[1].split("&")[0]
            return {"data": [{"proxy_wallet": w, "timestamp": r[0], "type": name[r[1]], "condition_id": r[2], "side": r[3], "usdc_size": r[4], "price": r[5],
                              "outcome_index": r[6], "transaction_hash": r[7]} for r in reversed(rows.get(w, []))], "pagination": {"has_more": False}}
        if "metadata.services.blockscout.com" in url:
            a = url.split("addresses=")[1]
            return {"addresses": {a.upper().replace("0X", "0x"): {"tags": [{"name": "Service"}] if a in (POOL, RELAY) else []}}}   # checksummed-like key
        return gamma()(url)
    return get_json


CHAIN_T0 = T0 - 1_900              # fake chain: block b is mined at CHAIN_T0 + 2 b (block 900 = the deposit at T0 - 100); the head is past every entry
CHAIN_HEAD = 1_100_000


def chain_rpc(receipts, inflow, code=None, nonce=None, head=CHAIN_HEAD, served=CHAIN_HEAD):
    """`served` is the head of the node that answers the logs: past it the answer stops without saying so."""
    pad = lambda a: "0x" + "0" * 24 + a[2:]
    def rpc(method, params, urls=None):
        if method == "eth_getTransactionReceipt":
            return receipts.get(params[0])
        if method == "eth_getCode":
            return "0x60" if params[0] in (code or {POOL}) else "0x"
        if method == "eth_getTransactionCount":
            return hex((nonce or {}).get(params[0], 40))
        if method == "eth_getLogs" and int(params[0]["toBlock"], 16) - int(params[0]["fromBlock"], 16) >= 10000 and urls == enrich.SLICE_RPC:
            raise AssertionError("a capped endpoint was asked for more than 10,000 blocks")
        if method == "eth_getLogs":
            to = "0x" + params[0]["topics"][2][-40:]; lo, hi = int(params[0]["fromBlock"], 16), int(params[0]["toBlock"], 16)
            sent = list(inflow)                                 # as a node does, the answer also holds the credit of each deposit receipt
            for tx, rec in receipts.items():
                for l in rec["logs"]:
                    if tx not in {x[4] for x in sent}:
                        sent.append(("0x" + l["topics"][2][-40:], "0x" + l["topics"][1][-40:], int(l["data"], 16), int(rec["blockNumber"], 16), tx))
            out = [{"topics": [chainfund.TRANSFER, pad(s), pad(to)], "address": chainfund.USDC, "data": hex(v), "blockNumber": hex(b), "transactionHash": tx,
                    "blockTimestamp": hex(CHAIN_T0 + 2 * b)} for (dst, s, v, b, tx) in sent if dst == to and lo <= b <= min(hi, served)]
            if contracts.ORDER_FILLED in params[0]["topics"][0] and 500 <= served:      # the wallet's own entry fill, as Evaluation.setup stores it
                out.append({"topics": [contracts.ORDER_FILLED, "0x" + "ab" * 32, pad(to), pad(to)], "address": "0xe111180000d2663c0091e4f400237545b87b996b",
                            "data": "0x", "blockNumber": hex(500), "transactionHash": "0xentry" + to[-2:], "logIndex": "0x1", "blockTimestamp": hex(CHAIN_T0 + 1000)})
            return out
        if method == "eth_blockNumber":
            return hex(head)
        if method == "eth_getBlockByNumber":
            return {"timestamp": hex(CHAIN_T0 + 2 * int(params[0], 16))}
        raise AssertionError(method)
    return rpc


def swap_receipt(wallet, value, block):
    """A deposit that is the wallet's own money swapped by a pool: the pool pays the collateral to the wallet."""
    pad = lambda a: "0x" + "0" * 24 + a[2:]
    return {"blockNumber": hex(block), "logs": [{"address": chainfund.USDC_E, "topics": [chainfund.TRANSFER, pad(POOL), pad(wallet)], "data": hex(value), "logIndex": "0x1"}]}


class Evaluation(unittest.TestCase):
    def setup(self, con, wallet, t, cash=2000.0, price=0.06):
        gamma_json = gamma()
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("0xentry" + wallet[-2:], 1, 500, t, "0xe111180000d2663c0091e4f400237545b87b996b", wallet, "0x0",
                                                                         TOK_YES, "BUY", cash / price, cash, 0.0, price, t + 6.0)); con.commit()
        feed.open_entries(con, 0, get_json=gamma_json)
        return dict(con.execute("select * from entries where wallet=?", (wallet,)).fetchone())

    def test_an_answer_without_the_entry_is_not_a_new_wallet(self):
        con, _ = db(self); e = self.setup(con, W1, T0)
        with self.assertRaises(enrich.NotReady):                       # the data API has not caught up: nothing is concluded
            enrich.evaluate(con, e, rpc=chain_rpc({}, []), get_json=activity({W1: []}))
        alerts, counts = enrich.work(con, rpc=chain_rpc({}, []), get_json=activity({W1: []}), now=lambda: T0 + 30)
        self.assertEqual((alerts, counts["not_ready"]), ([], 1))
        self.assertEqual(con.execute("select state, tries from entries").fetchone()[:], ("new", 1))

    def test_money_received_on_the_chain_without_a_deposit_row_is_fresh(self):
        pad = lambda a: "0x" + "0" * 24 + a[2:]
        rows = {W1: [[T0, "T", COND, "BUY", 2000.0, 0.06, 0, None]]}            # no deposit row at all, as for a quarter of 2026 wallets
        rec = {"blockNumber": hex(450), "logs": [{"address": chainfund.USDC, "topics": [chainfund.TRANSFER, pad(FUNDER), pad(W1)],
                                                  "data": hex(5_000_000_000), "logIndex": "0x0"}]}
        con, _ = db(self); e = self.setup(con, W1, T0)
        alerts, _ = enrich.evaluate(con, e, rpc=chain_rpc({"0xchain1": rec}, [(W1, FUNDER, 5_000_000_000, 450, "0xchain1")]),   # block 450 = T0 - 1000
                                    get_json=activity(rows), now=lambda: T0 + 400)
        self.assertIn("C1_FRESH_FUNDED_BET", {a["class"] for a in alerts})
        self.assertEqual(con.execute("select payer from deposits where tx='0xchain1'").fetchone()[0], FUNDER)    # the transfer is traced like a deposit
        got = enrich.chain_inflows(W1, T0 - 86400, T0, rpc=chain_rpc({}, [(W1, FUNDER, 7, 450, "0xa"), (W1, FUNDER, 9, 951, "0xlate")], head=1000))
        self.assertEqual([g["tx"] for g in got], ["0xa"])           # a day is read in slices; a transfer at or after the entry is left out
        con2, _ = db(self); e2 = self.setup(con2, W1, T0)
        alerts2, _ = enrich.evaluate(con2, e2, rpc=chain_rpc({}, []), get_json=activity(rows), now=lambda: T0 + 400)
        self.assertNotIn("C1_FRESH_FUNDED_BET", {a["class"] for a in alerts2})                          # nothing received: not fresh

    def test_fresh_funded_bet_fires_at_the_entry_names_the_real_funder_and_turns_heavy_at_10000(self):
        con, path = db(self); e = self.setup(con, W1, T0)
        rows = {W1: [[T0 - 100, "D", None, None, 40000.0, None, None, "0xdep1"], [T0, "T", COND, "BUY", 2000.0, 0.06, 0, None],
                     [T0 + 60, "T", COND, "BUY", 5000.0, 0.10, 0, None], [T0 + 300, "T", COND, "BUY", 4000.0, 0.30, 0, None]]}
        rpc = chain_rpc({"0xdep1": swap_receipt(W1, 39_991_000_000, 900)}, [(W1, FUNDER, 40_000_000_000, 880, "0xfund1"), (W1, POOL, 39_991_000_000, 900, "0xdep1")])
        alerts, _ = enrich.evaluate(con, e, rpc=rpc, get_json=activity(rows), now=lambda: T0 + 400)
        by = {a["class"]: a for a in alerts}
        self.assertEqual(sorted(by), ["C1_FRESH_FUNDED_BET", "C6_QUIET_FRESH_LOW", "C7_HEAVY_NEWCOMER", "R1_S_FRESH_REPLICATION"])
        a = by["C1_FRESH_FUNDED_BET"]; heavy = by["C7_HEAVY_NEWCOMER"]
        self.assertEqual((a["t_alert"], a["market"]["price_at_alert"]), (T0, 0.06))                    # the entry itself
        self.assertEqual((heavy["t_alert"], heavy["market"]["price_at_alert"], heavy["wallets"]["net_bought_usd"]), (T0 + 300, 0.30, 11000.0))
        self.assertEqual(a["wallets"]["deposits"][0]["payer_kind"], "contract")               # the pool is a service
        self.assertEqual([(l["key"], l["how"]) for l in a["wallets"]["plain_keys_behind_deposits"]], [(FUNDER, "sent the money that was swapped into the deposit")])
        self.assertEqual(a["validation"]["status"], "EXPLORATORY" if not os.path.exists(os.path.join(os.path.dirname(report.__file__), "reference", "validation_status.json"))
                         else a["validation"]["status"])
        text = report.render(a)
        for part in ("MARKET", "WALLETS", "ANOMALY", "EVIDENCE", "VALIDATION"):
            self.assertIn(part, text)
        excluded = dict(a, validation={"status": "EXPLORATORY", "study_verdict": "NOT_SUPPORTED_EFFECT_EXCLUDED", "summary": "x (95 % interval -8.3 to +0.7)"})
        self.assertIn("not corrected for the 63 comparisons", report.render(excluded))   # the frozen label is never printed without its limit
        self.assertNotIn("63 comparisons", report.render(dict(a, validation={"status": "EXPLORATORY", "why": "none recorded"})))
        # the same history cut before the third buy: the entry class is there, the heavy one is not yet. Nothing after a moment is used
        con2, _ = db(self); e2 = self.setup(con2, W1, T0)
        early, _ = enrich.evaluate(con2, e2, rpc=rpc, get_json=activity({W1: rows[W1][:3]}), now=lambda: T0 + 100)
        self.assertEqual((("C1_FRESH_FUNDED_BET" in {x["class"] for x in early}), ("C7_HEAVY_NEWCOMER" in {x["class"] for x in early})), (True, False))

    def test_second_wallet_of_the_same_key_completes_a_group_and_a_service_never_does(self):
        con, _ = db(self)
        rows = lambda t: [[t - 100, "D", None, None, 5000.0, None, None, f"0xdep{t}"], [t, "T", COND, "BUY", 3000.0, 0.2, 0, None]]
        rec = lambda w, t: {f"0xdep{t}": swap_receipt(w, 4_990_000_000, 900 + t - T0)}
        e1 = self.setup(con, W1, T0, cash=3000.0, price=0.2)
        a1, _ = enrich.evaluate(con, e1, rpc=chain_rpc(rec(W1, T0), [(W1, FUNDER, 5_000_000_000, 890, "0xf1")]), get_json=activity({W1: rows(T0)}), now=lambda: T0 + 50)
        self.assertNotIn("C4_COFUNDED_GROUP", {x["class"] for x in a1})                         # the first wallet alone is not a group
        t2 = T0 + 3600
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("0xentry" + W2[-2:], 1, 600, t2, "0xe111180000d2663c0091e4f400237545b87b996b", W2, "0x0", TOK_YES, "BUY",
                                                                         15000.0, 3000.0, 0.0, 0.2, t2 + 6.0)); con.commit()
        feed.open_entries(con, 1, get_json=gamma())
        e2 = dict(con.execute("select * from entries where wallet=?", (W2,)).fetchone())
        a2, _ = enrich.evaluate(con, e2, rpc=chain_rpc(rec(W2, t2), [(W2, FUNDER, 5_000_000_000, 4480, "0xf2")]), get_json=activity({W2: rows(t2)}), now=lambda: t2 + 50)
        g = {x["class"]: x for x in a2}["C4_COFUNDED_GROUP"]
        self.assertEqual((g["wallets"]["linked_wallet"]["other_wallet"], g["wallets"]["linked_wallet"]["root"]), (W1, FUNDER))
        # same story when the common payer carries a public tag (the tag service answers with another letter case): no link
        con4, _ = db(self)
        e1 = self.setup(con4, W1, T0, cash=3000.0, price=0.2)
        enrich.evaluate(con4, e1, rpc=chain_rpc(rec(W1, T0), [(W1, RELAY, 5_000_000_000, 890, "0xf1")]), get_json=activity({W1: rows(T0)}), now=lambda: T0 + 50)
        self.assertEqual((con4.execute("select tags from addresses where address=?", (RELAY,)).fetchone()[0], con4.execute("select count(*) from links").fetchone()[0]),
                         ('["Service"]', 0))
        # same story when the common payer is a busy key: no link
        con3, _ = db(self); busy = {FUNDER: 5000}
        e1 = self.setup(con3, W1, T0, cash=3000.0, price=0.2)
        enrich.evaluate(con3, e1, rpc=chain_rpc(rec(W1, T0), [(W1, FUNDER, 5_000_000_000, 890, "0xf1")], nonce=busy), get_json=activity({W1: rows(T0)}), now=lambda: T0 + 50)
        self.assertEqual(con3.execute("select count(*) from links").fetchone()[0], 0)

    def test_an_alert_whose_line_was_lost_in_a_crash_is_written_by_the_recovery_of_the_next_start(self):
        con, path = db(self); self.setup(con, W1, T0)
        rows = {W1: [[T0 - 100, "D", None, None, 40000.0, None, None, "0xdep1"], [T0, "T", COND, "BUY", 2000.0, 0.06, 0, None]]}
        rpc = chain_rpc({"0xdep1": swap_receipt(W1, 39_991_000_000, 900)}, [(W1, FUNDER, 40_000_000_000, 880, "0xfund1"), (W1, POOL, 39_991_000_000, 900, "0xdep1")])
        real = store.append_alert_file
        class Killed(BaseException):                                           # a process that is killed raises nothing it could catch
            pass
        def dies(db_path, body):                                               # killed after the alert rows were committed, before their lines
            raise Killed()
        store.append_alert_file = dies; self.addCleanup(setattr, store, "append_alert_file", real)
        with self.assertRaises(Killed):
            enrich.work(con, path, rpc=rpc, get_json=activity(rows), now=lambda: T0 + 400)
        store.append_alert_file = real
        n = con.execute("select count(*) from alerts").fetchone()[0]
        self.assertGreater(n, 0); self.assertFalse(os.path.exists(path + ".alerts.jsonl"))
        self.assertEqual(enrich.work(con, path, rpc=rpc, get_json=activity(rows), now=lambda: T0 + 500)[0], [])   # the rows are there: no new alert,
        self.assertEqual(store.verify_alert_file(path), (n, None))                # and that pass writes the lines the failed one could not, without a restart
        os.remove(path + ".alerts.jsonl")                                         # the same store when the process died instead: the next start writes them
        self.assertEqual((cli.recover(con, path)[1], store.verify_alert_file(path)), ({"appended": n, "torn": False, "orphans": 0}, (n, None)))
        self.assertEqual((cli.recover(con, path)[1]["appended"], con.execute("select count(*) from journal where kind='recovered'").fetchone()[0]), (0, 1))

    def test_funding_logs_cut_short_by_a_node_that_is_behind_are_never_read_as_no_money_received(self):
        pad = lambda a: "0x" + "0" * 24 + a[2:]
        rows = {W1: [[T0, "T", COND, "BUY", 2000.0, 0.06, 0, None]]}            # no deposit row: only the chain shows the money
        rec = {"blockNumber": hex(450), "logs": [{"address": chainfund.USDC, "topics": [chainfund.TRANSFER, pad(FUNDER), pad(W1)],
                                                  "data": hex(5_000_000_000), "logIndex": "0x0"}]}
        inflow = [(W1, FUNDER, 5_000_000_000, 450, "0xchain1")]
        con, _ = db(self); e = self.setup(con, W1, T0)
        for served in (440, 460):                                               # the logs node stops before the transfer; or after it and before the entry
            with self.assertRaises(enrich.NotReady):
                enrich.evaluate(con, e, rpc=chain_rpc({"0xchain1": rec}, inflow, served=served), get_json=activity(rows), now=lambda: T0 + 400)
        self.assertEqual(con.execute("select count(*) from alerts").fetchone()[0], 0)       # nothing was concluded from the short answers
        alerts, _ = enrich.evaluate(con, e, rpc=chain_rpc({"0xchain1": rec}, inflow), get_json=activity(rows), now=lambda: T0 + 460)
        self.assertIn("C1_FRESH_FUNDED_BET", {a["class"] for a in alerts})
        # the window before a deposit paid by a contract: the answer must reach the deposit itself (block 900 here)
        con2, _ = db(self); e2 = self.setup(con2, W1, T0)
        dep = {W1: [[T0 - 100, "D", None, None, 40000.0, None, None, "0xdep1"], [T0, "T", COND, "BUY", 2000.0, 0.06, 0, None]]}
        receipts, sent = {"0xdep1": swap_receipt(W1, 39_991_000_000, 900)}, [(W1, FUNDER, 40_000_000_000, 880, "0xfund1")]
        with self.assertRaises(enrich.NotReady):
            enrich.evaluate(con2, e2, rpc=chain_rpc(receipts, sent, served=890), get_json=activity(dep), now=lambda: T0 + 400)
        self.assertEqual(con2.execute("select count(*) from links").fetchone()[0], 0)
        enrich.evaluate(con2, e2, rpc=chain_rpc(receipts, sent), get_json=activity(dep), now=lambda: T0 + 460)
        self.assertEqual([r[0] for r in con2.execute("select root from links")], [FUNDER])

    def test_after_an_outage_longer_than_the_watch_what_the_catch_up_stored_is_read_before_the_entry_is_closed(self):
        con, _ = db(self); self.setup(con, W1, T0)
        early = {W1: [[T0 - 100, "D", None, None, 40000.0, None, None, "0xdep1"], [T0, "T", COND, "BUY", 2000.0, 0.06, 0, None]]}
        rpc = chain_rpc({"0xdep1": swap_receipt(W1, 39_991_000_000, 900)}, [(W1, FUNDER, 40_000_000_000, 880, "0xfund1")])
        read = lambda ts: (store.checkpoint(con, "chain", {"block": 1, "t": 0, "block_ts": ts}), con.commit())   # how far the feed has read the chain
        read(T0 + 30); enrich.work(con, rpc=rpc, get_json=activity(early), now=lambda: T0 + 60)            # evaluated once; then the engine stops
        self.assertEqual(con.execute("select state from entries").fetchone()[0], "watching")
        # it restarts 25 hours after the entry. The clock says the watch is over, but the catch-up has not read that day yet:
        counts = enrich.work(con, rpc=rpc, get_json=activity(early), now=lambda: T0 + 25 * 3600)[1]
        self.assertEqual((counts["closed"], con.execute("select state from entries").fetchone()[0]), (0, "watching"))   # the entry stays open
        # the catch-up then stores a purchase of 9,000 USD made one hour after the entry, and reads on past the 24 hours
        con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("0xlate", 1, 700, T0 + 3600, "0xe111180000d2663c0091e4f400237545b87b996b", W1, "0x0",
                                                                         TOK_YES, "BUY", 30000.0, 9000.0, 0.0, 0.30, T0 + 25 * 3600 + 600.0)); con.commit()
        late = {W1: early[W1] + [[T0 + 3600, "T", COND, "BUY", 9000.0, 0.30, 0, None]]}
        read(T0 + 25 * 3600)
        alerts, counts = enrich.work(con, rpc=rpc, get_json=activity(late), now=lambda: T0 + 25 * 3600 + 1300)
        self.assertEqual(([(a["class"], a["t_alert"]) for a in alerts], counts["closed"], con.execute("select state from entries").fetchone()[0]),
                         ([("C7_HEAVY_NEWCOMER", T0 + 3600)], 1, "done"))              # dated at the purchase that reached 10,000 USD, then closed

    def test_a_missing_receipt_postpones_the_entry(self):
        con, _ = db(self); e = self.setup(con, W1, T0)
        rows = {W1: [[T0 - 100, "D", None, None, 4000.0, None, None, "0xdep1"], [T0, "T", COND, "BUY", 2000.0, 0.06, 0, None]]}
        with self.assertRaises(enrich.NotReady):
            enrich.evaluate(con, e, rpc=chain_rpc({}, []), get_json=activity(rows))
        self.assertEqual(con.execute("select count(*) from alerts").fetchone()[0], 0)


class SharedCode(unittest.TestCase):
    def test_selftests_of_the_code_shared_with_the_study(self):
        asof._selftest(); chainfund._selftest(); models._selftest()


if __name__ == "__main__":
    unittest.main()
