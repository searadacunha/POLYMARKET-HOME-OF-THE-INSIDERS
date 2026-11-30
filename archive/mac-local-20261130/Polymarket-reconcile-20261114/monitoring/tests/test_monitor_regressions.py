"""Regression tests for the six phi_monitor files changed by commit 064ff0d (pull request #77), written by an
independent reviewer on 14 November 2026 against three versions: origin/main, the pull request, and the pull request
with its fixes. Offline, standard library only, runs on Python 3.12+. Run with the other tests of this folder, or alone;
PHI_MONITORING names another monitoring folder to test:

    python3 -W error -m unittest discover -s tests
    PHI_MONITORING=/path/to/<version>/monitoring python3 -W error tests/test_monitor_regressions.py -v

Every test name carries the file, the suspect letter of the task and a KIND:
  REG   a behaviour the old code (origin/main) had right. Passes on main; a failure on the pull request is a regression.
  FIX   the intended new behaviour, whose old behaviour was the bug. Fails on main by design; must pass on the pull request.
  SAME  must pass on both: proof that a suspected regression does not exist.
  HOLE  report only: shows a weakness that is still there (or measures a change without judging it). A HOLE test that
        fails means the weakness was closed: turn it into a FIX test. The two holes of the chain reader (a node that is
        behind, a log that cannot be decoded) were closed with the fixes: their tests are FIX tests of the fixed version.
Numbers measured on the way are printed at the end and written to the file named by PHI_MEASURES (if set).
"""
import collections, contextlib, inspect, io, json, os, random, shutil, sys, tempfile, time, unittest

ROOT = os.environ.get("PHI_MONITORING") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from phi_monitor import __main__ as cli, chain, collect, detect, ignition, net, store, tapefeat   # noqa: E402

with open(os.path.join(ROOT, "fixtures", "orderfilled_20261113.json")) as _f:
    LOGS = json.load(_f)["logs"]      # real OrderFilled logs (public fixture)
V3 = "0xe3333700ca9d93003f00f0f71f8515005f6c00aa"
COMBO = str((3 << 248) | 7)                    # a token id whose top byte is 3, as every ExchangeV3 fill had on 2026-11-14
HAS_BAD = "bad" in inspect.signature(chain.fills).parameters
MEASURES = {}
T = 1_800_000_000


def tearDownModule():
    text = json.dumps(MEASURES, indent=1, sort_keys=True)
    print("\nMEASURES " + text)
    if os.environ.get("PHI_MEASURES"):
        with open(os.environ["PHI_MEASURES"], "w") as f:
            f.write(text + "\n")


def tup(cur):
    return [tuple(r) for r in cur.fetchall()]


def fill(**kw):
    f = {"tx": "0x1", "log_index": 0, "block": 1, "ts": T, "wallet": "0xw", "counterparty": "0xe", "token_id": "1", "side": "BUY",
         "shares": 1000.0, "cash": 300.0, "price": 0.3}
    f.update(kw)
    return f


class Base(unittest.TestCase):
    def db(self, market=True):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        self.path = os.path.join(d, "t.sqlite")
        con = store.connect(self.path); self.addCleanup(con.close)
        if market:
            with con:
                store.put_market(con, {"condition_id": "0xc1", "yes_token": "1", "no_token": "2", "event_slug": "ev"})
        return con

    def patch(self, obj, name, value):
        self.addCleanup(setattr, obj, name, getattr(obj, name)); setattr(obj, name, value)

    def note(self, key, value):
        MEASURES[self.id().split(".")[-1] + " | " + key] = value

    def run_cli(self, con, *argv):
        """One call of the command line on an already open store. Returns (exit code or None, exception or None, stdout)."""
        self.patch(store, "connect", lambda path: con)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                return cli.main(list(argv)), None, out.getvalue()
        except Exception as e:
            return None, e, out.getvalue()


# --------------------------------------------------------------------------------------------- __main__.py (suspect f)
class MainLoop(Base):
    def test_main_f_FIX_an_unexpected_error_is_journaled_and_the_monitor_keeps_running(self):
        con = self.db()
        self.patch(collect, "watch_chain", lambda con_: (_ for _ in ()).throw(KeyError("boom")))
        code, err, _ = self.run_cli(con, "run", "--db", self.path, "--once")
        self.assertIsNone(err)
        rows = con.execute("select kind, body from journal").fetchall()
        self.assertEqual([r[0] for r in rows], ["pass_error"])
        self.assertEqual(json.loads(rows[0][1])["type"], "KeyError")
        self.assertEqual(store.verify_journal(con), (1, None))

    def test_main_f_SAME_a_source_error_is_printed_not_journaled(self):
        con = self.db()
        self.patch(collect, "watch_chain", lambda con_: (_ for _ in ()).throw(net.SourceError("HTTP 500", 500)))
        code, err, out = self.run_cli(con, "run", "--db", self.path, "--once")
        self.assertEqual((code, err), (0, None)); self.assertIn("source error", out)
        self.assertEqual(con.execute("select count(*) from journal").fetchone()[0], 0)

    def test_main_f_REG_a_single_pass_that_failed_does_not_report_success(self):
        """`run --once` is one pass. On main a programming error ended the process with a traceback (exit status 1)."""
        con = self.db()
        self.patch(collect, "watch_chain", lambda con_: (_ for _ in ()).throw(KeyError("boom")))
        code, err, _ = self.run_cli(con, "run", "--db", self.path, "--once")
        self.note("exit code / exception of `run --once` after a KeyError", [code, type(err).__name__ if err else None])
        self.assertTrue(err is not None or code not in (0, None), "a failed single pass returned exit status 0")

    def test_main_f_HOLE_a_permanent_error_loops_for_ever_one_journal_row_per_pass(self):
        """A permanent programming error: main dies at the first pass; the pull request goes on for ever, silently for the
        caller (exit status never set), and writes one journal row per pass."""
        con = self.db(); passes = [0]

        class Stop(BaseException):
            pass

        def sleep(s):
            passes[0] += 1
            if passes[0] >= 200:
                raise Stop()
        self.patch(collect, "watch_chain", lambda con_: (_ for _ in ()).throw(TypeError("'NoneType' object is not subscriptable")))
        self.patch(time, "sleep", sleep)
        self.patch(store, "connect", lambda path: con)
        died = None
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(["run", "--db", self.path, "--interval", "8"])
        except Stop:
            pass
        except TypeError as e:
            died = e
        n, size = con.execute("select count(*), coalesce(sum(length(kind) + length(body) + length(prev) + length(hash) + 16), 0) from journal").fetchone()
        self.assertEqual(n, 0 if died else passes[0])            # main: no row, the process is gone; PR: exactly one row per pass
        self.assertEqual(store.verify_journal(con)[1], None)
        self.note("passes survived with a permanent TypeError (200 asked)", 0 if died else passes[0])
        self.note("journal rows written", n)
        if n:
            self.note("journal bytes per row (text columns + 16)", round(size / n, 1))
            self.note("rows per day at the default 8 s interval", 86400 // 8)
            self.note("journal megabytes per day at the default 8 s interval", round(size / n * (86400 // 8) / 1e6, 2))

    def test_main_f_HOLE_one_poisoned_candidate_keeps_every_later_candidate_from_being_looked_at(self):
        """An error that is not a SourceError on one candidate (for instance the public-profile page answered as HTML with
        status 200, see test_collect_f_HOLE_...) aborts the scan at that candidate at every pass, in both versions."""
        con = self.db()
        with con:
            store.put_market(con, {"condition_id": "0xpoison", "yes_token": "p1", "no_token": "p2"})
            con.execute("insert into candidates values('0xpoison','YES',?,'pending','')", (T,))
            con.execute("insert into candidates values('0xc1','YES',?,'pending','')", (T + 5,))
        self.patch(collect, "watch_chain", lambda con_: {"from": 1, "to": 1, "fills": 0, "triggers": 0})
        self.patch(collect, "fetch_prices", lambda *a, **k: 0)
        real = detect.evaluate

        def evaluate(con_, key, side, as_of, *a, **k):
            if key == "0xpoison":
                raise ValueError("Expecting value: line 1 column 1 (char 0)")
            return real(con_, key, side, as_of, *a, **k)
        self.patch(detect, "evaluate", evaluate)
        results = [self.run_cli(con, "run", "--db", self.path, "--once")[:2] for _ in range(3)]
        self.assertEqual(con.execute("select state, note from candidates where condition_id='0xc1'").fetchone()[:], ("pending", ""))   # never looked at
        self.note("three passes: (exit code, exception)", [[c, type(e).__name__ if e else None] for c, e in results])
        self.note("pass_error rows", con.execute("select count(*) from journal where kind='pass_error'").fetchone()[0])


# ------------------------------------------------------------------------------------------- chain.py (suspects e, h)
def rpc_logs(logs, asked=None):
    def rpc(method, params, urls=None, **kw):
        if method != "eth_getLogs":
            raise AssertionError("unexpected rpc " + method)
        if asked is not None:
            asked.append(params[0])
        lo, hi = int(params[0]["fromBlock"], 16), int(params[0]["toBlock"], 16)
        return [l for l in logs if lo <= int(l["blockNumber"], 16) <= hi]
    return rpc


class Chain(Base):
    def setUp(self):
        self.good = dict(LOGS[0]); self.block = int(self.good["blockNumber"], 16)
        self.malformed = dict(self.good, topics=self.good["topics"][:3], logIndex="0x999")

    def test_chain_h_FIX_an_undecodable_log_is_collected_instead_of_raising(self):
        self.patch(net, "rpc", rpc_logs([self.good, self.malformed]))
        bad = []
        out = chain.fills(self.block, self.block, bad=bad)
        self.assertEqual((len(out), len(bad)), (1, 1))
        self.assertEqual((sorted(bad[0]), bad[0]["raw"], bad[0]["block"]), (["block", "log_index", "raw", "tx", "why"], self.malformed, self.block))   # the whole log

    def test_chain_SAME_without_a_list_a_malformed_log_still_raises(self):
        """`doctor` (__main__.py:31) calls fills() without `bad`: it must keep failing loudly."""
        self.patch(net, "rpc", rpc_logs([self.good, self.malformed]))
        with self.assertRaises(ValueError):
            chain.fills(self.block, self.block)

    def test_chain_h_FIX_a_log_without_its_data_field_is_collected_too(self):
        """decode_fill raises KeyError (not ValueError) on a log that lacks a field. Until 14 November 2026 `bad` did not
        receive it and the pass failed at the same block at every pass."""
        nodata = {k: v for k, v in self.good.items() if k != "data"}
        self.patch(net, "rpc", rpc_logs([nodata])); bad = []
        self.assertEqual((chain.fills(self.block, self.block, bad=bad), [x["raw"] for x in bad]), ([], [nodata]))
        with self.assertRaises(KeyError):                                    # without a list the caller still sees the error
            chain.fills(self.block, self.block)

    def test_chain_e_FIX_the_third_exchange_is_in_the_log_filter(self):
        asked = []
        self.patch(net, "rpc", rpc_logs([], asked))
        chain.fills(1, 2)
        self.assertIn(V3, asked[0]["address"])
        self.assertEqual(len(asked[0]["address"]), 3)

    def test_chain_e_SAME_a_fill_of_the_third_exchange_decodes_like_the_others(self):
        d = self.good["data"][2:]
        log = dict(self.good, address=V3, data="0x" + d[:64] + f"{int(COMBO):064x}" + d[128:])
        f = chain.decode_fill(log)
        self.assertEqual((f["exchange"], f["token_id"]), (V3, COMBO))
        self.assertEqual(int(f["token_id"]) >> 248, 3)


# --------------------------------------------------------------------------------- collect.py (suspects c, e, h + catch-up)
class FakeNet:
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def get_json(self, url, **kw):
        self.calls.append(url)
        for key, body in self.pages:
            if key in url:
                if isinstance(body, Exception):
                    raise body
                return body
        raise AssertionError("unexpected url " + url)


def chain_rows(node_head=None):
    """A fake chain.fills: one fill a block. With node_head, the node answers only up to its own head, without an error."""
    def fills(a, b, bad=None, proof=None):
        top = b if node_head is None else min(b, node_head[0])
        if proof is not None:
            proof.update(proven=max(top, a - 1), hashed=0)       # every block holds a fill: the answer proves what it shows
        return [fill(tx=f"0x{n:x}", block=n, ts=1000 + 2 * n, token_id="9", shares=100.0, cash=2.0, price=0.02) for n in range(a, top + 1)]
    return fills


class Collect(Base):
    def test_collect_FIX_a_long_outage_is_caught_up_block_by_block(self):
        con = self.db(); self.patch(chain, "fills", chain_rows())
        collect.watch_chain(con, head=1000)
        head = 1000 + collect.MAX_CATCHUP + 500
        for _ in range(10):
            collect.watch_chain(con, head=head)
        blocks = [r[0] for r in con.execute("select block from fills order by block")]
        self.assertEqual(blocks, list(range(997, head - collect.CONFIRMATIONS + 1)))
        self.assertEqual(con.execute("select count(*) from journal where kind='gap'").fetchone()[0], 0)

    def test_collect_SAME_a_short_lag_is_read_without_hole_or_duplicate(self):
        con = self.db(); self.patch(chain, "fills", chain_rows())
        collect.watch_chain(con, head=1000)
        r = collect.watch_chain(con, head=1000 + collect.MAX_CATCHUP)          # exactly the limit: never treated as an outage
        self.assertEqual((r["from"], r["fills"]), (998, 600))                  # 30 chunks of 20 blocks at a pass
        for _ in range(5):
            collect.watch_chain(con, head=1000 + collect.MAX_CATCHUP)
        blocks = [r[0] for r in con.execute("select block from fills order by block")]
        self.assertEqual(blocks, list(range(997, 1000 + collect.MAX_CATCHUP - collect.CONFIRMATIONS + 1)))
        self.assertEqual(con.execute("select count(*) from journal").fetchone()[0], 0)

    def test_collect_h_FIX_a_node_that_is_behind_does_not_move_the_checkpoint_past_what_it_served(self):
        """The head comes from one endpoint, the logs possibly from another (net.rpc falls back in order): a node 7 blocks
        behind answers eth_getLogs up to its own head. Until 14 November 2026 the checkpoint went to head - 3 and blocks
        991 to 997 were never read again; now it stops at the last block the answer shows."""
        con = self.db(); node = [990]; self.patch(chain, "fills", chain_rows(node))
        with con:
            store.checkpoint(con, "chain", {"block": 980})
        collect.watch_chain(con, head=1000)
        self.assertEqual(store.checkpoint(con, "chain")["block"], 990)
        self.assertEqual(collect.watch_chain(con, head=1000)["to"], 990)       # still behind: nothing moves
        node[0] = 10 ** 9                                                      # the node has caught up
        r = collect.watch_chain(con, head=1010)
        self.assertEqual(r["from"], 991)
        self.assertEqual(sorted(set(range(981, 1008)) - {r[0] for r in con.execute("select block from fills")}), [])

    def test_collect_h_FIX_blocks_without_any_fill_are_proven_by_their_hash_not_assumed(self):
        """The real reader behind watch_chain (chain.proven_logs): two fills, then blocks without any. A node that holds
        those blocks proves them empty one by one; a node that refuses a block by its hash leaves the checkpoint under it."""
        good = dict(LOGS[0]); b = int(good["blockNumber"], 16); holds = [b + 6]

        def rpc(method, params, urls=None, **kw):
            if method == "eth_getBlockByNumber":
                n = int(params[0], 16)
                return {"number": hex(n), "hash": "0x" + f"{n:064x}", "timestamp": hex(T)}
            q = params[0]
            if "blockHash" in q:
                if int(q["blockHash"], 16) > holds[0]:
                    raise net.SourceError("unknown block")
                return []
            return [l for l in (good, dict(good, logIndex="0x998")) if int(q["fromBlock"], 16) <= b <= int(q["toBlock"], 16)]
        self.patch(net, "rpc", rpc); con = self.db()
        with con:
            store.checkpoint(con, "chain", {"block": b - 1})
        head = b + 10 + collect.CONFIRMATIONS
        self.assertEqual((collect.watch_chain(con, head=head)["to"], collect.watch_chain(con, head=head)["to"]), (b + 6, b + 6))   # refused at b + 7: it waits
        holds[0] = b + 10
        self.assertEqual((collect.watch_chain(con, head=head)["to"], con.execute("select count(*) from fills").fetchone()[0]), (b + 10, 2))

    def test_collect_h_FIX_an_undecodable_log_is_journaled_and_the_feed_goes_on(self):
        good = dict(LOGS[0]); b = int(good["blockNumber"], 16)
        self.patch(net, "rpc", rpc_logs([good, dict(good, topics=good["topics"][:3], logIndex="0x999")]))
        con = self.db()
        with con:
            store.checkpoint(con, "chain", {"block": b - 1})
        r = collect.watch_chain(con, head=b + collect.CONFIRMATIONS)
        self.assertEqual((r["fills"], store.checkpoint(con, "chain")["block"]), (1, b))
        body = [json.loads(x[0]) for x in con.execute("select body from journal where kind='undecodable_log'")]
        self.assertEqual(len(body), 1)
        self.assertEqual((sorted(body[0]), body[0]["raw"]["topics"]), (["block", "log_index", "raw", "tx", "why"], good["topics"][:3]))   # the whole log is kept
        self.note("fields journaled for an undecodable log", sorted(body[0]))

    def test_collect_h_HOLE_an_outage_whose_blocks_no_endpoint_serves_any_more(self):
        """Report only, measures a change without judging it. After a very long outage every endpoint may refuse the old
        range (pruned history). main journaled a gap and resumed at the head; the pull request skips nothing, so it asks
        the same range at every pass and never reaches the head. Whether public nodes refuse such a range: not verified."""
        con = self.db(); head = 1000 + collect.MAX_CATCHUP + 5000

        def fills(a, b, bad=None, proof=None):
            if a < head - 2000:
                raise net.SourceError("history pruned")
            return []
        self.patch(chain, "fills", fills)
        with con:
            store.checkpoint(con, "chain", {"block": 1000})
        passes = []
        for _ in range(3):
            try:
                collect.watch_chain(con, head=head); passes.append("ok")
            except net.SourceError:
                passes.append("source error")
        self.note("three passes", passes)
        self.note("blocks between the checkpoint and the readable head after three passes", head - collect.CONFIRMATIONS - store.checkpoint(con, "chain")["block"])
        self.note("journal kinds", sorted({r[0] for r in con.execute("select kind from journal")}))

    def test_collect_FIX_an_excluded_kind_stays_excluded_at_every_fill(self):
        con = self.db()
        with con:
            store.put_market(con, {"condition_id": "0xg", "yes_token": "70", "no_token": "71", "tags": ["games"]})
        self.assertEqual(collect._trigger(con, fill(token_id="70", cash=250.0, price=0.14)), 0)

    def test_collect_SAME_a_known_market_without_excluded_tag_still_opens_a_candidate(self):
        con = self.db()
        with con:
            store.put_market(con, {"condition_id": "0xp", "yes_token": "80", "no_token": "81", "tags": ["politics"]})
            store.put_market(con, {"condition_id": "0xq", "yes_token": "90", "no_token": "91"})                    # no tag at all
        self.assertEqual(collect._trigger(con, fill(token_id="80", cash=250.0, price=0.14)), 1)
        self.assertEqual(collect._trigger(con, fill(token_id="91", cash=250.0, price=0.14)), 1)
        self.assertEqual(tup(con.execute("select condition_id, side, state from candidates order by 1")),
                         [("0xp", "YES", "pending"), ("0xq", "NO", "pending")])

    def test_collect_e_SAME_a_combinatorial_token_is_asked_to_gamma_once_then_stays_excluded(self):
        con = self.db(); fake = FakeNet([("clob_token_ids", [])]); self.patch(net, "get_json", fake.get_json)
        self.assertEqual(collect._trigger(con, fill(token_id=COMBO, cash=250.0, price=0.40)), 1)
        detect.scan(con, now=T + 10)
        self.assertEqual(tup(con.execute("select condition_id, state from candidates")), [("token:" + COMBO, "excluded")])
        self.assertEqual(len(fake.calls), 2)                                    # open markets, then closed ones
        self.assertEqual(collect._trigger(con, fill(token_id=COMBO, tx="0x2", ts=T + 20, cash=900.0, price=0.45)), 0)
        detect.scan(con, now=T + 30)
        self.assertEqual(len(fake.calls), 2)                                    # never asked again
        self.assertEqual(con.execute("select count(*) from candidates").fetchone()[0], 1)
        self.assertEqual(con.execute("select count(*) from tokens where token_id=?", (COMBO,)).fetchone()[0], 0)

    def test_collect_e_HOLE_passes_before_a_real_candidate_is_looked_at_among_60_unknown_tokens(self):
        con = self.db(); fake = FakeNet([("clob_token_ids", [])]); self.patch(net, "get_json", fake.get_json)
        self.patch(collect, "fetch_prices", lambda *a, **k: 0)
        with con:
            for i in range(30):
                con.execute("insert into candidates values(?,?,?,?,?)", (f"token:{int(COMBO) + 1 + i}", "?", T - 30 + i, "new", ""))
                con.execute("insert into candidates values(?,?,?,?,?)", (f"token:{int(COMBO) + 100 + i}", "?", T + 1 + i, "new", ""))
            con.execute("insert into candidates values('0xc1','YES',?,'pending','')", (T,))
        n = 0
        while con.execute("select note from candidates where condition_id='0xc1'").fetchone()[0] == "":
            n += 1; detect.scan(con, now=T + 100 + n)
            self.assertLessEqual(n, 4)
        self.note("passes until the real candidate is evaluated (30 older and 30 newer unknown tokens)", n)
        self.note("gamma calls for 60 unknown tokens when done", len(fake.calls))

    def test_collect_c_SAME_a_wallet_whose_first_trade_is_this_one_is_not_an_error(self):
        con = self.db()
        first = {"data": [{"timestamp": 1000, "type": "TRADE"}], "pagination": {}}
        self.patch(net, "get_json", FakeNet([("sort_direction=ASC", first), ("v2/activity", {"data": [], "pagination": {}})]).get_json)
        self.patch(net, "fetch", lambda url, **kw: (404, b"{}"))
        b = collect.baseline(con, "0xw", 1000)
        self.assertEqual((b["first_activity"], b["prior_rows"], b["prior_trades"], b["prior_markets"]), (1000, 0, 0, 0))

    def test_collect_c_FIX_an_empty_first_activity_answer_is_a_failed_source(self):
        con = self.db()
        self.patch(net, "get_json", FakeNet([("v2/activity", {"data": [], "pagination": {}})]).get_json)
        self.patch(net, "fetch", lambda url, **kw: (404, b"{}"))
        with self.assertRaises(net.SourceError):
            collect.baseline(con, "0xw", 1000)
        self.assertEqual(con.execute("select count(*) from baselines").fetchone()[0], 0)       # and nothing wrong is cached

    def test_collect_c_SAME_the_funding_walk_never_asks_the_history_of_a_payer(self):
        """baseline() is asked for tape wallets only (detect.py:147, 175, 201). The payers, two hops up, are described from
        the chain alone: a key that never traded is never sent to the activity endpoint."""
        con = self.db()
        paid = {"0xproxy": [{"tx": "0xt1", "log_index": 0, "block": 90, "ts": 5000, "payer": "0xnewkey", "to": "0xproxy", "token": "t", "amount": 500.0}],
                "0xnewkey": [{"tx": "0xt2", "log_index": 0, "block": 80, "ts": 4000, "payer": "0xhub", "to": "0xnewkey", "token": "t", "amount": 500.0}]}
        self.patch(chain, "block_at", lambda ts: 100)
        self.patch(chain, "head", lambda: 100 + 20 + collect.SETTLED + 1)                      # the range is settled: it is frozen
        self.patch(chain, "transfers_to", lambda address, a, b, **k: [dict(r) for r in paid.get(address, [])])
        self.patch(chain, "account_kind", lambda address, block=None: {"address": address, "kind": "key", "nonce": 1 if address == "0xnewkey" else 240})
        self.patch(collect, "baseline", lambda *a, **k: self.fail("baseline asked for " + str(a[1])))
        self.patch(net, "get_json", lambda *a, **k: self.fail("network asked: " + str(a[0])))
        rows = collect.funding(con, "0xproxy", 0, 6000)
        self.assertEqual([r["payer"] for r in rows], ["0xnewkey"])
        self.assertEqual(tup(con.execute("select proxy, payer from funding order by ts")), [("0xnewkey", "0xhub"), ("0xproxy", "0xnewkey")])
        with con:
            store.add_fills(con, [fill(wallet="0xproxy", ts=5500)], "api")
        self.assertEqual(detect.clusters(con, "ev", 6000), [])
        self.assertEqual(detect._roots(con, "0xproxy", 6000), {"0xnewkey", "0xhub"})

    def test_collect_c_HOLE_a_candidate_whose_source_always_fails_never_expires(self):
        """Both versions: scan() leaves a candidate 'pending' on a SourceError without looking at its age (detect.py, the
        except branch), so a source that fails for ever on one candidate keeps it open, and asked again, for ever."""
        con = self.db()
        with con:
            con.execute("insert into candidates values('0xc1','YES',?,'pending','')", (T,))
        self.patch(collect, "fetch_prices", lambda *a, **k: (_ for _ in ()).throw(net.SourceError("HTTP 400", 400)))
        for hours in (1, 3, 30):
            detect.scan(con, now=T + hours * 3600)
            state, note = con.execute("select state, note from candidates").fetchone()
            self.assertEqual(state, "pending"); self.assertTrue(note.startswith("source error"))

    def test_collect_f_HOLE_a_profile_page_that_is_not_json_is_not_a_source_error(self):
        """collect.baseline reads the public profile with net.fetch and json.loads (collect.py:160-163 in the pull request):
        an HTML page served with status 200 raises ValueError there, in both versions. net.get_json was fixed, this was not."""
        con = self.db()
        first = {"data": [{"timestamp": 900, "type": "TRADE"}], "pagination": {}}
        self.patch(net, "get_json", FakeNet([("sort_direction=ASC", first), ("v2/activity", {"data": [], "pagination": {}})]).get_json)
        self.patch(net, "fetch", lambda url, **kw: (200, b"<!DOCTYPE html><title>Just a moment...</title>"))
        with self.assertRaises(ValueError) as c:
            collect.baseline(con, "0xw", 1000)
        self.assertNotIsInstance(c.exception, net.SourceError)


# --------------------------------------------------------------------------------------------------- net.py (suspect d)
class Net(Base):
    def test_net_d_FIX_a_200_answer_that_is_not_json_is_a_failed_source(self):
        self.patch(net, "fetch", lambda url, **kw: (200, b"<html>rate limited</html>"))
        with self.assertRaises(net.SourceError):
            net.get_json("https://example.invalid/x")

    def test_net_d_FIX_rpc_goes_to_the_next_endpoint_after_an_html_page(self):
        def fetch(url, **kw):
            return (200, b"<html></html>") if "first" in url else (200, b'{"jsonrpc": "2.0", "id": 1, "result": "0x10"}')
        self.patch(net, "fetch", fetch)
        self.assertEqual(net.rpc("eth_blockNumber", [], urls=["https://first.invalid", "https://second.invalid"]), "0x10")

    def test_net_d_SAME_the_error_class_is_a_runtime_error_and_http_errors_are_unchanged(self):
        self.assertTrue(issubclass(net.SourceError, RuntimeError)); self.assertFalse(issubclass(net.SourceError, ValueError))
        self.patch(net, "fetch", lambda url, **kw: (503, b"busy"))
        with self.assertRaises(net.SourceError) as c:
            net.get_json("https://example.invalid/x")
        self.assertEqual(c.exception.status, 503)
        self.patch(net, "fetch", lambda url, **kw: (200, b'{"a": [1, 2]}'))
        self.assertEqual(net.get_json("https://example.invalid/x"), {"a": [1, 2]})


# ------------------------------------------------------------------------------------------------- store.py (suspect g)
def raw_tape(con, condition_id, a, b):
    """The query of origin/main (store.py:61-65 there): every stored row, in chain order."""
    return [tuple(r) for r in con.execute(
        "select f.ts, f.wallet, f.side, t.outcome, f.shares, f.price from fills f join tokens t on t.token_id=f.token_id "
        "where t.condition_id=? and f.ts between ? and ? order by f.ts, f.block, f.log_index", (condition_id, a, b))]


class Tape(Base):
    def test_store_g_FIX_a_fill_held_by_the_chain_and_by_the_data_api_counts_once(self):
        con = self.db(); f = fill(tx="0xa", log_index=3, block=5, ts=200, shares=10.0, cash=3.0)
        with con:
            store.add_fills(con, [f, dict(f, log_index=4)], "chain")
            store.add_fills(con, [dict(f, log_index=-1, block=None), dict(f, log_index=-2, block=None)], "api")
        self.assertEqual(len(store.tape(con, "0xc1", 0, 999)), 2)

    def test_store_g_SAME_one_source_alone_keeps_every_row_even_identical_ones(self):
        con = self.db(); rnd = random.Random(7)
        rows = [fill(tx=f"0x{i:x}", log_index=i, block=1000 + i // 7, ts=500 + i // 7, wallet=rnd.choice(["0xa", "0xb", "0xc"]),
                     token_id=rnd.choice(["1", "2"]), side=rnd.choice(["BUY", "SELL"]), shares=rnd.choice([10.0, 10.00004, 250.5]),
                     price=rnd.choice([0.3, 0.3000004, 0.41])) for i in range(400)]
        with con:
            store.add_fills(con, rows, "chain")
        got, want = store.tape(con, "0xc1", 0, 9999), raw_tape(con, "0xc1", 0, 9999)
        self.assertEqual(len(got), 400)
        # same rows up to the rounding of the key (4 decimals of a share, 6 of a price): compare on the key itself
        key = lambda r: (r[0], r[1], r[2], r[3], round(r[4], 4), round(r[5], 6))
        self.assertEqual(collections.Counter(map(key, got)), collections.Counter(map(key, want)))
        self.assertEqual([r[0] for r in got], sorted(r[0] for r in got))          # oldest first
        self.note("rows whose place differs from the chain order (400 random rows, many identical)", sum(a != b for a, b in zip(got, want)))

    def test_store_g_REG_rows_of_one_source_stay_in_chain_order(self):
        """Three fills of one second, in log order A, B, A (A twice the same). The tape is 'oldest first' in chain order."""
        con = self.db()
        a = fill(tx="0xa", block=5, ts=200, shares=100.0, cash=41.0, price=0.41)
        with con:
            store.add_fills(con, [dict(a, log_index=1), dict(a, log_index=2, shares=100.0, cash=95.0, price=0.95), dict(a, log_index=3)], "chain")
        self.assertEqual([r[5] for r in store.tape(con, "0xc1", 0, 999)], [0.41, 0.95, 0.41])
        self.assertEqual(store.tape(con, "0xc1", 0, 999), raw_tape(con, "0xc1", 0, 999))

    def test_store_g_REG_the_price_at_the_alert_is_the_price_of_the_last_buy(self):
        """Consequence in tapefeat: p_alert is the price of the last buy at or before the alert time (tapefeat.py:37), and
        a p_alert above 0.90 closes the case as 'price_above_post_max'. Same three fills as above at the last second."""
        con = self.db(); base, t0, t1 = 0.03, 1000, 4000
        rows = [fill(tx="0x1", log_index=1, block=10, ts=1500, wallet="0xA", shares=20000.0, cash=1000.0, price=0.05),
                fill(tx="0x2", log_index=1, block=11, ts=1600, wallet="0xA", shares=15000.0, cash=1500.0, price=0.10),
                fill(tx="0x3", log_index=1, block=30, ts=3900, wallet="0xD", shares=100.0, cash=41.0, price=0.41),
                fill(tx="0x3", log_index=2, block=30, ts=3900, wallet="0xD", shares=100.0, cash=95.0, price=0.95),
                fill(tx="0x3", log_index=3, block=30, ts=3900, wallet="0xD", shares=100.0, cash=41.0, price=0.41)]
        with con:
            store.add_fills(con, rows, "chain")
        feat, why = tapefeat.alert_features(store.tape(con, "0xc1", 0, 9999), "YES", base, t0, t1)
        self.note("alert_features on A, B, A at the last second", why or {"p_alert": feat["p_alert"]})
        self.assertIsNone(why)
        self.assertEqual(feat["p_alert"], 0.41)

    def test_store_g_HOLE_two_copies_whose_prices_round_apart_are_both_kept(self):
        """The key rounds the price to 6 decimals: a chain price of 0.12345650001 and an API price of 0.1234564999 are one
        fill but two keys. Both versions then count the fill twice (main always did). On the 942 real pairs of 2026-11-14
        this never happened (g_dedup_key_rate.out)."""
        con = self.db(); f = fill(tx="0xa", log_index=3, block=5, ts=200, shares=10.0, cash=1.2345650001, price=0.12345650001)
        with con:
            store.add_fills(con, [f], "chain")
            store.add_fills(con, [dict(f, log_index=-1, block=None, price=0.1234564999)], "api")
        self.assertEqual(len(store.tape(con, "0xc1", 0, 999)), 2)


# ------------------------------------------------------------------------------------------ detect.py (suspects a, b, i)
class FollowUp(Base):
    def follow(self, con, side, as_of=T + 5000, condition="0xc1"):
        asked = []

        def baseline(con_, wallet, first_ts):
            asked.append((wallet, first_ts)); return {"prior_markets": 99, "first_activity": None}
        self.patch(collect, "baseline", baseline)
        detect.followup(con, {"condition_id": condition, "side": side, "t_first": T, "features": {"initiator": "0xinit"}, "funding": []}, as_of)
        return asked

    def test_detect_a_SAME_only_the_buyers_of_the_alerted_side_are_followed(self):
        con = self.db()
        with con:
            store.add_fills(con, [fill(tx="0x1", wallet="0xyes", token_id="1", ts=T + 10, shares=5000.0, cash=1500.0),
                                  fill(tx="0x2", wallet="0xno", token_id="2", ts=T + 20, shares=5000.0, cash=1500.0),
                                  fill(tx="0x3", wallet="0xseller", token_id="1", side="SELL", ts=T + 30, shares=5000.0, cash=1500.0),
                                  fill(tx="0x4", wallet="0xinit", token_id="1", ts=T + 1, shares=5000.0, cash=1500.0),
                                  fill(tx="0x5", wallet="0xsmall", token_id="1", ts=T + 40, shares=500.0, cash=150.0),
                                  fill(tx="0x6", wallet="0xlate", token_id="1", ts=T + 6000, shares=5000.0, cash=1500.0)], "api")
        self.assertEqual(self.follow(con, "YES"), [("0xyes", T + 10)])
        self.assertEqual(self.follow(con, "NO"), [("0xno", T + 20)])

    def test_detect_a_SAME_a_binary_market_with_other_outcome_names_is_followed_by_token_position(self):
        """store.put_market writes "Yes" for yes_token and "No" for no_token whatever the market calls its outcomes
        (store.py:57-58), and collect.resolve refuses a market whose outcomes are not ["Yes", "No"] (collect.py:88)."""
        con = self.db(market=False)
        with con:
            store.put_market(con, {"condition_id": "0xud", "yes_token": "11", "no_token": "12", "event_slug": "ev", "outcomes": ["Up", "Down"]})
            store.add_fills(con, [fill(tx="0x1", wallet="0xup", token_id="11", ts=T + 10, shares=5000.0, cash=1500.0),
                                  fill(tx="0x2", wallet="0xdown", token_id="12", ts=T + 20, shares=5000.0, cash=1500.0)], "chain")
        self.assertEqual(tup(con.execute("select token_id, outcome from tokens order by 1")), [("11", "Yes"), ("12", "No")])
        self.assertEqual(self.follow(con, "YES", condition="0xud"), [("0xup", T + 10)])
        self.assertEqual(self.follow(con, "NO", condition="0xud"), [("0xdown", T + 20)])
        fake = FakeNet([("clob_token_ids", [{"conditionId": "0xzz", "clobTokenIds": '["21", "22"]', "outcomes": '["Up", "Down"]'}])])
        self.patch(net, "get_json", fake.get_json)
        self.assertIsNone(collect.resolve(con, "21"))

    def test_detect_b_REG_a_buyer_of_exactly_the_threshold_is_followed(self):
        """One on-chain order of exactly 1,000.000000 USD. The fill stores cash = 1000.0 and price = cash / shares; the pull
        request compares shares * price with FOLLOW_MIN_CASH. For 3,000 shares the product is 1000.0, for 1,100.000012
        shares it is 999.9999999999999 (22.8 % of 200,000 consecutive share amounts, see notes)."""
        con = self.db(); cash, micro = 1000_000000, 1100_000012
        f = fill(tx="0x1", wallet="0xexact", token_id="1", ts=T + 10, shares=micro / 1e6, cash=cash / 1e6, price=cash / micro)
        self.assertEqual(f["cash"], detect.FOLLOW_MIN_CASH)
        self.note("shares * price for this fill", repr(f["shares"] * f["price"]))
        with con:
            store.add_fills(con, [f], "chain")
        self.assertEqual(self.follow(con, "YES"), [("0xexact", T + 10)])

    def test_detect_b_FIX_a_buyer_is_not_followed_because_its_fills_are_stored_twice(self):
        con = self.db(); f = fill(tx="0x1", log_index=3, block=5, wallet="0x600", token_id="1", ts=T + 10, shares=2000.0, cash=600.0, price=0.3)
        with con:
            store.add_fills(con, [f], "chain"); store.add_fills(con, [dict(f, log_index=-1, block=None)], "api")
        self.assertEqual(self.follow(con, "YES"), [])                            # 600 USD bought, not 1,200

    def test_detect_b_SAME_a_buyer_above_the_threshold_in_two_sources_is_followed_once(self):
        con = self.db(); f = fill(tx="0x1", log_index=3, block=5, wallet="0xbig", token_id="1", ts=T + 10, shares=5000.0, cash=1500.0, price=0.3)
        with con:
            store.add_fills(con, [f], "chain"); store.add_fills(con, [dict(f, log_index=-1, block=None)], "api")
        self.assertEqual(self.follow(con, "YES"), [("0xbig", T + 10)])


class Prices(Base):
    def candidate(self, con, now):
        asked = []
        self.patch(collect, "fetch_prices", lambda con_, token, start, end: asked.append((start, end)))
        with con:
            con.execute("insert into candidates values('0xc1','YES',?,'pending','')", (now,))
        return asked

    def test_detect_i_SAME_the_first_fetch_happens_when_no_price_is_stored(self):
        con = self.db(); asked = self.candidate(con, T)
        detect.scan(con, now=T)
        self.assertEqual(asked, [(T - 14 * 86400, T)])

    def test_detect_i_SAME_prices_are_read_again_one_grid_step_after_the_last_point(self):
        con = self.db(); asked = self.candidate(con, T)
        with con:
            con.execute("insert into prices values('1',?,0.03)", (T - ignition.GRID,))
        detect.scan(con, now=T)
        self.assertEqual(asked, [(T - ignition.GRID - 3600, T)])

    def test_detect_i_FIX_prices_are_not_asked_twice_inside_one_grid_step(self):
        con = self.db(); asked = self.candidate(con, T)
        with con:
            con.execute("insert into prices values('1',?,0.03)", (T - 300,))
        detect.scan(con, now=T)
        self.assertEqual(asked, [])

    def test_detect_i_HOLE_time_to_see_a_jump_when_the_endpoint_adds_a_live_point(self):
        """The price endpoint returns its 10-minute points and one more point at the time of the request (measured on the
        store of the live run of 2026-11-14: grid near second 20, last point of every token near second 490). The live
        point is stored, so 'GRID seconds after the last stored point' means 'GRID seconds after the last request'."""
        con = self.db(); t_open = T - T % 600 + 100; t_jump = t_open + 60; now = [0]; calls = []; seen = []

        def price(t):
            return 0.03 if t < t_jump else 0.40

        def fetch_prices(con_, token, start, end):
            calls.append(end); start, end = int(start), int(end)
            pts = [(token, t, price(t)) for t in range(start - start % 600 + 20, end + 1, 600) if t >= start] + [(token, end, price(end))]
            with con_:
                con_.executemany("insert or replace into prices values(?,?,?)", pts)

        def fetch_tape(con_, cid, down_to, max_pages=300, fresh=False):
            seen.append(now[0]); return {"rows": 0, "pages": 1, "complete": True}
        self.patch(collect, "fetch_prices", fetch_prices); self.patch(collect, "fetch_tape", fetch_tape)
        with con:
            con.execute("insert into candidates values('0xc1','YES',?,'pending','')", (t_open,))
        for now[0] in range(t_open + 8, t_open + 1300, 8):
            detect.scan(con, now=now[0])
            if seen:
                break
        self.assertTrue(seen)
        delay = seen[0] - t_jump
        self.note("seconds between the jump and the pass that sees the ignition", delay)
        self.note("price requests until then", len(calls))
        self.assertLessEqual(delay, ignition.GRID + 8)


def simulate(case, rate, failing, horizon_h=3.0, step=60):
    """The real scan() on a stream of candidates. `rate` candidates an hour arrive from T; each stays 'pending' with
    'no_ignition' until it is looked at more than two hours after its first sight (then scan() expires it). `failing`
    older candidates raise a SourceError at every look. A target candidate arrives two hours in; its alert time is 15
    minutes later. Returns the seconds between the target's first sight and the pass that emits its alert, or None."""
    con = case.db(market=False); t_target = T + 2 * 3600; fail = {f"0xfail{i}" for i in range(failing)}
    case.patch(collect, "fetch_prices", lambda *a, **k: 0)
    case.patch(collect, "fetch_tape", lambda *a, **k: {"rows": 0, "pages": 1, "complete": True})

    def evaluate(con_, key, side, now, *a, **k):
        if key in fail:
            raise net.SourceError("HTTP 400 for the price series", 400)
        if key != "0xtarget":
            return "none", "no_ignition"
        if now < t_target + tapefeat.W_LONELY:
            return "pending", "before_alert_time"
        return "alert", {"id": "target", "t_first": t_target, "t_alert": t_target + tapefeat.W_LONELY, "condition_id": key, "side": side, "level": "LONELY_THIN",
                         "features": {"initiator": "0xinit"}, "evidence_tx": []}
    case.patch(detect, "evaluate", evaluate)
    case.patch(detect, "_history", lambda *a, **k: None)   # adapted on 15 November 2026: scan asks the funding again before it records an alert

    def add(key, first_seen):
        store.put_market(con, {"condition_id": key, "yes_token": key + "y", "no_token": key + "n"})
        con.execute("insert into candidates values(?,?,?,?,?)", (key, "YES", first_seen, "pending", ""))
    with con:
        for i, key in enumerate(sorted(fail)):
            add(key, T - 60 - i)
    k, done = 0, False
    for now in range(T + step, int(t_target + horizon_h * 3600) + 1, step):
        with con:
            while T + k * 3600 / rate <= now:
                add(f"0xbg{k}", int(T + k * 3600 / rate)); k += 1
            if not done and now >= t_target:
                add("0xtarget", t_target); done = True
        if any(a["id"] == "target" for a in detect.scan(con, now=now)):
            return now - t_target
    return None


class Budget(Base):
    def test_detect_i_SAME_every_candidate_is_looked_at_when_they_fit_the_budget(self):
        con = self.db(market=False); self.patch(collect, "fetch_prices", lambda *a, **k: 0)
        with con:
            for i in range(20):
                store.put_market(con, {"condition_id": f"0x{i}", "yes_token": f"{i}y", "no_token": f"{i}n"})
                con.execute("insert into candidates values(?,?,?,?,?)", (f"0x{i}", "YES", T + i, "pending", ""))
        detect.scan(con, now=T + 100)
        self.assertEqual(con.execute("select count(*) from candidates where note='no_ignition'").fetchone()[0], 20)

    def test_detect_i_FIX_the_newest_candidate_does_not_wait_behind_twenty_older_ones(self):
        con = self.db(market=False); self.patch(collect, "fetch_prices", lambda *a, **k: 0)
        with con:
            for i in range(26):
                store.put_market(con, {"condition_id": f"0x{i}", "yes_token": f"{i}y", "no_token": f"{i}n"})
                con.execute("insert into candidates values(?,?,?,?,?)", (f"0x{i}", "YES", T + i, "pending", ""))
        detect.scan(con, now=T + 100)
        self.assertEqual(con.execute("select note from candidates where condition_id='0x25'").fetchone()[0], "no_ignition")

    def test_detect_i_HOLE_time_to_the_alert_of_a_candidate_in_a_steady_stream(self):
        """No failing candidate. 66 an hour is the rate of pending candidates of the 10-minute live run of 2026-11-14
        (11 in 604 s, at start-up: an upper figure, the steady rate was not measured); 20 an hour is a calmer stream.
        The alert time of the target is 900 s after its first sight."""
        for rate in (20, 66):
            lat = simulate(self, rate, 0)
            self.note(f"seconds from first sight to the alert at {rate} candidates an hour", lat)
            self.assertIsNotNone(lat)

    def test_detect_i_REG_a_candidate_still_gets_its_alert_when_twelve_older_ones_fail_for_ever(self):
        """Twelve candidates whose source fails at every look (they never expire, see test_collect_c_HOLE_...). main kept
        8 of its 20 first-in-first-out places for the others; the pull request gives the oldest candidates 10 places, all
        taken by the failing ones, and a candidate is then looked at only while it is one of the 10 newest."""
        lat = simulate(self, 66, 12)
        self.note("seconds from first sight to the alert at 66 candidates an hour with 12 failing for ever", lat)
        self.assertIsNotNone(lat, "the target candidate never got its alert in the three hours after its alert time")

    def test_detect_i_SAME_a_candidate_whose_source_failed_is_asked_again_when_there_is_room(self):
        """A source error must stay a retry, in every version (and with fix_i, which only moves such a candidate behind
        the others among the oldest)."""
        con = self.db(market=False); calls = []
        with con:
            for i in range(12):
                store.put_market(con, {"condition_id": f"0x{i}", "yes_token": f"{i}y", "no_token": f"{i}n"})
                con.execute("insert into candidates values(?,?,?,?,?)", (f"0x{i}", "YES", T + i, "pending", ""))

        def fetch_prices(con_, token, start, end):
            calls.append(token)
            if token == "0y" and calls.count("0y") == 1:
                raise net.SourceError("HTTP 429", 429)
            return 0
        self.patch(collect, "fetch_prices", fetch_prices)
        detect.scan(con, now=T + 100)
        self.assertTrue(con.execute("select note from candidates where condition_id='0x0'").fetchone()[0].startswith("source error"))
        detect.scan(con, now=T + 108)
        self.assertEqual(con.execute("select note from candidates where condition_id='0x0'").fetchone()[0], "no_ignition")

    def test_detect_i_HOLE_same_with_a_calmer_stream(self):
        lat = simulate(self, 20, 12)
        self.note("seconds from first sight to the alert at 20 candidates an hour with 12 failing for ever", lat)
        self.assertIsNotNone(lat)


if __name__ == "__main__":
    prog = unittest.main(exit=False)
    bad = {t.id().split(".")[-1]: kind for kind, lst in (("FAIL", prog.result.failures), ("ERROR", prog.result.errors)) for t, _ in lst}
    names = sorted(n for c in (MainLoop, Chain, Collect, Net, Tape, FollowUp, Prices, Budget) for n in dir(c) if n.startswith("test_"))
    table = {n: bad.get(n, "ok") for n in names}
    print("\nRESULTS (version: %s)" % ROOT)
    for n in names:
        print(f"  {table[n]:5} {n}")
    if os.environ.get("PHI_RESULTS"):
        with open(os.environ["PHI_RESULTS"], "w") as f:
            json.dump(table, f, indent=1, sort_keys=True)
    sys.exit(not prog.result.wasSuccessful())
