"""Findings crash-F1, crash-F2 and crash-F5 of the independent counter-review of 15 November 2026 (GPT through the Codex
CLI), each reproduced by a reviewer that did not write the fix. Offline."""
import argparse, contextlib, errno, gc, io, json, os, sys, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from test_engine import FakeChain, db, log, W1, W2, TOK_YES      # noqa: E402
from phi_monitor import net                                       # noqa: E402
from phi_engine import feed, store                                # noqa: E402
from phi_engine import __main__ as cli                            # noqa: E402


def cnt(con, t):
    return con.execute(f"select count(*) from {t}").fetchone()[0]


class CounterReview(unittest.TestCase):
    def test_crash_F1_first_start_block_is_retried_after_a_crash_before_the_first_chunk_commits(self):
        con, _ = db(self)
        odd = log(W2, TOK_YES, 5000.0, 10000.0, 100, 1); odd["data"] = "0x" + "11" * 64
        logs = [log(W1, TOK_YES, 5000.0, 10000.0, 100, 0), odd, log(W1, TOK_YES, 5000.0, 10000.0, 101, 0)]
        # finalized = head - 3: first run sees tip 100, the restart sees tip 101
        rpc1 = FakeChain(logs, head=103)
        real = store.checkpoint
        def dies(con_, key, value=None):
            if key == "chain" and value is not None and value.get("block_ts") is not None:
                raise RuntimeError("killed")                 # after the rows and the quarantine, before the chunk commits
            return real(con_, key, value)
        with mock.patch.object(store, "checkpoint", dies):
            with self.assertRaises(RuntimeError):
                feed.watch(con, rpc=rpc1)
        # the chunk is rolled back; the boundary of the first start stays, written with the journal entry that names it
        self.assertEqual((cnt(con, "fills"), cnt(con, "quarantine"), real(con, "chain")["block"]), (0, 0, 99))
        self.assertEqual([json.loads(r[0]) for r in con.execute("select body from journal where kind='start'")], [{"first_block": 100}])
        feed.watch(con, rpc=FakeChain(logs, head=104))       # restart, the chain moved by one block
        blocks = sorted(r[0] for r in con.execute("select block from fills"))
        self.assertIn(100, blocks, f"block 100 (first block of the first start) was never read again: fills at {blocks}")
        self.assertEqual(cnt(con, "quarantine"), 1, "the undecodable log of block 100 was lost")

    def test_crash_F1_variant_a_source_error_on_the_very_first_read_skips_the_same_way(self):
        con, _ = db(self)
        logs = [log(W1, TOK_YES, 5000.0, 10000.0, 100, 0), log(W1, TOK_YES, 5000.0, 10000.0, 101, 0)]
        with self.assertRaises(net.SourceError):
            feed.watch(con, rpc=FakeChain(logs, head=103, fail_at=1))
        feed.watch(con, rpc=FakeChain(logs, head=104))
        self.assertIn(100, [r[0] for r in con.execute("select block from fills")], "block 100 skipped after a plain RPC error on the first pass")

    def test_crash_F2_a_full_disk_in_the_startup_reconciliation_does_not_stop_the_reader(self):
        con, path = db(self)
        body = {"id": "aaaaaaaaaaaaaaaa", "class": "C1_FRESH_FUNDED_BET", "t_alert": 1.0, "wallets": {"wallet": W1},
                "market": {"condition_id": "0xc0", "title": "t"}, "evidence": {"fills": []}}
        with con:
            con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", (body["id"], body["class"], 1, 1000.0, W1, "0xc0", 0, json.dumps(body, sort_keys=True)))
        con.close()
        watched = mock.Mock(side_effect=net.SourceError("stop here"))
        args = argparse.Namespace(db=path, minutes=None, once=True, interval=0.0)
        out = io.StringIO()
        with mock.patch.object(store, "append_alert_file", mock.Mock(side_effect=OSError(errno.ENOSPC, "No space left on device"))), \
             mock.patch.object(feed, "watch", watched), contextlib.redirect_stdout(out):
            try:
                cli.run(args); escaped = None
            except OSError as e:
                escaped = e
        self.assertIsNone(escaped, f"run died at startup before its loop: {escaped!r}")
        self.assertTrue(watched.called, "feed.watch was never reached")

    def test_crash_F5_once_ends_with_code_1_after_a_pass_that_failed(self):
        """A source error is printed and moves nothing (it is not journaled: the next pass resumes); any other error is
        journaled as pass_error. Under --once both end the command with code 1, and a pass that worked with 0."""
        _, path = db(self)
        args = argparse.Namespace(db=path, minutes=None, once=True, interval=0.0)
        def once(watch):
            out = io.StringIO()
            with mock.patch.object(feed, "watch", watch), contextlib.redirect_stdout(out):
                rc = cli.run(args)
            gc.collect()                                     # the lock of the database goes with the frame of run
            con = store.connect(path); kinds = [r[0] for r in con.execute("select kind from journal")]; con.close()
            return rc, out.getvalue(), kinds
        def down(con):
            raise net.SourceError("finalized block not served")
        def bug(con):
            raise KeyError("a bug of ours")
        rc, text, kinds = once(down)
        self.assertEqual((rc, "source error" in text, kinds), (1, True, []))
        rc, text, kinds = once(bug)
        self.assertEqual((rc, "error: KeyError" in text, kinds), (1, True, ["pass_error"]))
        quiet = lambda con: {"fills": 0, "stored": 0, "big_buys": 0, "unknown": 0, "from": 1, "to": 0, "behind": 0}
        with mock.patch.object(feed, "sentinel", lambda con: {}):
            rc, text, kinds = once(quiet)
        self.assertEqual(rc, 0, text)


if __name__ == "__main__":
    unittest.main()
