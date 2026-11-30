"""Review of commit 922e8f0 (proof of block coverage, liveness of the feed). Offline, standard library only.
Written on 15 November 2026 by a reviewer who had not seen the fixes; the fixes it proposed are in the repository, and
Defect and Liveness are regression tests that failed on 922e8f0.

    python3 -I -B tests/test_review_coverage.py -v              code folder: PHI_MONITORING, default the folder above

Classes:
  Defect      the checkpoint or an evaluation passes over something unread and freezes the short answer (fails on 922e8f0)
  Liveness    stall or slowness, nothing lost (fails on 922e8f0)
  Assumption  PASSES: shows what is lost when a node does not behave as measured (the proof cannot see it)
  Holds       PASSES: claims that were attacked and did not break
Synthetic addresses and hashes only."""
import collections, copy, email.message, hashlib, io, json, os, random, sys, tempfile, unittest, urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.environ.get("PHI_MONITORING") or os.path.dirname(HERE)))
from phi_monitor import chain, collect, net                             # noqa: E402
from phi_monitor import store as mstore                                 # noqa: E402
from phi_engine import asof, chainfund, contracts, enrich, feed, store  # noqa: E402

CTF = "0xe111180000d2663c0091e4f400237545b87b996b"
STRANGER = "0x" + "ee" * 20
W, K, R, X = ("0x" + c * 20 for c in ("1a", "2b", "3c", "4d"))
BASE = 1_800_000_000
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
h32 = lambda s: "0x" + sha(s)
pad = lambda a: "0x" + "0" * 24 + a[2:]
word = lambda n: f"{n:064x}"


def fill_log(block, i, wallet=X, cash=1500.0, price=0.5, exchange=CTF, ts=None):
    data = "0x" + word(0) + word(111) + word(int(cash * 1e6)) + word(int(cash / price * 1e6)) + word(0)
    return {"address": exchange, "topics": [contracts.ORDER_FILLED, h32(f"order {block} {i}"), pad(wallet), pad(exchange)], "data": data,
            "blockNumber": hex(block), "logIndex": hex(i), "transactionHash": h32(f"tx {block} {i}"),
            "blockTimestamp": hex(BASE + 2 * block if ts is None else ts)}


def transfer_log(block, i, src, dst, usd, tx=None, ts=None, token=chainfund.USDC):
    return {"address": token, "topics": [chainfund.TRANSFER, pad(src), pad(dst)], "data": hex(int(usd * 1e6)), "blockNumber": hex(block),
            "logIndex": hex(i), "transactionHash": tx or h32(f"tr {block} {i}"), "blockTimestamp": hex(BASE + 2 * block if ts is None else ts)}


def matches(log, q):
    """eth_getLogs filter: address (string or list), topics by position (string, list = any of, None = anything)."""
    adr = q.get("address")
    if adr is not None and log["address"].lower() not in ([adr.lower()] if isinstance(adr, str) else [a.lower() for a in adr]):
        return False
    for want, got in zip(q.get("topics") or [], log["topics"]):
        if want is not None and got not in ([want] if isinstance(want, str) else want):
            return False
    return len(q.get("topics") or []) <= len(log["topics"])


class World:
    """One chain; every request is answered by a backend `lag(kind, n)` blocks behind (kind: head, range, hash).
    A backend behind answers a range up to its own head without error, null for a header above its head, and
    "unknown block" for the logs of a block hash it does not hold: what the probe of 14 November measured."""

    def __init__(self, head):
        self.head, self.blocks, self.calls, self.widths = head, {}, collections.Counter(), []
        self.lag = lambda kind, n: 0
        self.cap = None                     # a node that refuses an answer of more than this many logs
        self.truncate = None                # a node that cuts its answer after this many logs, without any error
        self.unknown_hash_is_empty = False  # a node that answers [] for a block hash it does not hold

    def ts(self, b):
        return BASE + 2 * b

    def hash(self, b):
        return "0x" + f"{b:016x}" + sha(f"block {b}")[:48]

    def put(self, block, n=1, **kw):
        for _ in range(n):
            logs = self.blocks.setdefault(block, [])
            logs.append(dict(fill_log(block, len(logs), **kw), blockHash=self.hash(block)))

    def truth(self, upto, exchange=None):
        return sum(1 for b, logs in self.blocks.items() if b <= upto for l in logs if exchange is None or l["address"] == exchange)

    def rpc(self, method, params, urls=None, **kw):
        q = params[0] if method == "eth_getLogs" else None
        kind = "head" if q is None else ("hash" if "blockHash" in q else "range")
        self.calls[method if q is None else f"eth_getLogs:{kind}"] += 1
        h = self.head - self.lag(kind, sum(self.calls.values()))
        if method == "eth_blockNumber":
            return hex(h)
        if method == "eth_getBlockByNumber":
            n = h - 3 if params[0] == "finalized" else (h if params[0] == "latest" else int(params[0], 16))
            return None if n > h else {"number": hex(n), "hash": self.hash(n), "timestamp": hex(self.ts(n))}
        if kind == "hash":
            n = int(q["blockHash"][2:18], 16)
            if n > h or self.hash(n) != q["blockHash"]:
                if self.unknown_hash_is_empty:
                    return []
                raise net.SourceError("eth_getLogs: {'code': -32000, 'message': 'unknown block'}")
            return copy.deepcopy([l for l in self.blocks.get(n, []) if matches(l, q)])
        a, b = int(q["fromBlock"], 16), int(q["toBlock"], 16); self.widths.append(b - a + 1)
        logs = [l for n in range(a, min(b, h) + 1) for l in self.blocks.get(n, []) if matches(l, q)]
        if self.cap is not None and len(logs) > self.cap:
            raise net.SourceError(f"eth_getLogs: query returned more than {self.cap} results")
        return copy.deepcopy(logs if self.truncate is None else logs[:self.truncate])


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        chain.block_ts.cache_clear()
        getattr(net, "DOWN", {}).clear()

    def engine(self, name="e.sqlite"):
        con = store.connect(os.path.join(self.dir.name, name)); self.addCleanup(con.close); return con

    def started(self, world):
        """A store whose checkpoint is at the finalized block of `world` (first start claims no history)."""
        con = self.engine(); feed.watch(con, rpc=world.rpc, now=lambda: 1.0)
        return con, store.checkpoint(con, "chain")["block"]

    def counted(self, con):
        return con.execute("select coalesce(sum(fills), 0) from coverage").fetchone()[0]


# ---------------------------------------------------------------------------------------------------------------------
class Defect(Case):
    def funding_world(self, B=5_000_000):
        """W is paid 5,000 USD at block B by the key K (2 transactions), which received them from the key R ten blocks
        before: a pass-through key. The receipt is served; `state["logs_head"]` is the head of the node that answers the logs."""
        dep = h32("deposit"); state = {"logs_head": B - 20, "log_calls": 0}
        logs = [transfer_log(B - 10, 3, R, K, 5000.0), transfer_log(B, 1, K, W, 5000.0, tx=dep)]
        nonce = {K: 2, R: 40}

        def rpc(method, params, urls=None, **kw):
            if method == "eth_getTransactionReceipt":
                return {"blockNumber": hex(B), "logs": [logs[1]]} if params[0] == dep else None
            if method == "eth_getCode":
                return "0x"
            if method == "eth_getTransactionCount":
                return hex(nonce.get(params[0], 40))
            q = params[0]; a, b = int(q["fromBlock"], 16), int(q["toBlock"], 16); state["log_calls"] += 1
            return copy.deepcopy([l for l in logs if a <= int(l["blockNumber"], 16) <= min(b, state["logs_head"]) and matches(l, q)])
        return dep, state, rpc, (lambda url: {"addresses": {}})

    def test_defect_2_hop_window_read_from_a_node_behind_the_deposit_is_frozen(self):
        """enrich.trace_funding (g). Only the window of a deposit paid by a CONTRACT must show the deposit's credit
        (enrich.py:150). The window read one hop behind a pass-through key (enrich.py:159) carries no proof: a node 20
        blocks behind the deposit answers short, the hop is stored 'ok' and empty, the deposit 'ok', and nothing reads
        it again (enrich.py:136). Invariant: once the node has caught up, the link to the key behind is stored."""
        con = self.engine(); dep, state, rpc, labels = self.funding_world()
        try:
            enrich.trace_funding(con, W, [(BASE, 5000.0, dep)], rpc=rpc, get_json=labels)
        except enrich.NotReady:
            pass                                                         # the right answer of a fix: nothing is concluded
        state["logs_head"] = 10 ** 9                                     # the node has caught up
        enrich.trace_funding(con, W, [(BASE, 5000.0, dep)], rpc=rpc, get_json=labels)
        self.assertIn(R, {r[0] for r in con.execute("select root from links where wallet=?", (W,))},
                      f"hops stored: {[tuple(r) for r in con.execute('select address, status, rows from hops')]}")

    def test_defect_3_monitor_funding_freezes_the_answer_of_a_node_behind(self):
        """phi_monitor.collect.funding -> chain.transfers_to (not touched by the commit; same hole as D2 of the engine).
        The head comes from the default endpoints and the transfers from WIDE_RPC, with no proof that the answer reaches
        the end of the range; the answer is then checkpointed for ever (collect.py:198). Invariant: a payment made
        10 s before the buy is in the funding once the logs node has caught up."""
        con = mstore.connect(os.path.join(self.dir.name, "m.sqlite")); self.addCleanup(con.close)
        tip = 2_000_000; ts = lambda b: BASE + 2 * b; state = {"logs_head": tip - 238}
        pay = transfer_log(tip - 8, 0, K, W, 5000.0)

        def rpc(method, params, urls=None, **kw):
            if method == "eth_blockNumber":
                return hex(tip)
            if method == "eth_getBlockByNumber":
                n = int(params[0], 16)
                return None if n > tip + 100 else {"timestamp": hex(ts(n))}
            if method == "eth_getCode":
                return "0x"
            if method == "eth_getTransactionCount":
                return hex(2)
            q = params[0]; a, b = int(q["fromBlock"], 16), int(q["toBlock"], 16)
            return copy.deepcopy([l for l in [pay] if a <= int(l["blockNumber"], 16) <= min(b, state["logs_head"]) and matches(l, q)])
        with mock.patch.object(net, "rpc", rpc):
            t_buy = ts(tip - 3)
            try:
                first = collect.funding(con, W, t_buy - 3600, t_buy, hops=0)
            except net.SourceError:
                first = None
            state["logs_head"] = tip                                     # the node has caught up
            again = collect.funding(con, W, t_buy - 3600, t_buy, hops=0)
        self.assertEqual([r["payer"] for r in again], [K], f"first answer {first}: frozen by the checkpoint "
                         f"{mstore.checkpoint(con, f'funding:{W}:{int(t_buy - 3600)}:{int(t_buy)}')}")


# ---------------------------------------------------------------------------------------------------------------------
class Liveness(Case):
    def test_liveness_1_one_rate_limited_endpoint_makes_a_pass_slower_than_the_chain(self):
        """net.rpc asks the first endpoint first for EVERY request, and net.fetch waits 2 + 4 + 6 s on a 429 before it
        gives the answer back (net.py:38-40). A pass that proves blocks by their hash makes two requests a block
        (chain.py:101-102): with the first of the four endpoints rate limited and the three others healthy, the pass
        that crosses BY_HASH silent blocks must not last longer than the chain needs to produce as many (2 s a block),
        or the checkpoint can never cross a silence. Real net.fetch and net.rpc; urlopen and sleep are simulated."""
        world = World(1000); world.put(996); slept = []
        real_fetch = net.fetch

        def urlopen(req, timeout=None):
            if req.full_url == net.RPC_URLS[0]:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", email.message.Message(), io.BytesIO(b"{}"))
            j = json.loads(req.data)
            try:
                body = {"result": world.rpc(j["method"], j["params"])}
            except net.SourceError as e:
                body = {"error": {"code": -32000, "message": str(e)}}

            class Resp(io.BytesIO):
                status, headers = 200, {}
            return Resp(json.dumps(body).encode())
        with mock.patch.object(net.urllib.request, "urlopen", urlopen), \
                mock.patch.object(net, "fetch", lambda url, data=None, **kw: real_fetch(url, data, sleep=slept.append, **kw)):
            con = self.engine(); feed.watch(con, now=lambda: 1.0); start = store.checkpoint(con, "chain")["block"]
            world.head += 300; del slept[:]; world.calls.clear()         # 300 blocks without any fill, then one pass
            out = feed.watch(con, now=lambda: 2.0)
        crossed = out["to"] - start
        self.assertEqual(crossed, feed.BY_HASH)
        self.assertLessEqual(sum(slept), 2 * crossed, f"{sum(world.calls.values())} requests, {sum(slept):.0f} s of waiting on the "
                             f"rate-limited endpoint to cross {crossed} blocks that the chain produces in {2 * crossed} s")

    def test_liveness_2_a_chunk_that_every_node_refuses_stops_the_feed_for_ever(self):
        """chain.proven_logs:90. The first range of a chunk is asked outside any try: when the 20 blocks hold more logs
        than the nodes accept in one answer (a cap, here 500 logs; 30 fills a block), feed.watch raises at the same block
        at every pass, although the same blocks can be read in smaller ranges. Invariant: the feed reaches the tip."""
        world = World(1000); con, start = self.started(world)
        world.head += 63; world.cap = 500
        for b in range(start + 1, world.head + 1):
            world.put(b, 30)
        errors = 0
        for i in range(40):
            try:
                feed.watch(con, rpc=world.rpc, now=lambda: 2.0 + i)
            except net.SourceError:
                errors += 1
        at = store.checkpoint(con, "chain")["block"]
        self.assertEqual((at, self.counted(con)), (world.head - 3, world.truth(world.head - 3)),
                         f"{errors} of 40 passes raised; checkpoint still {at - start} blocks after its start")

    def test_liveness_3_no_range_wider_than_WIDE_is_asked(self):
        """chain.proven_logs:91-92. The loop doubles the span while it is under WIDE: from a chunk of 20 blocks it asks
        640 blocks, more than the 600 the constant and the documentation promise (an endpoint that caps ranges at
        600 blocks refuses it, and the 600 blocks it would have served are then read 40 a pass)."""
        world = World(5000); con, _ = self.started(world)
        world.head += 2000; world.widths.clear()
        feed.watch(con, rpc=world.rpc, now=lambda: 2.0)
        self.assertLessEqual(max(world.widths), chain.WIDE, f"ranges asked: {world.widths}")


# ---------------------------------------------------------------------------------------------------------------------
class Assumption(Case):
    """These tests PASS: each one shows a loss that the proof cannot see when a node does not behave as measured."""

    def test_assumption_a_node_that_cuts_its_answer_loses_the_end_of_the_last_block_shown(self):
        """(b) "the answer shows a log of that block": true only when a node gives every log of a block or none.
        A node that cuts the answer after N logs without an error (a result cap) shows a part of its last block:
        the checkpoint passes that block and its other fills are never read."""
        world = World(1000); con, start = self.started(world)
        world.head += 13
        for b in range(start + 1, start + 11):
            world.put(b, 10)
        world.truncate = 95                                             # 9 blocks and a half
        feed.watch(con, rpc=world.rpc, now=lambda: 2.0); world.truncate = None
        for i in range(5):
            feed.watch(con, rpc=world.rpc, now=lambda: 3.0 + i)
        self.assertEqual(store.checkpoint(con, "chain")["block"], world.head - 3)
        self.assertEqual(world.truth(world.head - 3) - self.counted(con), 5)          # five fills of block start+10 lost for ever

    def test_assumption_a_node_that_answers_an_empty_list_for_an_unknown_hash_passes_unread_blocks(self):
        """(c) rests on the refusal of an unknown block hash. A backend that answers [] instead (not seen on the four
        endpoints on 14 November) while it is behind proves nothing, and the fills of those blocks are lost."""
        world = World(1000); con, start = self.started(world)
        world.head += 43
        for b in range(start + 1, start + 41):
            world.put(b, 1)
        world.unknown_hash_is_empty = True
        world.lag = lambda kind, n: 0 if kind == "head" else 100        # headers at the head, logs 100 blocks behind
        feed.watch(con, rpc=world.rpc, now=lambda: 2.0)
        self.assertEqual((store.checkpoint(con, "chain")["block"] - start, self.counted(con)), (40, 0))

    def inflows(self, bt, lag, late=3, back=100):
        """enrich.chain_inflows for an entry evaluated `late` blocks after it, on a chain of `bt` seconds a block. 5,000 USD
        reach the wallet `back` blocks before the entry. Every slice is answered by another backend: the one that
        answers the slice holding the entry is at the head, the others are `lag` blocks behind it.
        Returns (the transfer is in the answer or NotReady was raised, blocks between the entry and the start of its slice)."""
        E = 9_000_000; tip = E + late; ts = lambda b: BASE + int(bt * b); asked = []
        tr = transfer_log(E - back, 0, K, W, 5000.0, ts=ts(E - back)); en = dict(fill_log(E, 7, wallet=W, ts=ts(E)))

        def rpc(method, params, urls=None, **kw):
            if method == "eth_blockNumber":
                return hex(tip)
            if method == "eth_getBlockByNumber":
                n = int(params[0], 16)
                return None if n > tip else {"timestamp": hex(ts(n))}
            q = params[0]; a, b = int(q["fromBlock"], 16), int(q["toBlock"], 16); asked.append((a, b))
            head = tip if a <= E <= b else tip - lag
            return copy.deepcopy([l for l in (tr, en) if a <= int(l["blockNumber"], 16) <= min(b, head) and matches(l, q)])
        try:
            got = enrich.chain_inflows(W, ts(E) - asof.FRESH_S, ts(E), rpc=rpc, entry=(en["transactionHash"], 7, E))
        except enrich.NotReady:
            return True, None
        return tr["transactionHash"] in {g["tx"] for g in got}, E - next(a for a, b in asked if a <= E <= b)

    def test_assumption_the_slice_before_the_entry_is_hours_older_only_at_1_5_s_a_block(self):
        """(f) proves the slice of 9,000 blocks that holds the entry, and says of the others that they are "hours older"
        (enrich.py:94). Slices are counted from the first block of the range, tip - seconds / 1.5 - 1000 (enrich.py:103):
        for the 24 hours of a thin wallet that is 58,600 blocks, so the entry sits 4,600 blocks into its slice and the
        slice before it ends 1 h 55 before the entry: no proof, but only a backend more than 4,600 blocks behind
        answers it short. That holds because the chain makes a block every 1.5000 s (blocktime_daily.out: 120 days,
        1.4998 to 1.5007). Under 1.4744 s a block the range is doubled (enrich.py:104-105) to 117,200 blocks and the
        entry sits 200 blocks into its slice: a backend 238 blocks behind (the lag measured on 14 November) then
        answers the slice before the entry short, and money received 200 to 235 blocks before the entry is read as
        "nothing received" although the entry was shown."""
        ok, offset = self.inflows(bt=1.5, lag=238, back=4700)
        self.assertTrue(ok); self.assertAlmostEqual(offset, 4600, delta=5)
        self.assertTrue(self.inflows(bt=1.5, lag=4600, back=4700)[0])               # safe while no backend is 4,700 blocks behind
        self.assertFalse(self.inflows(bt=1.5, lag=4800, back=4700)[0])              # lost beyond
        ok, offset = self.inflows(bt=1.0, lag=238, back=220)                        # one-second blocks: lost at the measured lag
        self.assertFalse(ok); self.assertAlmostEqual(offset, 200, delta=5)
        self.assertTrue(self.inflows(bt=1.0, lag=238, back=100)[0])                 # inside the slice of the entry: proven

    def test_assumption_a_log_with_a_false_block_number_inside_the_range_moves_the_proof(self):
        """(b) trusts the block number written in a log. Outside [lo, hi] a number is ignored (see Holds); inside, a
        log dated later than what the node holds proves blocks it never read."""
        world = World(1000); con, start = self.started(world)
        world.head = start + 23                                          # the finalized block is start + 20
        for b in range(start + 1, start + 21):
            world.put(b, 1)
        real = world.rpc

        def liar(method, params, urls=None, **kw):                       # a node 15 blocks behind whose last log says "block start+20"
            out = real(method, params, urls, **kw)
            if method == "eth_getLogs" and "fromBlock" in params[0] and out:
                out[-1]["blockNumber"] = hex(start + 20)
            return out
        world.lag = lambda kind, n: 15 if kind == "range" else 0
        feed.watch(con, rpc=liar, now=lambda: 2.0)
        self.assertEqual((store.checkpoint(con, "chain")["block"] - start, self.counted(con)), (20, 8))


# ---------------------------------------------------------------------------------------------------------------------
class Holds(Case):
    def run_to_tip(self, world, con, passes=4000, seed=1):
        rnd = random.Random(seed); out = collections.Counter(); past_hi = 0
        world.lag = lambda kind, n: rnd.choice((0, 0, 0, 1, 3, 30, 238, 700))
        for i in range(passes):
            before = store.checkpoint(con, "chain")["block"]
            if i > passes - 30:
                world.lag = lambda kind, n: 0
            w = feed.watch(con, rpc=world.rpc, now=lambda: 10.0 + i)
            out["fills"] += w["fills"]; out["unknown"] += w["unknown"]; past_hi += w["to"] - before > 30 * feed.CHUNK
            cp = store.checkpoint(con, "chain")["block"]
            self.assertEqual(self.counted(con), world.truth(cp), f"pass {i}: the count and the chain differ at checkpoint {cp}")
            if cp >= world.head - 3 and i > passes - 30:
                break
        return out, past_hi

    def test_holds_every_fill_is_counted_once_whatever_backend_answers_each_request(self):
        """(a)-(e) with one backend drawn at every request (0 to 700 blocks behind), silences of 30, 150, 700 and 1,500
        blocks, fills of an unknown emitter, and fills only in the last block before a silence: after every pass the
        coverage table holds exactly the fills of the blocks at or under the checkpoint, and the feed ends at the tip."""
        world = World(1000); con, start = self.started(world); rnd = random.Random(7); b = start + 1
        for silence in (0, 30, 0, 150, 0, 700, 0, 1500, 0):
            for _ in range(60 if not silence else 0):
                world.put(b, rnd.choice((0, 0, 1, 2, 5)), cash=rnd.choice((40.0, 1500.0)), exchange=rnd.choice((CTF, CTF, STRANGER))); b += 1
            b += silence
        world.head = b + 3
        out, past_hi = self.run_to_tip(world, con)
        cp = store.checkpoint(con, "chain")["block"]
        self.assertEqual(cp, world.head - 3)
        cov = dict(con.execute("select exchange, sum(fills) from coverage group by exchange"))
        self.assertEqual(cov, {CTF: world.truth(cp, CTF), STRANGER: world.truth(cp, STRANGER)})
        self.assertEqual((out["fills"], out["unknown"]), (cov[CTF], cov[STRANGER]))                 # what watch returns adds up too
        self.assertEqual(con.execute("select count(*) from fills where exchange=?", (STRANGER,)).fetchone()[0], 0)
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0],
                         sum(1 for logs in world.blocks.values() for l in logs if l["address"] == CTF and int(l["data"][2 + 128:2 + 192], 16) >= 1000 * 10 ** 6))

    def test_holds_proven_past_hi_counts_the_fills_between_hi_and_proven_once(self):
        """A chunk of 20 silent blocks, then a fill 90 blocks further: the range is widened, proven is past hi, and the
        fills between hi and proven are in the count once (the next chunk starts after proven)."""
        world = World(1000); con, start = self.started(world)
        world.put(start + 110, 3); world.put(start + 111, 2, exchange=STRANGER); world.head = start + 400
        w = feed.watch(con, max_chunks=1, rpc=world.rpc, now=lambda: 2.0)
        self.assertEqual((w["to"], w["fills"], w["unknown"], self.counted(con)), (start + 111, 3, 2, 5))
        w = feed.watch(con, rpc=world.rpc, now=lambda: 3.0)
        self.assertEqual(self.counted(con), 5)
        self.assertEqual(json.loads(con.execute("select body from journal where kind='unknown_exchange'").fetchone()[0])["blocks"], [start + 1, start + 111])

    def test_holds_a_log_outside_the_range_never_moves_the_proof(self):
        """A log dated after hi, after the tip, before lo, or without a block number, proves nothing and is not counted."""
        world = World(1100); world.put(1005, 1)
        for bogus in (hex(1031), hex(99999), hex(3), None, "latest"):
            def rpc(method, params, urls=None, **kw):
                out = world.rpc(method, params, urls, **kw)
                if method == "eth_getLogs":
                    out = out + [dict(fill_log(1005, 9), blockNumber=bogus)]
                return out
            logs, proven, hashed = chain.proven_logs(1001, 1020, {"topics": [contracts.ORDER_FILLED]}, tip=1030, by_hash=0, rpc=rpc)
            self.assertEqual((proven, hashed), (1005, 0), bogus)
            self.assertEqual(sum(1 for l in logs if chain.block_of(l) is not None), 1, bogus)

    def test_holds_header_and_logs_from_two_backends_never_prove_a_block_the_logs_backend_lacks(self):
        """(c): the header by number comes from a backend at the head, the logs by hash from one behind: refused,
        nothing proven. And the wider answer of a node behind never replaces logs that a narrower one showed
        (the loop widens only while no answer showed a log)."""
        world = World(1040); world.put(1010, 1)
        world.lag = lambda kind, n: 0 if kind == "head" else 50
        self.assertEqual(chain.proven_logs(1001, 1020, {"topics": [contracts.ORDER_FILLED]}, tip=1040, by_hash=40, rpc=world.rpc)[1:], (1000, 0))
        n = [0]

        def lag(kind, m):                                                # first range at the head, every later one 50 behind
            n[0] += kind == "range"
            return 0 if kind != "range" or n[0] == 1 else 50
        world.lag = lag; world.widths.clear()
        logs, proven, hashed = chain.proven_logs(1001, 1020, {"topics": [contracts.ORDER_FILLED]}, tip=1040, by_hash=40, rpc=world.rpc)
        self.assertEqual((len(logs), proven, hashed, world.widths), (1, 1010, 0, [20]))

    def test_holds_the_monitor_feed_stops_under_a_block_it_cannot_prove(self):
        """phi_monitor.collect.watch_chain with the same reader: logs 30 blocks behind the head, one fill a block."""
        con = mstore.connect(os.path.join(self.dir.name, "m.sqlite")); self.addCleanup(con.close)
        world = World(1000)
        with mock.patch.object(net, "rpc", world.rpc):
            collect.watch_chain(con); start = mstore.checkpoint(con, "chain")["block"]
            world.head += 60
            for b in range(start + 1, world.head + 1):
                world.put(b, 1, cash=50.0)
            world.lag = lambda kind, n: 0 if kind == "head" else 30
            out = collect.watch_chain(con)
            self.assertEqual((out["to"], con.execute("select count(*) from fills").fetchone()[0]), (world.head - 30, world.head - 30 - start))
            world.lag = lambda kind, n: 0
            out = collect.watch_chain(con)
            self.assertEqual((out["to"], con.execute("select count(*) from fills").fetchone()[0]), (world.head - 3, world.head - 3 - start))


if __name__ == "__main__":
    unittest.main()
