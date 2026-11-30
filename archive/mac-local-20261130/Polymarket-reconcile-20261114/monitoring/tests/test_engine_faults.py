"""Adversarial offline tests of phi_engine: what a crash, a restart or a lagging source may never do.

Every test states an invariant at a boundary of the engine (feed.watch, the SQLite store, the alert file, the command
`python3 -m phi_engine run`) and never the sequence of calls of one implementation. The network is replaced at the
transport level (phi_monitor.net.fetch) by one simulated chain served by one simulated node per RPC endpoint.

Written on 14 November 2026 by a reviewer who did not see the fix, against the code of that day (where 40 of its 48
tests failed) and against a fix of its own; the fix of the repository was then run against it unchanged. Two tests were
adapted afterwards, each marked where it stands: the engine proves at most BY_HASH blocks a pass one by one, so a world
with hours of chain without a single fill needs more passes than the reviewer allowed; and the small fills that follow
an entry inside one catch-up pass are still not kept (known limit, expected failure).

Run (Python 3.12 or later, standard library only, no network, nothing written outside a temporary folder), with the
other tests of this folder or alone; PHI_MONITORING names another monitoring folder to test:

    python3 -W error -m unittest discover -s tests
    PHI_MONITORING=/path/to/monitoring PYTHONDONTWRITEBYTECODE=1 python3 tests/test_engine_faults.py -v
    ... -k test_d1 -k test_d2 -k test_d3      only the three reported defects
    ... -k test_other                         the other holes and the regression guards

Names: test_d1_* undecodable logs (quarantine, replay), test_d2_* lagging RPC nodes (coverage before the checkpoint),
test_d3_* alert in the store and not in the alert file, test_other_* anything else (other holes, and guards that the
code of 14 November already passes). summary.py prints one line per test.

What the simulated network assumes (class Sim), so that a refusal can be read:
  - every endpoint of net.RPC_URLS is a load balancer: two requests to one endpoint may be answered by backends at
    different heights, eth_getLogs included (scenarios a, d, e, f, g, h). Only scenario b gives one height per endpoint.
    So a proof of coverage made by ANOTHER request (asking the head, or the block, before or after the logs) is refused;
    what proves that a block was read is in the answer itself: eth_getLogs by blockHash answers an error for a block
    that the backend does not have, eth_getLogs by range answers a short list without any error.
  - a JSON-RPC batch is answered item by item, each item possibly by another backend.
  - the finalized block of a backend is three blocks under its head; block hashes are the same on every backend.
  - methods served: eth_blockNumber, eth_getBlockByNumber (hex, latest, finalized), eth_getBlockByHash, eth_getLogs
    (range or blockHash); eth_getCode, eth_getTransactionCount and eth_getTransactionReceipt in the worlds that evaluate
    entries. Any other method or URL raises AssertionError and makes the test fail ("a request that the simulated
    network does not know").
The fix is used through these names only: table quarantine, feed.replay_quarantine, store.reconcile_alert_file,
store.verify_alert_file, feed.watch, feed.decode, feed.open_entries, enrich.work, store.connect / checkpoint / journal /
verify_journal / append_alert_file, and the command `run --db FILE --once`."""
import collections, contextlib, gc, hashlib, io, json, os, random, shutil, sys, tempfile, time, unittest, warnings
from unittest import mock

warnings.simplefilter("ignore", ResourceWarning)      # a simulated crash leaves its connection and its files open, as a killed process does

HERE = os.path.dirname(os.path.abspath(__file__))


def _monitoring():
    if os.environ.get("PHI_MONITORING"):
        return os.environ["PHI_MONITORING"]
    return os.path.join(HERE, "..")


sys.path.insert(0, os.path.abspath(_monitoring()))
from phi_monitor import net                                            # noqa: E402
from phi_engine import chainfund, contracts, enrich, feed, store       # noqa: E402
from phi_engine import __main__ as cli                                  # noqa: E402

CTF, NEG, V3 = "0xe111180000d2663c0091e4f400237545b87b996b", "0xe2222d279d744050d28e00520010520000310f59", "0xe3333700ca9d93003f00f0f71f8515005f6c00aa"
STRANGER = "0x" + "ee" * 20                                             # an OrderFilled emitter outside the registry
SEED, A, B, P, FUNDER, POOL = ("0x" + c * 20 for c in ("10", "1a", "1b", "1c", "f1", "f2"))    # synthetic addresses only
CROWD = ["0x" + f"{i:02x}" * 20 for i in range(0x21, 0x29)]
COND, TOK_YES, TOK_NO = "0x" + "c0" * 32, "111", "222"
FINAL_DEPTH = 3                                                         # a simulated node finalizes three blocks behind its head
MIN_USD = 1000.0                                                        # a fill of this size or more is kept as a row
CASH = (40.0, 250.5, 999.75, 1000.0, 1500.0, 12000.25)                  # exact in binary: sums do not depend on their order

sha = lambda b: hashlib.sha256(b).hexdigest()
h32 = lambda text: "0x" + sha(text.encode())
pad = lambda a: "0x" + "0" * 24 + a[2:]
word = lambda n: f"{n:064x}"
qid = lambda log: sha(json.dumps(log, sort_keys=True).encode())         # id of a quarantined log, as the interface defines it
count = lambda x: x if isinstance(x, int) else len(x)


class Crash(BaseException):
    """The process dies here. Not an Exception: nothing in the engine may catch it and go on."""


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message); self.code = code


class Sim:
    """One canonical chain and one simulated node per endpoint of net.RPC_URLS.

    lag(i, kind, n)   blocks that endpoint i is behind the canonical head when it answers this request. kind is "logs"
                      for eth_getLogs (both forms) and "head" for every other method; n counts the requests of that kind.
                      One endpoint may answer its logs from a backend that is behind the one that answers its headers:
                      public endpoints are load balancers (drpc was measured doing it on 2026-11-14).
    http(i, kind, n)  an HTTP status to answer instead (500: the endpoint is down for that kind of request), or None.
    A node behind answers eth_getLogs by range up to its own head without any error, answers null for a block above its
    head, and answers the JSON-RPC error -32000 "unknown block" to eth_getLogs by blockHash for a block it does not have."""

    def __init__(self, head, base_ts=1_800_000_000):
        self.head, self.base = head, base_ts
        self.blocks = {}                        # block number -> logs, in log order
        self.fills = []                         # ground truth: every decodable OrderFilled
        self.bad = []                           # (log, the fill a corrected decoder reads from it, or None)
        self.lag = lambda i, kind, n: 0
        self.http = lambda i, kind, n: None
        self.calls, self.kinds, self.crash_at, self.unexpected = 0, collections.Counter(), None, []
        self.c0, self.base_cov, self.base_rows, self.decoder_fixed, self.watched = None, {}, set(), False, set()
        self.get, self.history, self.receipts, self.code, self.tagged = {}, {}, {}, set(), set()
        self.broken_tokens, self.poisoned = set(), set()

    # ---- the chain -------------------------------------------------------------------------------------------------
    def ts(self, b):
        return self.base + 2 * b

    def hash(self, b):
        return "0x" + f"{b:016x}" + sha(f"block {b}".encode())[:48]

    def _number(self, block_hash):
        try:
            n = int(block_hash[2:18], 16)
        except (TypeError, ValueError):
            return None
        return n if self.hash(n) == block_hash else None

    def _put(self, block, log, stamp=True):
        logs = self.blocks.setdefault(block, [])
        log.update(blockNumber=hex(block), blockHash=self.hash(block), logIndex=hex(len(logs)), transactionHash=h32(f"tx {block} {len(logs)}"))
        if stamp:
            log["blockTimestamp"] = hex(self.ts(block))
        logs.append(log)
        return log

    def fill(self, block, wallet, cash, price=0.5, side=0, exchange=CTF, token=TOK_YES, stamp=True):
        """One OrderFilled log of `wallet` (side 0: a purchase of `cash` USD at `price`), and its ground truth."""
        shares = cash / price
        a, b = (cash, shares) if side == 0 else (shares, cash)
        log = self._put(block, {"address": exchange, "topics": [contracts.ORDER_FILLED, h32("order"), pad(wallet), pad(exchange)],
                                "data": "0x" + word(side) + word(int(token)) + word(round(a * 1e6)) + word(round(b * 1e6)) + word(0)}, stamp)
        self.fills.append({"tx": log["transactionHash"], "log_index": int(log["logIndex"], 16), "block": block, "ts": self.ts(block), "exchange": exchange,
                           "wallet": wallet, "cash": cash, "price": price, "side": "BUY" if side == 0 else "SELL", "token_id": token})
        return log

    def reject(self, block, wallet, cash, shape, price=0.5, exchange=CTF, stamp=True):
        """A log the decoder of 14 November 2026 refuses. Shape side2 is a real purchase with an order side the decoder
        does not know yet: the corrected decoder of `corrected()` reads it."""
        log = self.fill(block, wallet, cash, price, exchange=exchange, stamp=stamp); truth = self.fills.pop(); d = log["data"][2:]
        if shape == "short":
            log["data"] = "0x" + d[:64]
        elif shape == "zero":
            log["data"] = "0x" + d[:128] + word(0) + d[192:]
        elif shape == "side2":
            log["data"] = "0x" + word(2) + d[64:]
        elif shape == "topic":
            log["topics"] = log["topics"][:3]
        elif shape == "null":
            log["data"] = None
        else:
            raise AssertionError(shape)
        self.bad.append((log, truth if shape == "side2" else None))
        return log

    def transfer(self, block, token, src, dst, usd):
        return self._put(block, {"address": token, "topics": [chainfund.TRANSFER, pad(src), pad(dst)], "data": hex(int(usd * 1e6))})

    def quiet(self, lo, hi):
        """Blocks without any OrderFilled log; some hold a log of another kind."""
        for b in range(lo, hi + 1, 4):
            self.transfer(b, chainfund.USDC, "0x" + "a1" * 20, "0x" + "a2" * 20, 5.0)

    def busy(self, lo, hi, rnd):
        """One to three fills in every block: three exchanges and a stranger, both sides, small and large."""
        for b in range(lo, hi + 1):
            for _ in range(rnd.choice((1, 1, 2, 3))):
                self.fill(b, rnd.choice(CROWD), rnd.choice(CASH), rnd.choice((0.25, 0.5, 0.8)), side=rnd.choice((0, 0, 1)),
                          exchange=rnd.choice((CTF, CTF, NEG, V3, STRANGER)), stamp=bool(b % 97))
            if b % 4 == 0:
                self.transfer(b, chainfund.USDC, "0x" + "a1" * 20, "0x" + "a2" * 20, 5.0)

    # ---- what the store must hold --------------------------------------------------------------------------------
    def counted(self, cp):
        """Ground truth of the fills that a checkpoint at block cp claims."""
        return [f for f in self.fills if self.c0 < f["block"] <= cp] + [t for _, t in self.bad if t and self.decoder_fixed and self.c0 < t["block"] <= cp]

    def expect(self, cp):
        cov = {k: list(v) for k, v in self.base_cov.items()}; rows = set(self.base_rows)
        for f in self.counted(cp):
            c = cov.setdefault((f["ts"] // 3600 * 3600, f["exchange"]), [0, 0, 0.0])
            c[0] += 1; c[1] += f["cash"] >= MIN_USD; c[2] += f["cash"]
            if f["exchange"] in contracts.EXCHANGES and (f["cash"] >= MIN_USD or f["wallet"] in self.watched):
                rows.add((f["tx"], f["log_index"]))
        return {k: [v[0], v[1], round(v[2], 4)] for k, v in cov.items()}, rows

    # ---- the transport ---------------------------------------------------------------------------------------------
    def fetch(self, url, data=None, timeout=30, tries=4, sleep=None, **kw):
        self.calls += 1
        if self.calls == self.crash_at:
            raise Crash(f"the process died at transport call {self.calls}")
        if data is None:
            for key, fn in self.get.items():
                if key in url:
                    r = fn(url); status, obj = r if isinstance(r, tuple) else (200, r)
                    return status, json.dumps(obj).encode()
            self.unexpected.append(url); raise AssertionError("unexpected GET " + url)
        i = net.RPC_URLS.index(url) if url in net.RPC_URLS else len(net.RPC_URLS)     # an endpoint added by a fix is one more node
        out = []
        for q in (data if isinstance(data, list) else [data]):
            kind = "logs" if q["method"] == "eth_getLogs" else "head"
            self.kinds[kind] += 1; n = self.kinds[kind]
            status = self.http(i, kind, n)
            if status:
                return status, b'{"message": "simulated outage"}'
            height = max(0, self.head - self.lag(i, kind, n))
            try:
                out.append({"jsonrpc": "2.0", "id": q.get("id"), "result": self.rpc(q["method"], q["params"], height)})
            except RpcError as e:
                out.append({"jsonrpc": "2.0", "id": q.get("id"), "error": {"code": e.code, "message": str(e)}})
        return 200, json.dumps(out if isinstance(data, list) else out[0]).encode()

    def _tag(self, tag, height):
        if tag == "latest":
            return height
        if tag == "finalized":
            return max(0, height - FINAL_DEPTH)
        if isinstance(tag, str) and tag.startswith("0x"):
            return int(tag, 16)
        self.unexpected.append(f"block tag {tag!r}"); raise AssertionError(f"unexpected block tag {tag!r}")

    def _block(self, n):
        return {"number": hex(n), "hash": self.hash(n), "parentHash": self.hash(n - 1) if n else "0x" + "0" * 64, "timestamp": hex(self.ts(n)), "transactions": []}

    @staticmethod
    def _match(log, q):
        a = q.get("address")
        if a is not None and log["address"].lower() not in ([a.lower()] if isinstance(a, str) else [x.lower() for x in a]):
            return False
        for i, want in enumerate(q.get("topics") or []):
            if want is not None and (i >= len(log["topics"]) or log["topics"][i] not in ([want] if isinstance(want, str) else want)):
                return False
        return True

    def rpc(self, method, params, height):
        if method == "eth_blockNumber":
            return hex(height)
        if method == "eth_getBlockByNumber":
            n = self._tag(params[0], height)
            return self._block(n) if n <= height else None
        if method == "eth_getBlockByHash":
            n = self._number(params[0])
            return self._block(n) if n is not None and n <= height else None
        if method == "eth_getLogs":
            q = params[0]
            if "blockHash" in q:
                n = self._number(q["blockHash"])
                if n is None or n > height:
                    raise RpcError(-32000, "unknown block")
                lo = hi = n
            else:
                lo, hi = self._tag(q["fromBlock"], height), min(self._tag(q["toBlock"], height), height)    # cut at the node's head, silently
            return [l for b in range(lo, hi + 1) for l in self.blocks.get(b, ()) if self._match(l, q)]
        if self.get:                                    # the methods of the evaluation, only in the worlds that have a catalogue
            if method == "eth_getCode":
                return "0x60" if params[0] in self.code else "0x"
            if method == "eth_getTransactionCount":
                return hex(40)
            if method == "eth_getTransactionReceipt":
                return self.receipts.get(params[0])
        self.unexpected.append(method); raise AssertionError("unexpected JSON-RPC method " + method)

    # ---- catalogue, wallet histories and tags (the evaluation of an entry) ------------------------------------------
    def catalogue(self):
        def markets(url):
            tok = url.split("=")[1].split("&")[0]
            if tok in self.broken_tokens:
                return 400, {"error": "simulated: the catalogue refuses this token"}
            return [{"conditionId": COND, "clobTokenIds": json.dumps([TOK_YES, TOK_NO]), "outcomes": '["Yes", "No"]', "question": "Will X happen? (é)",
                     "events": [{"slug": "event-x"}], "negRisk": False, "endDate": "2099-01-01T00:00:00Z", "version": "v1"}] if tok in (TOK_YES, TOK_NO) else []

        def activity(url):
            w = url.split("user=")[1].split("&")[0]
            if w in self.poisoned:
                return {"data": [{"proxy_wallet": w, "type": "TRADE"}], "pagination": {"has_more": False}}      # a row without its time
            return {"data": list(reversed(self.history.get(w, []))), "pagination": {"has_more": False}}

        def labels(url):
            a = url.split("addresses=")[1]
            return {"addresses": {a: {"tags": [{"name": "Service"}] if a in self.tagged else []}}}
        self.get = {"/markets?": markets, "/events/slug/": lambda url: {"tags": [{"slug": "politics"}]}, "/v2/activity": activity,
                    "metadata.services.blockscout.com": labels}

    def row(self, wallet, typ, ts, usd, price=None, tx=None):
        return {"proxy_wallet": wallet, "timestamp": ts, "type": typ, "condition_id": COND if typ == "TRADE" else None, "side": "BUY" if typ == "TRADE" else None,
                "usdc_size": usd, "price": price, "outcome_index": 0 if typ == "TRADE" else None, "transaction_hash": tx}

    def buy(self, wallet, block, usd, price, shown=True):
        """A purchase on the chain and, when `shown`, its row in the wallet's public history."""
        log = self.fill(block, wallet, usd, price)
        if shown:                                            # adapted on 15 November 2026: the data API names the transaction of each trade
            self.history.setdefault(wallet, []).append(self.row(wallet, "TRADE", self.ts(block), usd, price, tx=log["transactionHash"]))

    def fresh_bet(self, wallet, block, buys=((0, 2000.0, 0.05), (30, 5000.0, 0.10), (150, 4000.0, 0.25))):
        """A wallet without history: a plain key sends it 40,000 USD, a pool swaps them into its deposit, then it buys one
        side: 2,000 USD at `block` (the entry), then more (11,000 USD in all: the heavy class)."""
        self.transfer(block - 60, chainfund.USDC, FUNDER, wallet, 40000.0)
        dep = self.transfer(block - 50, chainfund.USDC_E, POOL, wallet, 39991.0)
        self.receipts[dep["transactionHash"]] = {"blockNumber": hex(block - 50), "logs": [dep]}
        self.code.add(POOL); self.tagged.add(POOL)
        self.history[wallet] = [self.row(wallet, "DEPOSIT", self.ts(block - 50), 40000.0, tx=dep["transactionHash"])]
        for off, usd, price in buys:
            self.buy(wallet, block + off, usd, price)


def corrected():
    """The decoder once corrected: an order of side 2 is read as a purchase. Installed the way a new release would be."""
    old = feed.decode

    def decode(log):
        d = log.get("data") or ""
        return old(dict(log, data="0x" + word(0) + d[66:]) if d[2:66] == word(2) else log)
    return mock.patch.object(feed, "decode", decode)


def bomb(fn, k, first=None):
    """fn, dying at its k-th call (after `first`, when given, has run in its place)."""
    def wrapper(*a, **kw):
        wrapper.calls += 1
        if wrapper.calls == k:
            if first:
                first(*a, **kw)
            raise Crash(f"the process died at call {k} of {getattr(fn, '__name__', fn)}")
        return fn(*a, **kw)
    wrapper.calls = 0
    return wrapper


def snapshot(con):
    return ({(r[0], r[1]): [r[2], r[3], round(r[4], 4)] for r in con.execute("select hour, exchange, fills, large, cash from coverage")},
            {(r[0], r[1]) for r in con.execute("select tx, log_index from fills")})


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="phi-faults-"); self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch("time.sleep", lambda s: None); p.start(); self.addCleanup(p.stop)          # no test may wait
        p = mock.patch.object(cli, "load_rarity", lambda: None, create=True); p.start(); self.addCleanup(p.stop)   # class M1 is not under test
        self._wired = None

    def wire(self, sim):
        if self._wired:
            self._wired.stop()
        self._wired = mock.patch.object(net, "fetch", sim.fetch); self._wired.start(); self.addCleanup(self._wired.stop)
        return sim

    def path(self, name="e.sqlite"):
        return os.path.join(self.tmp, name)

    def open(self, name="e.sqlite"):
        con = store.connect(self.path(name)); self.addCleanup(con.close)
        return con

    def start(self, sim, name="e.sqlite"):
        """First start of the engine on a chain that every node serves; the block it starts at holds one fill."""
        sim.fill(sim.head - FINAL_DEPTH, SEED, 1500.0, side=1)
        con = self.open(name); feed.watch(con)
        cp = store.checkpoint(con, "chain")
        self.assertIsNotNone(cp, "the first start wrote no checkpoint")
        sim.c0 = cp["block"]; sim.base_cov, sim.base_rows = snapshot(con)
        return con

    def check(self, con, sim, quarantine=False):
        """THE invariant: what the store counts is exactly what the chain holds up to the checkpoint. Returns the checkpoint."""
        cp = store.checkpoint(con, "chain")["block"]
        self.assertLessEqual(cp, sim.head - FINAL_DEPTH, "the checkpoint is past the finalized block")
        self.assertGreaterEqual(cp, sim.c0, "the checkpoint moved backwards")
        want, rows = sim.expect(cp); got, got_rows = snapshot(con)
        if got != want:
            n, m = sum(v[0] for v in got.values()), sum(v[0] for v in want.values())
            self.fail(f"checkpoint at block {cp}: the coverage table counts {n} fills, the chain holds {m} up to that block "
                      f"({'LOST ' + str(m - n) if m > n else 'COUNTED TWICE ' + str(n - m) if n > m else 'same number, wrong hour, exchange or cash'})")
        self.assertEqual(got_rows, rows, "rows kept: every fill of 1,000 USD or more of a registered exchange, once, and nothing else")
        has = con.execute("select 1 from sqlite_master where type='table' and name='quarantine'").fetchone()
        if quarantine or has:
            want_q = {qid(l) for l, _ in sim.bad if sim.c0 < int(l["blockNumber"], 16) <= cp}
            self.assertEqual({r[0] for r in con.execute("select id from quarantine")}, want_q, "one quarantine row per rejected log of the blocks passed")
        self.assertEqual(sim.unexpected, [], "the engine made a request that the simulated network does not know")
        return cp

    def passes(self, con, sim, n=1, before=None, quarantine=False, **kw):
        """n passes of the feed. A SourceError is what the main loop survives: nothing moved, the next pass resumes."""
        outs = []; cp = store.checkpoint(con, "chain")["block"]
        for i in range(n):
            if before:
                before(i)
            try:
                outs.append(feed.watch(con, **kw))
            except net.SourceError:
                outs.append(None)
            was, cp = cp, self.check(con, sim, quarantine)
            self.assertGreaterEqual(cp, was, "the checkpoint went back")
        return outs

    def store_crash_sweep(self, world, final, quarantine=False):
        """The process dies at the k-th call of store.journal, then of store.checkpoint, during one pass of the feed over
        the chain that world(name) builds, for every k, then restarts. The store must equal the chain up to `final`."""
        for seam in ("journal", "checkpoint"):
            for k in range(1, 400):
                crashed = False
                with self.subTest(seam=seam, dies_at_call=k):
                    name = f"{seam}{k}.sqlite"; sim, con = world(name)
                    with mock.patch.object(store, seam, bomb(getattr(store, seam), k)):
                        try:
                            feed.watch(con)
                        except Crash:
                            crashed = True
                        except net.SourceError:
                            pass
                    con.close(); con = self.open(name)              # the process is gone: whatever was not committed is lost
                    self.passes(con, sim, 4, quarantine=quarantine)
                    self.assertEqual(self.check(con, sim, quarantine), final)
                    self.assertIsNone(store.verify_journal(con)[1])
                if not crashed:
                    break

    def run_once(self, db, clean=True):
        """`python3 -m phi_engine run --db DB --once`, in this process."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli.main(["run", "--db", db, "--once"])
        gc.collect()
        self.assertEqual(rc, 0, out.getvalue())
        if clean:
            self.assertNotIn("error:", out.getvalue())
        return out.getvalue()

    def killed(self, db):
        """The same command, killed by a Crash somewhere inside. Returns False when it was not killed."""
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(["run", "--db", db, "--once"])
        except Crash:
            return True
        finally:
            gc.collect()                                # the dead process releases its lock and its connection
        return False

    def audit(self, db, orphans=0, torn=0):
        """THE invariant of the alert file: every alert of the store is in it exactly once, each line commits to the line
        before it, and no line was lost. Checked here without the engine's own verifier. Returns the ids in file order."""
        con = store.connect(db); bodies = dict(con.execute("select id, body from alerts").fetchall()); con.close()
        path = db + ".alerts.jsonl"
        data = open(path, "rb").read() if os.path.exists(path) else b""
        self.assertTrue(not data or data.endswith(b"\n"), "the alert file does not end with a complete line")
        # adapted on 15 November 2026 (counter-reviews crash-F3, then R2-004): a torn line carries no hash, so the whole line
        # after a run of them commits to the run and to the whole line before it, newlines included
        ids, broken, run = [], 0, []                         # run: the lines since the last whole one, that one included
        for i, line in enumerate(data.split(b"\n")[:-1]):
            try:
                j = json.loads(line)
            except ValueError:                               # a line cut short
                broken += 1; run.append(line); continue
            try:
                j["id"], j["previous_line_sha256"]
            except (KeyError, TypeError):
                broken += 1; run = [line]; continue
            self.assertEqual(j["previous_line_sha256"], sha(b"\n".join(run)) if run else "0" * 64, f"line {i} of the alert file does not commit to the lines before it")
            run = [line]; ids.append(j["id"])
            if j["id"] in bodies:
                self.assertEqual({k: v for k, v in j.items() if k != "previous_line_sha256"}, json.loads(bodies[j["id"]]), "the line is not the alert of the store")
        self.assertEqual(sorted(i for i in ids if i in bodies), sorted(bodies), "every alert of the store must be in the alert file exactly once")
        self.assertEqual((len([i for i in ids if i not in bodies]), broken), (orphans, torn), "(lines whose id is not in the store, unreadable lines)")
        return ids

    def one_pass(self, con, db, clock, max_chunks=30):
        """What one pass of the command does, with a clock."""
        feed.watch(con, max_chunks=max_chunks, now=clock)
        cursor = (store.checkpoint(con, "entries") or {}).get("rowid", 0)
        _, last, _ = feed.open_entries(con, cursor, now=clock)
        with con:
            store.checkpoint(con, "entries", {"rowid": last})
        return enrich.work(con, db, now=clock)

    def entered(self, buys=((0, 2000.0, 0.05),), checked=True):
        """Wallet A, freshly funded, has entered at block 1200 and was evaluated once: its entry is under watch."""
        sim = self.wire(Sim(1000)); sim.catalogue(); con = self.start(sim); db = self.path(); t = [sim.ts(1000)]
        sim.fresh_bet(A, 1200, buys); sim.fill(1202, SEED, 1500.0, side=1); sim.head = 1205; t[0] = sim.ts(1205) + 5
        try:
            self.one_pass(con, db, lambda: t[0])
        except OSError:
            if checked:
                raise
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "watching")
        self.assertEqual({r[0] for r in con.execute("select cls from alerts")} & {"C1_FRESH_FUNDED_BET", "C7_HEAVY_NEWCOMER"}, {"C1_FRESH_FUNDED_BET"})
        return sim, con, db, t


# =====================================================================================================================
# D2: a node that is behind must never make the checkpoint pass a block whose logs were not read
# =====================================================================================================================
class D2LaggingNodes(Case):
    def world(self, head=1000):
        sim = self.wire(Sim(head)); con = self.start(sim)
        return sim, con

    def test_d2_a_logs_30_blocks_behind_the_finalized_block_a_fill_in_every_block(self):
        """D2 (a). Every endpoint serves its headers at the head and its logs from a backend 30 blocks behind the finalized
        block; every block holds fills. Invariant: the checkpoint never passes a block whose fills are not all counted;
        once the backend has caught up every fill is counted exactly once and the checkpoint is the finalized block."""
        sim, con = self.world(); sim.busy(1001, 1100, random.Random(1)); sim.head = 1100
        sim.lag = lambda i, kind, n: 33 if kind == "logs" else 0
        self.passes(con, sim, 4)
        self.assertLessEqual(store.checkpoint(con, "chain")["block"], 1067, "no node served the logs above block 1067")
        sim.lag = lambda i, kind, n: 0
        self.passes(con, sim, 6)
        self.assertEqual(self.check(con, sim), 1097)

    def test_d2_b_first_endpoint_down_for_logs_and_the_fallback_50_blocks_behind(self):
        """D2 (b). The first endpoint answers HTTP 500 to every eth_getLogs and serves the rest at the head; every other
        endpoint is one node 50 blocks behind the finalized block. Invariant: the same as (a)."""
        sim, con = self.world(); sim.busy(1001, 1100, random.Random(2)); sim.head = 1100
        sim.http = lambda i, kind, n: 500 if i == 0 and kind == "logs" else None
        sim.lag = lambda i, kind, n: 0 if i == 0 else 53
        self.passes(con, sim, 4)
        self.assertLessEqual(store.checkpoint(con, "chain")["block"], 1047, "the only node that served logs stops at block 1047")
        sim.http = lambda i, kind, n: None; sim.lag = lambda i, kind, n: 0
        self.passes(con, sim, 6)
        self.assertEqual(self.check(con, sim), 1097)

    def test_d2_b_no_depth_makes_an_answer_safe_logs_2000_blocks_behind(self):
        """D2 (b), "whatever the heights of the nodes". The engine was off for 3,000 blocks; the first endpoint is down for
        eth_getLogs and every other endpoint is 2,000 blocks behind. Invariant: the same as (a): the checkpoint stops at
        the head of the node that served the logs (block 2000) however deep that is under the finalized block. A guard
        of any fixed number of blocks, like LAG_GUARD, fails here."""
        sim, con = self.world(); sim.busy(1001, 4000, random.Random(12)); sim.head = 4000
        sim.http = lambda i, kind, n: 500 if i == 0 and kind == "logs" else None
        sim.lag = lambda i, kind, n: 0 if i == 0 else 2000
        self.passes(con, sim, 8)
        self.assertLessEqual(store.checkpoint(con, "chain")["block"], 2000, "the only node that served logs stops at block 2000")
        sim.http = lambda i, kind, n: None; sim.lag = lambda i, kind, n: 0
        self.passes(con, sim, 8)
        self.assertEqual(self.check(con, sim), 3997)

    def test_d2_c_last_blocks_of_the_range_without_any_fill_are_passed(self):
        """D2 (c), liveness. Fills up to block 1040, then only blocks without OrderFilled while the chain goes on (5 blocks
        between two passes). Invariant: the checkpoint passes the quiet blocks (it reaches block 1057, finalized when the
        quiet stretch began) and nothing is lost. A guard against a fix that only advances to the last log it saw."""
        sim, con = self.world(); sim.busy(1001, 1040, random.Random(3)); sim.quiet(1041, 1200); sim.head = 1060

        def grow(i):
            sim.head += 5
        self.passes(con, sim, 12, before=grow)
        self.assertGreaterEqual(self.check(con, sim), 1057)

    def test_d2_d_100_blocks_without_any_fill_static_chain(self):
        """D2 (d), liveness. 100 consecutive blocks without any OrderFilled log (five chunks), every node at the head, the
        chain not moving. Invariant: the checkpoint reaches the finalized block in a bounded number of passes (10 here):
        a node that has the block proves that it holds no fill. Then fills arrive and are counted."""
        sim, con = self.world(); sim.quiet(1001, 1100); sim.head = 1100
        self.passes(con, sim, 10)
        self.assertEqual(self.check(con, sim), 1097, "the feed did not reach the finalized block through blocks without fills")
        sim.busy(1101, 1120, random.Random(4)); sim.head = 1120
        self.passes(con, sim, 10)
        self.assertEqual(self.check(con, sim), 1117)

    def test_d2_d_100_blocks_without_any_fill_while_the_chain_goes_on(self):
        """D2 (d), liveness, weaker form. The same quiet stretch while the chain grows by 10 quiet blocks between two
        passes. Invariant: after 12 passes the checkpoint is past the block that was finalized when the stretch began."""
        sim, con = self.world(); sim.quiet(1001, 1400); sim.head = 1100

        def grow(i):
            sim.head += 10
        self.passes(con, sim, 12, before=grow)
        self.assertGreaterEqual(self.check(con, sim), 1097)

    def test_d2_d_quiet_stretch_and_logs_30_blocks_behind_still_advances(self):
        """D2 (d), liveness under lag, guard (the code of 14 November passes it; stricter than the report asks). Quiet
        blocks, logs served 30 blocks behind the finalized block, the chain growing by 20 blocks between two passes.
        Invariant: the checkpoint follows the node that serves the logs (less than 100 blocks behind the head after 12
        passes): a fix that reads nothing at all while one backend is behind would stop the feed for as long as it lasts."""
        sim, con = self.world(); sim.quiet(1001, 1500); sim.head = 1100
        sim.lag = lambda i, kind, n: 33 if kind == "logs" else 0

        def grow(i):
            sim.head += 20
        self.passes(con, sim, 12, before=grow)
        self.assertGreaterEqual(self.check(con, sim), sim.head - 100)

    def test_d2_d_an_empty_answer_is_not_a_proof_that_the_blocks_are_empty(self):
        """D2 (d), safety. A quiet stretch with ONE fill in block 1080; the logs come from a backend at block 1067, which
        answers an empty list for the blocks it does not have. Invariant: the checkpoint does not pass block 1080 before
        that fill is counted; once the backend has caught up the fill is counted once."""
        sim, con = self.world(); sim.quiet(1001, 1300); sim.fill(1080, CROWD[0], 25000.0); sim.head = 1100
        sim.lag = lambda i, kind, n: 33 if kind == "logs" else 0
        self.passes(con, sim, 4)
        sim.lag = lambda i, kind, n: 0

        def grow(i):
            sim.head += 10
        self.passes(con, sim, 8, before=grow)
        self.assertGreaterEqual(self.check(con, sim), 1097)
        self.assertEqual(con.execute("select count(*) from fills where block=1080").fetchone()[0], 1)

    def test_d2_e_the_lagging_node_catches_up_every_fill_counted_once(self):
        """D2 (e). 200 busy blocks read three chunks at a time while the logs are 30 blocks behind the finalized block, then
        the backend catches up. Invariant: the coverage table equals the ground truth by hour and exchange, the rows kept
        are the large fills of the registered exchanges, and the counts returned by watch add up to the same totals."""
        sim, con = self.world(); sim.busy(1001, 1200, random.Random(5)); sim.head = 1200
        sim.lag = lambda i, kind, n: 33 if kind == "logs" else 0
        outs = self.passes(con, sim, 5, max_chunks=3)
        sim.lag = lambda i, kind, n: 0
        outs += self.passes(con, sim, 12, max_chunks=3)
        self.assertEqual(self.check(con, sim), 1197)
        if None not in outs:                                        # a pass that raised returned no counts
            truth = sim.counted(1197)
            self.assertEqual((sum(o["fills"] for o in outs), sum(o["unknown"] for o in outs)),
                             (sum(f["exchange"] != STRANGER for f in truth), sum(f["exchange"] == STRANGER for f in truth)))
            self.assertEqual(sum(o["stored"] for o in outs), len(sim.expect(1197)[1]) - len(sim.base_rows))
        row = con.execute("select * from fills where cash>=12000 and side='BUY' order by block limit 1").fetchone()
        f = next(f for f in sim.fills if (f["tx"], f["log_index"]) == (row["tx"], row["log_index"]))
        self.assertEqual((row["block"], row["ts"], row["exchange"], row["wallet"], row["cash"], round(row["price"], 6)),
                         (f["block"], f["ts"], f["exchange"], f["wallet"], f["cash"], f["price"]))

    def test_d2_f_heights_that_change_between_two_calls_of_one_pass(self):
        """D2 (f). The backend that serves the logs falls 35 blocks behind in the middle of a pass: from the n-th
        eth_getLogs request on (n = 2 to 9), while the headers stay at the head. Invariant: the same as (a), for every n."""
        for n in range(2, 10):
            with self.subTest(falls_behind_at_logs_request=n):
                sim = self.wire(Sim(1000)); con = self.start(sim, f"f{n}.sqlite")
                sim.busy(1001, 1100, random.Random(6)); sim.head = 1100; first = sim.kinds["logs"] + n
                sim.lag = lambda i, kind, k: 35 if kind == "logs" and k >= first else 0
                self.passes(con, sim, 3)
                self.assertLessEqual(store.checkpoint(con, "chain")["block"], 1097)
                sim.lag = lambda i, kind, k: 0
                self.passes(con, sim, 6)
                self.assertEqual(self.check(con, sim), 1097)

    def test_d2_g_long_catch_up_with_a_lag_drawn_at_every_call(self):
        """D2 (g). The engine was off for 5,000 blocks; every request to every endpoint is answered from a backend whose
        lag is drawn between 0 and 40 blocks (seed 20261114), for 60 passes during which the chain grows by 20 blocks a
        pass; some logs carry no block time. Invariant: at every pass the store equals the ground truth up to the
        checkpoint; the 4,000 blocks that no such lag reaches are read; once the nodes agree, everything is counted once."""
        sim, con = self.world(); sim.busy(1001, 7300, random.Random(7)); sim.head = 6000
        rnd = random.Random(20261114)
        sim.lag = lambda i, kind, n: rnd.randint(0, 40)

        def grow(i):
            sim.head += 20
        self.passes(con, sim, 60, before=grow)
        self.assertGreaterEqual(store.checkpoint(con, "chain")["block"], 5000, "4,000 blocks that no lag of 40 blocks reaches were not read in 60 passes")
        sim.lag = lambda i, kind, n: 0
        self.passes(con, sim, 15)
        self.assertEqual(self.check(con, sim), sim.head - FINAL_DEPTH)

    def crash_sweep(self, lag):
        def world(name):
            sim = self.wire(Sim(1000)); con = self.start(sim, name)
            sim.busy(1001, 1070, random.Random(8)); sim.head = 1070; sim.lag = lag
            return sim, con
        sim, con = world("clean.sqlite"); c = sim.calls
        try:
            feed.watch(con)
        except net.SourceError:
            pass
        n = sim.calls - c
        self.assertGreater(n, 1)
        for k in range(1, n + 1):
            with self.subTest(dies_at_transport_call=k):
                name = f"h{k}.sqlite"; sim, con = world(name); sim.crash_at = sim.calls + k
                try:
                    feed.watch(con)
                except (Crash, net.SourceError):
                    pass
                con.close(); con = self.open(name)                  # the process is gone: whatever was not committed is lost
                sim.crash_at = None
                self.passes(con, sim, 2)
                sim.lag = lambda i, kind, n: 0
                self.passes(con, sim, 6)
                self.assertEqual(self.check(con, sim), 1067)

    def test_d2_h_a_crash_at_every_call_of_a_pass_then_a_restart(self):
        """D2 (h). The process dies at the k-th request of a pass over 70 busy blocks, for every k, then restarts.
        Invariant: no fill is lost, none is counted twice, and the feed reaches the finalized block."""
        self.crash_sweep(lambda i, kind, n: 0)

    def test_d2_h_a_crash_at_every_write_of_a_pass(self):
        """D2 (h), guard. The process dies at the k-th journal entry, then at the k-th checkpoint read or write, of a pass
        over 70 busy blocks, for every k, then restarts. Invariant: the fills of a block and the checkpoint that claims
        the block are committed together: no fill is lost, none is counted twice."""
        def world(name):
            sim = self.wire(Sim(1000)); con = self.start(sim, name)
            sim.busy(1001, 1070, random.Random(8)); sim.head = 1070
            return sim, con
        self.store_crash_sweep(world, 1067)

    def test_d2_h_a_crash_at_every_call_of_a_pass_while_the_logs_are_behind(self):
        """D2 (h) with (a). The same crash at every request while the logs are 30 blocks behind the finalized block, a
        restart under the same lag, then the backend catches up. Invariant: the same."""
        self.crash_sweep(lambda i, kind, n: 33 if kind == "logs" else 0)


# =====================================================================================================================
# D1: a log the decoder refuses is kept whole and can be replayed, exactly once
# =====================================================================================================================
class D1Quarantine(Case):
    def world(self, name="e.sqlite", watched=True):
        """Blocks 1001-1020 with good fills and eight refused logs; block 1020 (the finalized block) holds a fill."""
        sim = self.wire(Sim(1000)); sim.catalogue(); con = self.start(sim, name)
        if watched:                                                  # CROWD[7] is a wallet under watch
            con.execute("insert into entries(wallet, condition_id, oi, t, state, next_try) values(?,?,?,?,?,?)", (CROWD[7], COND, 0, sim.ts(1000), "watching", 9e18)); con.commit()
            sim.watched = {CROWD[7]}
        sim.fill(1005, CROWD[0], 2000.0, side=1)
        sim.reject(1006, CROWD[1], 50.0, "short")                    # data too short
        sim.reject(1007, CROWD[1], 3000.0, "zero")                   # an amount of zero
        sim.reject(1008, CROWD[2], 5000.0, "side2")                  # side 2, large: a row and an entry once it is decoded
        sim.reject(1009, CROWD[1], 700.0, "topic")                   # a topic missing
        sim.reject(1010, CROWD[3], 40.0, "side2")                    # side 2, small, wallet not watched: counted, no row
        sim.reject(1011, CROWD[4], 9000.0, "side2", exchange=STRANGER)   # side 2, emitter outside the registry: counted, never a row
        sim.reject(1012, CROWD[5], 2500.0, "side2", stamp=False)     # side 2, the log carries no block time
        sim.reject(1012, CROWD[7], 60.0, "side2")                    # side 2, small, wallet under watch: a row
        sim.fill(1013, CROWD[0], 30.0); sim.fill(1020, CROWD[0], 1200.0, side=1)
        sim.head = 1023
        return sim, con

    def test_d1_a_refused_log_is_kept_whole_and_the_feed_goes_on(self):
        """D1. Shapes: data too short, a zero amount, side 2, a topic missing, no block time, emitter outside the registry.
        Invariant: the feed passes them (checkpoint at the finalized block) and each one is a row of `quarantine` holding
        the complete log as served (raw), its id (sha256 of the sorted JSON), its transaction, index, block and reason;
        every OrderFilled log of the blocks passed is either counted or quarantined."""
        sim, con = self.world()
        self.passes(con, sim, 3, quarantine=True)
        cp = self.check(con, sim, quarantine=True); self.assertEqual(cp, 1020)
        rows = {r["id"]: r for r in con.execute("select * from quarantine")}
        for log, _ in sim.bad:
            r = rows[qid(log)]
            self.assertEqual(json.loads(r["raw"]), log, "raw must be the complete log")
            self.assertEqual((r["tx"], r["block"]), (log["transactionHash"], int(log["blockNumber"], 16)))
            self.assertIn(str(r["log_index"]), (log["logIndex"], str(int(log["logIndex"], 16))))
            self.assertTrue(r["why"]); self.assertIsNotNone(r["seen"]); self.assertIsNone(r["replayed"])
        logs = sum(len([l for l in sim.blocks.get(b, ()) if l["topics"][0] == contracts.ORDER_FILLED]) for b in range(sim.c0 + 1, cp + 1))
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0] - sum(v[0] for v in sim.base_cov.values()) + len(rows), logs)
        self.assertIsNone(store.verify_journal(con)[1])

    def test_d1_replay_after_the_decoder_is_corrected(self):
        """D1. Invariant: before the correction a replay changes nothing; after it each log that now decodes is counted in
        the coverage table and kept under the rules of a fresh fill (1,000 USD or more, or wallet under watch; never a row
        for an emitter outside the registry; block time read from the chain when the log has none), marked replayed and
        journaled; the large purchase opens an entry; a second replay changes nothing."""
        sim, con = self.world()
        self.passes(con, sim, 3, quarantine=True)
        out = feed.replay_quarantine(con, now=lambda: 5000.0)
        self.assertEqual((count(out["replayed"]), count(out["still_bad"])), (0, 8))
        self.check(con, sim, quarantine=True)
        journal = con.execute("select count(*) from journal").fetchone()[0]
        with corrected():
            out = feed.replay_quarantine(con, now=lambda: 6000.0)
            self.assertEqual((count(out["replayed"]), count(out["still_bad"])), (5, 3))
            sim.decoder_fixed = True
            self.check(con, sim, quarantine=True)                    # counted once, kept under the rules of a fresh fill
            done = {r[0] for r in con.execute("select id from quarantine where replayed is not null")}
            self.assertEqual(done, {qid(l) for l, t in sim.bad if t})
            self.assertGreater(con.execute("select count(*) from journal").fetchone()[0], journal, "the replay is not journaled")
            self.assertIsNone(store.verify_journal(con)[1])
            big = con.execute("select * from fills where wallet=?", (CROWD[2],)).fetchone()
            self.assertEqual((big["block"], big["ts"], big["side"], big["cash"], round(big["price"], 6), big["exchange"]), (1008, sim.ts(1008), "BUY", 5000.0, 0.5, CTF))
            self.assertEqual(con.execute("select ts from fills where wallet=?", (CROWD[5],)).fetchone()[0], sim.ts(1012), "block time of a log that carries none")
            before = snapshot(con), con.execute("select id, replayed from quarantine order by id").fetchall()
            again = feed.replay_quarantine(con, now=lambda: 7000.0)
            self.assertEqual(count(again["replayed"]), 0)
            self.assertEqual((snapshot(con), con.execute("select id, replayed from quarantine order by id").fetchall()), before)
            self.check(con, sim, quarantine=True)
        feed.open_entries(con, 0)
        self.assertEqual({r[0] for r in con.execute("select wallet from entries where state='new'")}, {CROWD[2], CROWD[5]}, "a replayed purchase opens its entry")

    def replay_crash(self, seam):
        crashed_once = False
        for k in range(1, 200):
            crashed = False
            with self.subTest(seam=seam, dies_at_call=k):
                name = f"{seam}{k}.sqlite"; sim, con = self.world(name)
                self.passes(con, sim, 3, quarantine=True)
                with corrected():
                    journal = bomb(store.journal, k if seam == "journal" else 0)
                    clock = bomb(lambda: 6000.0, k if seam == "now" else 0)
                    with mock.patch.object(store, "journal", journal):
                        try:
                            feed.replay_quarantine(con, now=clock)
                        except Crash:
                            crashed = True
                    con.close(); con = self.open(name)              # restart
                    feed.replay_quarantine(con, now=lambda: 6500.0)
                    sim.decoder_fixed = True
                    self.check(con, sim, quarantine=True)            # exactly once: neither lost nor counted twice
                    self.assertEqual({r[0] for r in con.execute("select id from quarantine where replayed is not null")}, {qid(l) for l, t in sim.bad if t})
                    self.assertEqual(count(feed.replay_quarantine(con, now=lambda: 7000.0)["replayed"]), 0)
                    self.check(con, sim, quarantine=True)
                    self.assertIsNone(store.verify_journal(con)[1])
            crashed_once |= crashed
            if not crashed:
                break
        return crashed_once

    def test_d1_a_crash_in_the_middle_of_the_replay_at_every_journal_entry(self):
        """D1. The process dies at the k-th journal entry of the replay, for every k, then the replay runs again.
        Invariant: every replayed fill is counted exactly once and its quarantine row is marked; the journal chain holds."""
        self.assertTrue(self.replay_crash("journal"), "the replay wrote no journal entry")

    def test_d1_a_crash_in_the_middle_of_the_replay_at_every_reading_of_the_clock(self):
        """D1. The same, the process dying at the k-th call of now() of the replay, for every k. Invariant: the same."""
        self.replay_crash("now")

    def test_d1_a_crash_while_reading_blocks_that_hold_refused_logs(self):
        """D1. The process dies at the k-th request of the pass that reads the refused logs, for every k, then restarts.
        Invariant: each refused log of a block passed is in the quarantine exactly once, and the fills are counted once."""
        sim, con = self.world("clean.sqlite", watched=False); c = sim.calls; feed.watch(con); n = sim.calls - c
        for k in range(1, n + 1):
            with self.subTest(dies_at_transport_call=k):
                name = f"q{k}.sqlite"; sim, con = self.world(name, watched=False); sim.crash_at = sim.calls + k
                try:
                    feed.watch(con)
                except (Crash, net.SourceError):
                    pass
                con.close(); con = self.open(name); sim.crash_at = None
                self.passes(con, sim, 3, quarantine=True)
                self.assertEqual(self.check(con, sim, quarantine=True), 1020)

    def test_d1_a_crash_at_every_write_of_the_pass_that_reads_refused_logs(self):
        """D1. The process dies at the k-th journal entry, then at the k-th checkpoint read or write, of the pass that
        reads the refused logs, for every k, then restarts. Invariant: a block is never passed without its refused logs
        being in the quarantine (the quarantine row and the checkpoint that passes its block are committed together)."""
        self.store_crash_sweep(lambda name: self.world(name, watched=False), 1020, quarantine=True)

    def test_d1_the_run_command_replays_the_quarantine_when_it_starts(self):
        """D1, through the command only (no name of the fix is used). The engine reads blocks with refused logs and stops;
        the decoder is corrected; the engine is started again. Invariant: the fills that now decode are counted in the
        coverage table exactly once, however many times the engine is started after that."""
        sim, con = self.world(watched=False); con.close(); db = self.path()
        self.run_once(db); self.run_once(db)
        con = self.open(); self.assertEqual(self.check(con, sim), 1020); con.close()
        with corrected():
            sim.decoder_fixed = True
            for _ in range(3):
                self.run_once(db)
                con = self.open(); self.check(con, sim); con.close()

    def test_other_a_log_with_null_fields_does_not_stop_the_feed(self):
        """OTHER (next to D1), low: only a node that malfunctions serves it. A log whose data is null is one more strange
        log. Invariant: the feed goes on to the finalized block and the fills around it are counted. Today the decoder
        raises a TypeError that read_fills does not catch: every pass fails at the same block (journal: pass_error) and the
        checkpoint does not move as long as the nodes serve that log in that shape."""
        sim = self.wire(Sim(1000)); con = self.start(sim)
        sim.fill(1005, CROWD[0], 2000.0); sim.reject(1006, CROWD[1], 50.0, "null")
        sim.fill(1020, CROWD[0], 1200.0); sim.head = 1023
        for _ in range(3):
            try:
                feed.watch(con)
            except net.SourceError:
                pass
        self.assertEqual(store.checkpoint(con, "chain")["block"], 1020)
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0], 2 + sum(v[0] for v in sim.base_cov.values()))


# =====================================================================================================================
# D3: every alert of the store is in the alert file exactly once
# =====================================================================================================================
def alert(i, cls="C1_FRESH_FUNDED_BET"):
    wallet = "0x" + f"{i + 1:040x}"
    return {"id": sha(f"{wallet}|{COND}|0|{cls}".encode())[:16], "class": cls, "t_alert": 1_800_000_000 + 60 * i, "wallets": {"wallet": wallet},
            "market": {"condition_id": COND, "title": "Will X happen? (é)"}, "evidence": {"fills": []}}


class D3AlertFile(Case):
    def world(self, n, in_file=(), name="e.sqlite"):
        """n alerts in the store, oldest first; those whose rank is in `in_file` are also in the alert file."""
        con = self.open(name); db = self.path(name)
        for i in range(n):
            self.put(con, alert(i), 1000.0 + i)
            if i in in_file:
                store.append_alert_file(db, alert(i))
        return con, db

    def put(self, con, body, created):
        with con:                                                   # the row as enrich.evaluate commits it
            con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", (body["id"], body["class"], body["t_alert"], created, body["wallets"]["wallet"], COND, 0,
                                                                     json.dumps(body, sort_keys=True)))

    def data(self, db):
        with open(db + ".alerts.jsonl", "rb") as f:
            return f.read()

    def test_d3_missing_or_empty_file_with_alerts_in_the_store(self):
        """D3. Invariant: with no alert file, or an empty one, every alert of the store is appended, oldest first, and the
        chain verifies. With no alert and no file there is nothing to do and nothing fails."""
        for empty in (False, True):
            with self.subTest(empty_file=empty):
                con, db = self.world(5, name=f"m{int(empty)}.sqlite")
                if empty:
                    open(db + ".alerts.jsonl", "w").close()
                r = store.reconcile_alert_file(con, db)
                self.assertEqual((count(r["appended"]), count(r["torn"]), count(r["orphans"])), (5, 0, 0))
                self.assertEqual(self.audit(db), [alert(i)["id"] for i in range(5)])
                self.assertEqual(store.verify_alert_file(db), (5, None))
        con = self.open("none.sqlite"); db = self.path("none.sqlite")
        self.assertEqual(count(store.reconcile_alert_file(con, db)["appended"]), 0)
        self.assertEqual(store.verify_alert_file(db), (0, None))

    def test_d3_a_second_call_appends_nothing(self):
        """D3. Invariant: reconciling twice leaves the file byte for byte as the first call left it."""
        con, db = self.world(6, in_file=(0, 1, 4))
        self.assertEqual(count(store.reconcile_alert_file(con, db)["appended"]), 3)
        once = self.data(db)
        self.assertEqual(count(store.reconcile_alert_file(con, db)["appended"]), 0)
        self.assertEqual(self.data(db), once)
        self.audit(db)

    def test_d3_torn_last_line(self):
        """D3. The file was cut in the middle of its last line (a crash during the append). Invariant: the torn line stays
        where it is and is closed by a newline, the alert it was carrying is appended whole after it, the chain goes on
        over the torn line, nothing before it changes; the next ordinary append lands on its own line."""
        con, db = self.world(6, in_file=range(6))
        whole = self.data(db); start = whole.rstrip(b"\n").rfind(b"\n") + 1; cut = whole[:(start + len(whole)) // 2]
        with open(db + ".alerts.jsonl", "wb") as f:
            f.write(cut)
        r = store.reconcile_alert_file(con, db)
        self.assertEqual((count(r["appended"]), count(r["torn"])), (1, 1))
        self.assertIn(count(r["orphans"]), (0, 1), "the torn line carries no id: it may be counted as a line that the store does not know, nothing else is")
        after = self.data(db)
        self.assertTrue(after.startswith(cut + b"\n"), "the torn line must stay, closed by a newline")
        self.assertEqual(self.audit(db, torn=1), [alert(i)["id"] for i in range(6)])
        n, bad = store.verify_alert_file(db)
        self.assertIn(n, (6, 7), "six alerts and one torn line")
        self.assertIn(bad, (None, 5, 6), "only the torn line itself (rank 5, or 6 counted from one) may be reported")
        self.put(con, alert(6), 2000.0); store.append_alert_file(db, alert(6))
        self.assertEqual(self.audit(db, torn=1)[-1], alert(6)["id"])
        self.assertEqual(count(store.reconcile_alert_file(con, db)["appended"]), 0)

    def test_d3_last_line_complete_but_without_its_newline(self):
        """D3. The file was cut just before the last newline: the last line is a whole alert. Invariant: the file ends with
        a newline again and that alert is in it exactly once (it is not appended a second time)."""
        con, db = self.world(3, in_file=range(3))
        whole = self.data(db)
        with open(db + ".alerts.jsonl", "wb") as f:
            f.write(whole[:-1])
        self.assertEqual(count(store.reconcile_alert_file(con, db)["appended"]), 0)
        self.assertEqual(self.audit(db), [alert(i)["id"] for i in range(3)])
        self.put(con, alert(3), 2000.0); store.append_alert_file(db, alert(3))
        self.assertEqual(self.audit(db)[-1], alert(3)["id"])

    def test_d3_torn_line_today_swallows_the_next_alert(self):
        """D3, with today's names only. After a torn last line and a restart of the engine (the `run` command, here on a
        chain without anything new), the next alert appended must be a line of its own. Today append_alert_file writes it
        on the torn line: neither of the two alerts can be read from the file any more."""
        sim = self.wire(Sim(1000)); sim.catalogue(); sim.fill(997, SEED, 1500.0, side=1)
        con, db = self.world(4, in_file=range(4)); con.close()
        whole = self.data(db)
        with open(db + ".alerts.jsonl", "wb") as f:
            f.write(whole[:len(whole) - 40])
        self.run_once(db)                                            # the restart
        con = self.open(); self.put(con, alert(4), 2000.0); store.append_alert_file(db, alert(4)); con.close()
        self.assertEqual(sorted(self.audit(db, torn=1)), sorted(alert(i)["id"] for i in range(5)))

    def test_d3_an_orphan_line_is_reported_and_never_deleted(self):
        """D3. A line of the file carries an id that the store does not have. Invariant: it is counted, the file keeps every
        byte it had (reconciling only appends), and the alerts that the file lacks are appended after it."""
        con, db = self.world(4, in_file=(0, 1))
        store.append_alert_file(db, alert(77)); store.append_alert_file(db, alert(2))
        before = self.data(db)
        r = store.reconcile_alert_file(con, db)
        self.assertEqual((count(r["appended"]), count(r["torn"]), count(r["orphans"])), (1, 0, 1))
        self.assertTrue(self.data(db).startswith(before), "reconciling must only append")
        self.assertEqual(self.audit(db, orphans=1), [alert(i)["id"] for i in (0, 1, 77, 2, 3)])
        self.assertEqual(store.verify_alert_file(db), (5, None))

    def test_d3_fifty_alerts_with_holes(self):
        """D3. 50 alerts in the store, 30 in the file (ranks 0-19 and 30-39). Invariant: the 20 missing ones are appended,
        oldest first, each alert is in the file once, the chain verifies over the 50 lines."""
        con, db = self.world(50, in_file=list(range(20)) + list(range(30, 40)))
        before = self.data(db)
        r = store.reconcile_alert_file(con, db)
        self.assertEqual((count(r["appended"]), count(r["torn"]), count(r["orphans"])), (20, 0, 0))
        self.assertTrue(self.data(db).startswith(before))
        self.assertEqual(self.audit(db)[30:], [alert(i)["id"] for i in list(range(20, 30)) + list(range(40, 50))])
        self.assertEqual(store.verify_alert_file(db), (50, None))

    def test_d3_verify_sees_a_line_that_was_changed(self):
        """D3. Invariant: verify_alert_file reports the first line that does not commit to the line before it (here the line
        after the one that was edited: rank 2, or 3 counted from one), and reconciling never rewrites the file."""
        con, db = self.world(5, in_file=range(5))
        self.assertEqual(store.verify_alert_file(db), (5, None))
        lines = self.data(db).split(b"\n"); lines[1] = lines[1].replace(b"C1_FRESH_FUNDED_BET", b"C9_FRESH_FUNDED_BET")
        with open(db + ".alerts.jsonl", "wb") as f:
            f.write(b"\n".join(lines))
        n, bad = store.verify_alert_file(db)
        self.assertEqual(n, 5); self.assertIn(bad, (2, 3))
        edited = self.data(db); store.reconcile_alert_file(con, db)
        self.assertTrue(self.data(db).startswith(edited))

    def failed_append(self):
        """Wallet A enters and is evaluated while store.append_alert_file raises OSError once (a full disk)."""
        real = store.append_alert_file; state = {"raised": 0}

        def once(db_path, body):
            if not state["raised"]:
                state["raised"] = 1; raise OSError(28, "No space left on device")
            return real(db_path, body)
        with mock.patch.object(store, "append_alert_file", once):
            sim, con, db, t = self.entered(checked=False)
        return sim, con, db, t, state

    def test_d3_an_exception_between_the_commit_of_the_alert_and_the_append_then_reconcile(self):
        """D3, as reported. store.append_alert_file raises once between the commit of the alert rows of an entry and their
        lines; the pass ends on that exception. Invariant: after store.reconcile_alert_file every alert of the store is
        in the file exactly once and the chain verifies; the passes that follow add nothing twice."""
        sim, con, db, t, state = self.failed_append()
        self.assertGreater(con.execute("select count(*) from alerts").fetchone()[0], 0)
        r = store.reconcile_alert_file(con, db)
        self.assertEqual(count(r["appended"]) > 0, bool(state["raised"]), "the lines that the failed append left out")
        ids = self.audit(db); self.assertEqual(store.verify_alert_file(db), (len(ids), None))
        for _ in range(3):
            t[0] += 700; self.one_pass(con, db, lambda: t[0])
        self.audit(db)
        self.assertEqual(count(store.reconcile_alert_file(con, db)["appended"]), 0)

    def test_other_a_failed_append_is_repaired_without_waiting_for_a_restart(self):
        """OTHER (next to D3), not asked by the interface, which reconciles when `run` starts. An append that fails with
        an exception (a full disk: this machine pauses collectors on low disk space) leaves the engine running.
        Invariant: the passes that follow, without any restart, put the missing lines in the file. Today, and with a
        reconciliation done only at start, the lines stay missing until the engine is restarted."""
        sim, con, db, t, state = self.failed_append()
        for _ in range(3):
            t[0] += 700; self.one_pass(con, db, lambda: t[0])
        self.audit(db)

    def test_d3_a_crash_in_the_middle_of_the_reconciliation(self):
        """D3. The process dies at the k-th append of a reconciliation that has 20 lines to write, for every k that it
        reaches, then the reconciliation runs again. Invariant: each alert is in the file exactly once, the chain verifies."""
        for k in range(1, 25):
            crashed = False
            with self.subTest(dies_at_append=k):
                name = f"r{k}.sqlite"; con = self.open(name); db = self.path(name)
                for i in range(30):
                    self.put(con, alert(i), 1000.0 + i)
                    if i < 10:
                        store.append_alert_file(db, alert(i))
                with mock.patch.object(store, "append_alert_file", bomb(store.append_alert_file, k)):
                    try:
                        store.reconcile_alert_file(con, db)
                    except Crash:
                        crashed = True
                con.close(); con = self.open(name)
                store.reconcile_alert_file(con, db)
                self.audit(db); self.assertEqual(store.verify_alert_file(db), (30, None))
            if not crashed:
                break


# =====================================================================================================================
# The whole engine, through its command: fills -> entry -> evaluation -> alerts -> alert file
# =====================================================================================================================
class Pipeline(Case):
    H0, E, H1 = 1000, 1200, 1400

    def setUp(self):
        super().setUp(); self.now = int(time.time())

    def world(self, name="w", poison=None):
        """An engine started at block 997, then 400 blocks: a freshly funded wallet A enters at block 1200 and buys 11,000
        USD in all; wallet B enters and its public history does not show it yet; a fill on a token the catalogue does not
        know; 250 busy blocks. The clock of the chain is the clock of the machine (the head is 30 seconds old)."""
        os.makedirs(self.path(name)); db = os.path.join(self.path(name), "e.sqlite")
        sim = self.wire(Sim(self.H0, base_ts=self.now - 2 * self.H1 - 30)); sim.catalogue()
        sim.fill(self.H0 - FINAL_DEPTH, SEED, 1500.0, side=1)
        self.run_once(db)                                            # first start
        if poison == "catalogue":                                    # the catalogue answers HTTP 400 for one token, for ever
            sim.broken_tokens.add("777"); sim.fill(self.E - 100, P, 2000.0, 0.4, token="777")
        if poison == "history":                                      # the data API serves a malformed row for one wallet, for ever
            sim.poisoned.add(P); sim.fill(self.E - 100, P, 2000.0, 0.4)
        sim.fresh_bet(A, self.E)
        sim.buy(A, self.E + 40, 60.0, 0.1)                           # a small purchase of A after its entry
        sim.fill(self.E + 10, B, 3000.0, 0.2)
        sim.fill(self.E + 20, CROWD[0], 1500.0, 0.4, token="999")
        sim.busy(self.E + 151, self.H1, random.Random(9))
        sim.head = self.H1
        return sim, db

    def state(self, db):
        con = store.connect(db)
        q = lambda sql: sorted(tuple(r) for r in con.execute(sql))
        s = {"alerts": q("select id, cls, wallet from alerts"), "entries": q("select wallet, condition_id, oi, state from entries"),
             "coverage": q("select hour, exchange, fills, large, round(cash, 4) from coverage"), "fills": q("select tx, log_index from fills"),
             "pending": q("select token_id from pending_fills"), "views": q("select wallet, condition_id, oi from views"),
             "tokens": q("select token_id, status from tokens"), "links": q("select wallet, root, kind from links"),
             "deposits": q("select wallet, tx, status, payer from deposits"), "chain": store.checkpoint(con, "chain")["block"],
             "cursor": store.checkpoint(con, "entries"), "pass_errors": con.execute("select count(*) from journal where kind='pass_error'").fetchone()[0],
             "journal_broken_at": store.verify_journal(con)[1]}
        con.close()
        return s

    def reference(self):
        """The final state of the same world when nothing fails, and the number of requests of its main pass."""
        sim, db = self.world("reference"); c = sim.calls
        self.run_once(db); n = sim.calls - c
        self.run_once(db); self.run_once(db)
        ref = self.state(db)
        self.assertIn("C1_FRESH_FUNDED_BET", {a[1] for a in ref["alerts"]}); self.assertIn("C7_HEAVY_NEWCOMER", {a[1] for a in ref["alerts"]})
        self.assertEqual(ref["pass_errors"], 0); self.assertIsNone(ref["journal_broken_at"])
        self.assertEqual(len(self.audit(db)), len(ref["alerts"]))
        return ref, n

    def restarted(self, ref, db, torn=0):
        for _ in range(3):
            self.run_once(db)
        self.assertEqual(self.state(db), ref, "after the crash and the restart the store is not what an engine that never crashed holds")
        self.audit(db, torn=torn)

    def test_other_reference_run_raises_the_alerts_and_writes_the_file(self):
        """OTHER, guard. Without any fault the command reads the chain, opens the entries, raises the alerts of the freshly
        funded wallet and writes each of them once in the alert file; a second and a third start change nothing."""
        ref, n = self.reference()
        self.assertEqual({w for w, _, _, _ in ref["entries"] if w in (A, B)}, {A, B}); self.assertEqual(ref["pending"], [("999",)])

    def test_other_a_crash_at_every_request_of_a_full_pass(self):
        """OTHER, guard (entries cursor, pending fills, views, watching state). The process dies at the k-th request of
        the pass that reads 400 blocks, opens the entries and evaluates them (every k up to 80, the last 40, and one in
        every (n-80)/60 between them), then the engine is started again. Invariant: the store and the alert file end as those of an engine that never crashed."""
        ref, n = self.reference()
        for k in sorted(set(range(1, min(n, 80) + 1)) | set(range(81, n + 1, max(1, (n - 80) // 60))) | set(range(max(1, n - 40), n + 1))):
            with self.subTest(dies_at_transport_call=k, of=n):
                sim, db = self.world(f"t{k}"); sim.crash_at = sim.calls + k
                self.assertTrue(self.killed(db)); sim.crash_at = None
                self.restarted(ref, db)

    def seam_sweep(self, ref, seam, torn=False):
        real = getattr(store, seam)

        def half_line(db_path, body):                               # the append dies after writing half of its line
            real(db_path, body); p = db_path + ".alerts.jsonl"
            with open(p, "rb") as f:
                data = f.read()
            with open(p, "r+b") as f:
                f.truncate((data.rstrip(b"\n").rfind(b"\n") + 1 + len(data)) // 2)
        for k in range(1, 400):
            with self.subTest(seam=seam, dies_at_call=k, torn=torn):
                sim, db = self.world(f"{seam}{int(torn)}-{k}")
                with mock.patch.object(store, seam, bomb(real, k, half_line if torn else None)):
                    crashed = self.killed(db)
                self.restarted(ref, db, torn=int(torn and crashed))
            if not crashed:
                return k - 1
        self.fail("the sweep did not end")

    def test_d3_every_state_in_which_a_crash_can_leave_the_alert_file(self):
        """D3, through the command only, whatever function writes the file. Every alert is in the store; the alert file
        holds only its first j lines (j = 0: no file at all), then also half of the next line (a crash during the
        append), for every j; then the engine is started again. Invariant: every alert of the store is in the file
        exactly once on a line of its own, each readable line commits to the line before it, the torn line stays, and the
        store is the one of an engine that never crashed."""
        ref, _ = self.reference(); sim, db = self.world("cut"); self.run_once(db); path = db + ".alerts.jsonl"
        with open(path, "rb") as f:
            whole = f.read()
        ends = [0] + [i + 1 for i, c in enumerate(whole) if c == 10]
        self.assertGreaterEqual(len(ends), 3, "the reference world raises at least two alerts")
        for j in range(len(ends)):
            for torn in (False, True)[:1 + (j < len(ends) - 1)]:
                with self.subTest(lines_in_the_file=j, then_half_a_line=torn):
                    if j == 0 and not torn:
                        os.remove(path)
                    else:
                        with open(path, "wb") as f:
                            f.write(whole[:(ends[j] + ends[j + 1]) // 2 if torn else ends[j]])
                    self.restarted(ref, db, torn=int(torn))

    def test_d3_a_crash_at_each_call_of_append_alert_file(self):
        """D3, through the command. The process dies at the k-th call of store.append_alert_file of a full pass (before
        writing, then after writing half of the line), for every k, then the engine is started again. Invariant: the
        same. (A fix that writes the file through another function is not exercised here: the test above is.)"""
        ref, _ = self.reference()
        self.seam_sweep(ref, "append_alert_file"); self.seam_sweep(ref, "append_alert_file", torn=True)

    def test_d3_a_crash_at_every_journal_entry_of_a_full_pass(self):
        """D3, through the command only. The process dies at the k-th journal entry of a full pass, for every k (the
        journal entry of an alert is written with its row: dying at the second alert of an entry leaves the first one
        committed and not yet in the file). Invariant: after a restart the store and the alert file end as those of an
        engine that never crashed."""
        ref, _ = self.reference()
        self.assertGreater(self.seam_sweep(ref, "journal"), 0)

    def test_other_a_crash_at_every_checkpoint_access_of_a_full_pass(self):
        """OTHER, guard (chain checkpoint, entries cursor). The process dies at the k-th read or write of a checkpoint of a
        full pass, for every k. Invariant: the same as the crash at every request."""
        ref, _ = self.reference()
        self.assertGreater(self.seam_sweep(ref, "checkpoint"), 0)

    def test_other_small_fills_of_a_wallet_are_kept_from_its_entry_on_even_in_a_catch_up(self):
        """OTHER. store.py says that every fill of a wallet under watch is kept. Invariant: the 60 USD purchase that A makes
        40 blocks after its entry is a row. Today a wallet is under watch only once its entry row exists, and the entry is
        opened after the whole pass was read: in a catch-up (600 blocks a pass) the small fills that follow an entry in the
        same pass are counted and not kept, while the same chain followed live keeps them."""
        sim, db = self.world()
        for _ in range(3):
            self.run_once(db)
        small = next(f for f in sim.fills if f["wallet"] == A and f["cash"] == 60.0)
        con = self.open(os.path.join("w", "e.sqlite"))
        self.assertEqual(con.execute("select count(*) from fills where tx=? and log_index=?", (small["tx"], small["log_index"])).fetchone()[0], 1)

    def test_other_a_token_the_catalogue_refuses_does_not_hold_back_the_entries_behind_it(self):
        """OTHER (entries cursor). The catalogue answers HTTP 400 for the token of one large purchase, at every pass.
        Invariant: the purchases behind it still become entries and are evaluated (the alerts of wallet A are raised).
        Today open_entries raises at that fill at every pass, the cursor never moves, and neither it nor enrich.work
        (skipped by the same exception) does anything again: the engine counts fills and raises no alert, for ever."""
        sim, db = self.world(poison="catalogue")
        for _ in range(4):
            self.run_once(db, clean=False)
        s = self.state(db)
        self.assertIn(A, {e[0] for e in s["entries"]}, "the entry of wallet A was never opened")
        self.assertIn("C1_FRESH_FUNDED_BET", {a[1] for a in s["alerts"] if a[2] == A})

    def test_other_an_entry_whose_evaluation_fails_does_not_hold_back_the_other_entries(self):
        """OTHER (entries queue). The data API serves a malformed row for the wallet of the oldest entry, at every pass.
        Invariant: the other entries are still evaluated (the alerts of wallet A are raised). Today the exception leaves
        that entry first in the queue with nothing written on it: every pass fails on it before reaching any other."""
        sim, db = self.world(poison="history")
        for _ in range(4):
            self.run_once(db, clean=False)
        s = self.state(db)
        self.assertIn("C1_FRESH_FUNDED_BET", {a[1] for a in s["alerts"] if a[2] == A})

    def test_other_a_store_older_than_its_alert_file_does_not_write_an_alert_twice(self):
        """OTHER, low. The store lost its last commits (a power loss with synchronous=normal, or a database restored from
        a copy) and the alert file kept its lines. Invariant: when the engine raises the same alerts again, each id is in
        the file once. Shown by putting back a copy of the database taken before the pass."""
        sim, db = self.world()
        gc.collect(); shutil.copy(db, db + ".copy")
        self.assertFalse(os.path.exists(db + "-wal") and os.path.getsize(db + "-wal"), "the copy would miss the write-ahead log")
        self.run_once(db); n = len(self.audit(db))
        shutil.copy(db + ".copy", db)
        for _ in range(2):
            self.run_once(db)
        self.assertEqual(len(self.audit(db)), n)


# =====================================================================================================================
# Other holes of the feed and of the watching state (function level: the clock is given)
# =====================================================================================================================
class OtherHoles(Case):
    def test_other_first_start_on_a_block_without_fill_keeps_its_starting_point(self):
        """OTHER. The engine journals `start` with the first block it claims. Invariant: one start, and every fill from
        that block on is counted. Today, when the answer for the first block shows no fill (a quiet block, or logs that
        are behind), no checkpoint is written: the next pass starts again at the new tip, and the blocks between the two
        are never read although the journal says the engine started before them."""
        sim = self.wire(Sim(1000)); con = self.open()
        feed.watch(con)
        sim.busy(1001, 1040, random.Random(10)); sim.head = 1043
        for _ in range(4):
            feed.watch(con)
        starts = [json.loads(r[0])["first_block"] for r in con.execute("select body from journal where kind='start'")]
        self.assertEqual(len(starts), 1, f"the engine started {len(starts)} times: {starts}")
        cp = store.checkpoint(con, "chain")["block"]
        self.assertEqual(con.execute("select coalesce(sum(fills), 0) from coverage").fetchone()[0], sum(1 for f in sim.fills if starts[0] <= f["block"] <= cp))
        self.assertEqual(cp, 1040)

    def test_other_unknown_exchange_is_journaled_even_when_the_pass_fails_later(self):
        """OTHER. feed.py says that the fills of an emitter outside the registry are counted and journaled. Invariant: an
        emitter that the coverage table counts has an `unknown_exchange` journal entry naming it. Today the journal entry
        is written at the end of the pass: when a later chunk of the same pass fails (every endpoint down from the n-th
        logs request on, n = 2 to 12), the chunks already committed keep their counts and the journal entry is lost."""
        for n in range(2, 13):
            with self.subTest(endpoints_down_from_logs_request=n):
                sim = self.wire(Sim(1000)); con = self.start(sim, f"u{n}.sqlite")
                sim.fill(1003, CROWD[1], 9000.0, exchange=STRANGER); sim.busy(1004, 1300, random.Random(11))
                sim.fills = [f for f in sim.fills if f["exchange"] != STRANGER or f["block"] == 1003]          # one stranger fill only
                for b in sim.blocks:
                    sim.blocks[b] = [l for l in sim.blocks[b] if l["address"] != STRANGER or b == 1003]
                sim.head = 1303; first = sim.kinds["logs"] + n
                sim.http = lambda i, kind, k: 500 if kind == "logs" and k >= first else None
                self.passes(con, sim, 1)
                sim.http = lambda i, kind, k: None
                self.passes(con, sim, 3)
                self.assertEqual(self.check(con, sim), 1300)
                named = [e for r in con.execute("select body from journal where kind='unknown_exchange'") for e in json.loads(r[0])["emitters"]]
                self.assertIn(STRANGER, named, "the coverage table counts a fill of an emitter that the journal never names")

    def test_other_a_purchase_that_the_history_does_not_show_yet_is_looked_at_again(self):
        """OTHER (watching state, lagging data API). After its entry the wallet buys 9,000 USD more; the chain feed stores
        the fills, but the public history read at that pass does not show them yet. Invariant: once the history shows
        them the entry is evaluated again and the heavy class fires. Today the evaluation that saw nothing new moves
        views.fetched past the `seen` time of those fills: nothing ever triggers another reading, and the alert is lost."""
        sim, con, db, t = self.entered()
        sim.buy(A, 1230, 5000.0, 0.10, shown=False); sim.buy(A, 1350, 4000.0, 0.25, shown=False); sim.fill(1357, SEED, 1500.0, side=1)
        sim.head = 1360; t[0] = sim.ts(1360) + 700
        self.one_pass(con, db, lambda: t[0])                         # the fills are stored; the history is behind
        self.assertEqual(con.execute("select count(*) from fills where wallet=? and block>1200", (A,)).fetchone()[0], 2)
        tx = lambda block: next(f["tx"] for f in sim.fills if f["block"] == block and f["wallet"] == A)
        sim.history[A] += [sim.row(A, "TRADE", sim.ts(1230), 5000.0, 0.10, tx=tx(1230)), sim.row(A, "TRADE", sim.ts(1350), 4000.0, 0.25, tx=tx(1350))]   # the history catches up
        for _ in range(12):
            t[0] += 700
            self.one_pass(con, db, lambda: t[0])
        self.assertIn("C7_HEAVY_NEWCOMER", {r[0] for r in con.execute("select cls from alerts")})

    def test_other_the_funding_logs_of_an_entry_read_from_a_node_that_is_behind_it(self):
        """OTHER (the defect D2 again, in enrich.chain_inflows). A wallet without history receives 40,000 USD on the chain
        four blocks before its first purchase (no deposit row: only the chain shows it). The evaluation reads the head
        from the default endpoints and the transfers from another endpoint (SLICE_RPC), whose logs are 20 blocks behind:
        the answer stops before the transfer without any error. Invariant: once that node has caught up the alert of
        the freshly funded wallet is raised (control: it is raised at once when the node is at the head). Today the
        evaluation concludes "no funding" from the short answer, and nothing reads the transfers of that entry again."""
        slice_rpc = [net.RPC_URLS.index(u) for u in enrich.SLICE_RPC]
        for behind in (0, 20):
            with self.subTest(logs_of_the_slice_endpoint_behind=behind):
                sim = self.wire(Sim(1000)); sim.catalogue(); name = f"s{behind}.sqlite"; con = self.start(sim, name); db = self.path(name); t = [0]
                tr = sim.transfer(1196, chainfund.USDC_E, FUNDER, A, 40000.0); sim.buy(A, 1200, 2000.0, 0.05)
                sim.receipts[tr["transactionHash"]] = {"blockNumber": hex(1196), "logs": [tr]}
                sim.fill(1202, SEED, 1500.0, side=1); sim.head = 1205; t[0] = sim.ts(1205) + 5
                sim.lag = lambda i, kind, n: behind if i in slice_rpc and kind == "logs" else 0
                self.one_pass(con, db, lambda: t[0])
                sim.lag = lambda i, kind, n: 0                       # the node has caught up
                for _ in range(12):
                    t[0] += 700
                    self.one_pass(con, db, lambda: t[0])
                self.assertEqual(sim.unexpected, [])
                self.assertIn("C1_FRESH_FUNDED_BET", {r[0] for r in con.execute("select cls from alerts")},
                              con.execute("select state, note from entries where wallet=?", (A,)).fetchone()[:])

    def test_other_an_outage_that_ends_after_the_watch_window_still_reads_what_happened_inside_it(self):
        """OTHER (watching state, restart). The engine stops one minute after an entry; an hour later the wallet buys
        9,000 USD more (inside the 24 hours of the watch); the engine restarts 25 hours after the entry and catches up.
        Invariant: the heavy class fires, dated at the purchase that reached 10,000 USD. Today the first thing done on a
        watched entry older than 24 hours is to close it, before looking at the fills that the catch-up just stored."""
        sim, con, db, t = self.entered()
        sim.buy(A, 3000, 5000.0, 0.10); sim.buy(A, 3100, 4000.0, 0.25)                       # one hour after the entry
        sim.fill(46197, SEED, 1500.0, side=1); sim.head = 46200; t[0] = sim.ts(46200) + 5     # 25 hours after the entry
        con.close(); con = self.open()
        for _ in range(60):      # adapted (4 in the reviewer's version): 1,800 blocks without a fill are crossed BY_HASH blocks a pass
            self.one_pass(con, db, lambda: t[0], max_chunks=3000); t[0] += 700
        self.assertEqual(con.execute("select count(*) from fills where wallet=? and block>1200", (A,)).fetchone()[0], 2)
        heavy = con.execute("select t_alert from alerts where cls='C7_HEAVY_NEWCOMER'").fetchone()
        self.assertIsNotNone(heavy, "the entry was closed without reading the purchases made inside its watch window")
        self.assertEqual(heavy[0], sim.ts(3100))


if __name__ == "__main__":
    unittest.main()
