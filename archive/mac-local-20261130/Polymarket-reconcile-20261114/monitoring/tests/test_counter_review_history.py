"""Findings crash-F6 and crash-F7 of the independent counter-review of 15 November 2026 (GPT through the Codex CLI),
each reproduced by a reviewer that did not write the fix. Offline.
Counter-review tests (offline). One test per finding id."""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import test_engine_faults as lib
from phi_engine import asof, enrich, feed, store
A, SEED = lib.A, lib.SEED


class CounterReview(lib.Case):
    one_pass = lib.D2LaggingNodes.one_pass
    tx = staticmethod(lambda sim, block: next(f["tx"] for f in sim.fills if f["block"] == block and f["wallet"] == A))   # the data API names it

    def lagging(self):
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim); db = self.path()
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.buy(A, 1201, 9000.0, 0.10, shown=False); sim.fill(1202, SEED, 1500.0, side=1)
        sim.head = 1205; return sim, con, db, [sim.ts(1205) + 5]

    def test_crash_F6_lagging_history_misses_a_stored_purchase_one_block_later(self):
        """Entry at block 1200 shown by the history; a second BUY (9,000 USD) stored at block 1201 (T+2 s) is not shown yet.
        Claim: evaluation requires every later stored purchase in the history -> NotReady, and once the history catches up
        the heavy class fires."""
        sim, con, db, t = self.lagging()
        self.one_pass(con, db, lambda: t[0])
        self.assertEqual(con.execute("select count(*) from fills where wallet=? and block=1201", (A,)).fetchone()[0], 1)
        note = con.execute("select note from entries where wallet=?", (A,)).fetchone()[0]
        nviews = con.execute("select count(*) from views where wallet=?", (A,)).fetchone()[0]
        self.assertEqual(nviews, 0, f"entry evaluated although the history misses the stored purchase (note={note!r})")
        self.assertIn("does not show", note or "")

    def test_crash_F6b_alert_is_not_lost_after_history_catches_up(self):
        sim, con, db, t = self.lagging()
        self.one_pass(con, db, lambda: t[0])
        sim.history[A].append(sim.row(A, "TRADE", sim.ts(1201), 9000.0, 0.10, tx=self.tx(sim, 1201)))
        for _ in range(12):
            t[0] += 700; self.one_pass(con, db, lambda: t[0])
        self.assertIn("C7_HEAVY_NEWCOMER", {r[0] for r in con.execute("select cls from alerts")})

    def test_control_F6_history_shows_the_purchase_from_the_start(self):
        sim, con, db, t = self.lagging()
        sim.history[A].append(sim.row(A, "TRADE", sim.ts(1201), 9000.0, 0.10, tx=self.tx(sim, 1201)))
        for _ in range(3):
            self.one_pass(con, db, lambda: t[0]); t[0] += 700
        self.assertIn("C7_HEAVY_NEWCOMER", {r[0] for r in con.execute("select cls from alerts")})

    def test_crash_F6c_history_with_only_a_later_purchase_and_no_entry(self):
        """History shows the BUY at T+2 but not the entry itself: must be NotReady, no evaluation."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim); db = self.path(); t = [sim.ts(1000)]
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05), (1, 9000.0, 0.10)))
        sim.history[A] = [r for r in sim.history[A] if r["timestamp"] != sim.ts(1200)]
        sim.fill(1202, SEED, 1500.0, side=1); sim.head = 1205; t[0] = sim.ts(1205) + 5
        self.one_pass(con, db, lambda: t[0])
        self.assertEqual(con.execute("select count(*) from views where wallet=?", (A,)).fetchone()[0], 0,
                         con.execute("select state, note from entries where wallet=?", (A,)).fetchone()[:])

    def test_control_F7_a_fill_after_the_window_closes_the_entry(self):
        sim = self.wire(lib.Sim(1000)); sim.catalogue()
        T = sim.base + 2 * 1200; W = asof.WATCH_S
        sim.ts = lambda b: sim.base + 2 * b if b < 1210 else T + W - 1 + 2 * (b - 1210)
        con = self.start(sim); db = self.path(); t = [sim.ts(1210) + 5]
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.fill(1210, SEED, 1500.0, side=1); sim.fill(1211, SEED, 1500.0, side=1)
        sim.head = 1213; self.one_pass(con, db, lambda: t[0])
        sim.head = 1214; t[0] = sim.ts(1211) + 700
        for _ in range(3):
            t[0] += 700; self.one_pass(con, db, lambda: t[0])
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "done")

    def test_crash_F7_entry_closes_after_a_proven_empty_block_beyond_the_window(self):
        sim = self.wire(lib.Sim(1000)); sim.catalogue()
        T = sim.base + 2 * 1200; W = asof.WATCH_S
        sim.ts = lambda b: sim.base + 2 * b if b < 1210 else T + W - 1 + 2 * (b - 1210)
        con = self.start(sim); db = self.path(); t = [sim.ts(1210) + 5]
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.fill(1210, SEED, 1500.0, side=1)
        sim.head = 1213
        self.one_pass(con, db, lambda: t[0])
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "watching")
        self.assertEqual(store.checkpoint(con, "chain")["block_ts"], T + W - 1)
        sim.head = 1214; t[0] = sim.ts(1211) + 700
        self.assertGreater(sim.ts(1211), T + W)
        self.one_pass(con, db, lambda: t[0])
        cp = store.checkpoint(con, "chain")
        self.assertEqual(cp["block"], 1211)
        for _ in range(3):
            t[0] += 700; self.one_pass(con, db, lambda: t[0])
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "done", f"checkpoint={cp}")


if __name__ == "__main__":
    unittest.main()
