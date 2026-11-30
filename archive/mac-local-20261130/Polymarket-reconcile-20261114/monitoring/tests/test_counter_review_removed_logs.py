"""Findings coverage-F1 and coverage-F2 of the independent counter-review of 15 November 2026 (GPT through the Codex CLI),
each reproduced by a reviewer that did not write the fix. Offline.
Counter-review of findings coverage-F1 and coverage-F2. Offline."""
import copy, os, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.environ.get("PHI_MONITORING") or os.path.dirname(HERE)))
sys.path.insert(0, HERE)
from test_review_coverage import World, Case, fill_log, transfer_log, matches, W, K, BASE, h32   # noqa: E402
from phi_monitor import chain, collect, net                                                     # noqa: E402
from phi_monitor import store as mstore                                                         # noqa: E402
from phi_engine import asof, feed, store, enrich                                                # noqa: E402


class CounterReview(Case):
    def removed_range_rpc(self, world):
        """A lagging logs node: canonical logs only through block 110 (none there), but it returns a removed log R of an
        abandoned block 119 for any range that contains 119. Headers and block hashes come from `world` (fresh, tip 120)."""
        R = dict(fill_log(119, 0), removed=True, blockHash=h32("abandoned 119"))

        def rpc(method, params, urls=None, **kw):
            if method == "eth_getLogs" and "blockHash" not in params[0]:
                a, b = int(params[0]["fromBlock"], 16), int(params[0]["toBlock"], 16)
                canon = [l for n in range(a, min(b, 110) + 1) for l in world.blocks.get(n, []) if matches(l, params[0])]
                return copy.deepcopy(canon + ([R] if a <= 119 <= b else []))
            return world.rpc(method, params, urls=urls, **kw)
        return rpc

    def test_coverage_F1(self):
        world = World(123); world.put(115)                       # finalized = 120; canonical fill F at 115, unread by the lagging node
        rpc = self.removed_range_rpc(world)
        con = self.engine()
        with con:
            store.checkpoint(con, "chain", {"block": 99, "t": 1.0, "block_ts": None})
        feed.watch(con, max_chunks=1, rpc=rpc, now=lambda: 2.0)
        engine_cp = store.checkpoint(con, "chain")["block"]
        m = mstore.connect(os.path.join(self.dir.name, "m.sqlite")); self.addCleanup(m.close)
        with m:
            mstore.checkpoint(m, "chain", {"block": 99, "t": 1.0})
        with mock.patch.object(net, "rpc", rpc):
            collect.watch_chain(m, max_chunks=1, head=123)
        monitor_cp = mstore.checkpoint(m, "chain")["block"]
        # claim B1/B2/B5: the removed log proves nothing. Here another node answers each block by its hash, so the blocks are
        # proven one by one and the checkpoint may pass 115, but only with its fill read: stored and counted, in both stores
        stored = con.execute("select count(*) from fills where block=115").fetchone()[0], m.execute("select count(*) from fills where block=115").fetchone()[0]
        self.assertEqual((engine_cp, monitor_cp, stored, self.counted(con)), (120, 120, (1, 1), 1))
        self.assertEqual(con.execute("select count(*) from quarantine").fetchone()[0], 1)        # the removed log itself is kept, as before

    def test_coverage_F1_no_node_answers_by_hash(self):
        """The same node that is behind, and nobody to answer a block by its hash: the removed log of block 119 must not
        move either checkpoint, and the fill of block 115 stays to be read."""
        world = World(123); world.put(115); behind = self.removed_range_rpc(world)

        def rpc(method, params, urls=None, **kw):
            if method == "eth_getLogs" and "blockHash" in params[0]:
                raise net.SourceError("unknown block")
            return behind(method, params, urls=urls, **kw)
        con = self.engine()
        with con:
            store.checkpoint(con, "chain", {"block": 99, "t": 1.0, "block_ts": None})
        feed.watch(con, max_chunks=1, rpc=rpc, now=lambda: 2.0)
        m = mstore.connect(os.path.join(self.dir.name, "m2.sqlite")); self.addCleanup(m.close)
        with m:
            mstore.checkpoint(m, "chain", {"block": 99, "t": 1.0})
        with mock.patch.object(net, "rpc", rpc):
            collect.watch_chain(m, max_chunks=1, head=123)
        self.assertEqual((store.checkpoint(con, "chain")["block"], mstore.checkpoint(m, "chain")["block"]), (99, 99))

    def test_coverage_F2(self):
        E = 9_000_000; tip = E + 3; ts = lambda b: BASE + int(1.5 * b)
        en = dict(fill_log(E, 7, wallet=W, ts=ts(E)), removed=True)      # the entry, but removed (abandoned branch)
        tr = transfer_log(E - 100, 0, K, W, 5000.0, ts=ts(E - 100))      # canonical funding, which the lagging node has not served

        def rpc(method, params, urls=None, **kw):
            if method == "eth_blockNumber":
                return hex(tip)
            if method == "eth_getBlockByNumber":
                n = int(params[0], 16); return None if n > tip else {"timestamp": hex(ts(n))}
            q = params[0]; a, b = int(q["fromBlock"], 16), int(q["toBlock"], 16)
            return copy.deepcopy([l for l in (en,) if a <= int(l["blockNumber"], 16) <= b and matches(l, q)])   # tr not served
        with self.assertRaises(enrich.NotReady):
            got = enrich.chain_inflows(W, ts(E) - asof.FRESH_S, ts(E), rpc=rpc, entry=(en["transactionHash"], 7, E))
            self.fail(f"no NotReady; returned {got}")


if __name__ == "__main__":
    unittest.main()
