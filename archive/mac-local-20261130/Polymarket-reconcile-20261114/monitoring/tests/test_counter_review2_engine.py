"""Findings of the second independent counter-review of 15 November 2026 (GPT through the Codex CLI), which attacked the
corrections of the first: each scenario was first reproduced by a reviewer that did not write the fix (agents4/, the test
failed on the corrected code before this change). Offline. Phi_engine: the queue of fills put aside (e2-R2-001,
e2-R2-002), a history cut at its oldest second (e2-R2-003, m2-R2-004), two torn lines in a row (e2-R2-004, m2-R2-006),
the time of proven empty blocks that was not served (e2-R2-005, m2-R2-005)."""
import json, os, sys, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import test_engine_faults as lib                                     # noqa: E402  (its classes are not imported here: they would run twice)
from test_engine import db, gamma, W1, W2, TOK_YES, T0               # noqa: E402
from phi_engine import asof, feed, store                             # noqa: E402
from phi_monitor import net                                          # noqa: E402

A = lib.A
now = lambda: 1000.0


def fill(con, wallet, token, cash, price, ts, n):
    """A stored fill of rowid, block and log index n (the shape of test_engine.Entries.fill)."""
    con.execute("insert into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (f"0xt{n}", n, n, ts, "0xe111180000d2663c0091e4f400237545b87b996b", wallet, "0x0",
                                                                     token, "BUY", cash / price, cash, 0.0, price, ts + 5.0)); con.commit()


def count(con, table):
    return con.execute(f"select count(*) from {table}").fetchone()[0]


def only(token):
    """The catalogue knows this token only."""
    ok = gamma()
    return lambda url: ok(url) if f"={token}" in url or "/events/" in url else []


class Pending(unittest.TestCase):
    def test_rotation_does_not_let_a_newer_pending_purchase_open_the_entry(self):
        con, _ = db(self)
        for n in range(1, 4):
            fill(con, W1, TOK_YES, 1500.0, 0.2, T0 + n, n)
        _, last, _ = feed.open_entries(con, 0, get_json=gamma(known=False), now=now)
        with con:
            con.execute("update tokens set checked=0")
            store.checkpoint(con, "pending_fills", {"rowid": 1})
        feed.open_entries(con, last, get_json=gamma(), limit=2, now=now)
        self.assertEqual(count(con, "entries"), 0)
        self.assertEqual(store.checkpoint(con, "pending_fills"), {"rowid": 3})
        for _ in range(3):
            feed.open_entries(con, last, get_json=gamma(), limit=2, now=now)
        self.assertEqual([tuple(r) for r in con.execute("select t, block from entries")], [(T0 + 1, 1)])
        self.assertEqual(count(con, "pending_fills"), 0)

    def test_e2_R2_001_a_fill_put_aside_survives_a_crash_between_leaving_the_queue_and_opening_its_entry(self):
        con, _ = db(self)
        fill(con, W1, TOK_YES, 1500.0, 0.2, T0 + 17, 17)
        feed.open_entries(con, 0, get_json=gamma(known=False), now=now)                     # fill 17 put aside
        self.assertEqual(count(con, "pending_fills"), 1)
        con.execute("update tokens set checked=0"); con.commit()                            # the catalogue knows the market now
        con.execute("create trigger kill before insert on entries begin select raise(abort, 'killed'); end"); con.commit()
        with self.assertRaises(Exception):                                                  # the process dies as the entry is written
            feed.open_entries(con, 400, get_json=gamma(), now=now)
        con.execute("drop trigger kill"); con.commit()
        self.assertEqual(count(con, "pending_fills"), 1, "the fill left the queue without its entry")
        for _ in range(3):                                                                  # restart: the entries checkpoint is past it
            feed.open_entries(con, 400, get_json=gamma(), now=now)
        self.assertEqual((count(con, "entries"), count(con, "pending_fills")), (1, 0))

    def test_e2_R2_002_the_earlier_purchase_opens_the_entry_when_more_than_a_pass_of_fills_waits(self):
        con, _ = db(self)
        for n in range(1, 801):                                                             # 800 large buys on tokens the catalogue does not know
            fill(con, W1 if n in (1, 401) else W2, TOK_YES if n in (1, 401) else str(5000000 + n), 1500.0, 0.2, T0 + n, n)
        unknown = gamma(known=False)
        _, last, _ = feed.open_entries(con, 0, get_json=unknown, now=now)
        _, last, _ = feed.open_entries(con, last, get_json=unknown, now=now)
        self.assertEqual((last, count(con, "pending_fills")), (800, 800))
        con.execute("update tokens set checked=0 where token_id=?", (TOK_YES,)); con.commit()  # that market is known now
        for _ in range(2):
            feed.open_entries(con, last, get_json=only(TOK_YES), now=now)
        self.assertEqual([tuple(x) for x in con.execute("select t, block from entries")], [(T0 + 1, 1)])

    def test_a_new_fill_waits_behind_an_older_purchase_of_the_same_side_still_in_the_queue(self):
        # the queue is read `limit` fills a pass: an older purchase beyond it must still open the entry, not a newer fill
        con, _ = db(self)
        fill(con, W2, "5000001", 1500.0, 0.2, T0 + 1, 1); fill(con, W2, "5000002", 1500.0, 0.2, T0 + 2, 2)
        fill(con, W1, TOK_YES, 1500.0, 0.2, T0 + 3, 3)
        _, last, _ = feed.open_entries(con, 0, get_json=gamma(known=False), now=now)        # all three put aside
        con.execute("update tokens set checked=0"); con.commit()
        fill(con, W1, TOK_YES, 2500.0, 0.3, T0 + 10, 10)
        _, last, c = feed.open_entries(con, last, get_json=only(TOK_YES), limit=2, now=now)  # the queue gives 1 and 2; 10 is new
        self.assertEqual((count(con, "entries"), c["behind_older"]), (0, 1))
        for _ in range(2):
            _, last, _ = feed.open_entries(con, last, get_json=only(TOK_YES), limit=2, now=now)
        self.assertEqual([tuple(x) for x in con.execute("select t, block from entries")], [(T0 + 3, 3)])
        self.assertEqual(count(con, "pending_fills"), 2)                                    # 1 and 2: the catalogue still does not know them


class Torn(unittest.TestCase):
    def file(self):
        con, path = db(self)
        store.append_alert_file(path, {"id": "A", "v": 1})
        p = path + ".alerts.jsonl"
        with open(p, "ab") as f:                                                            # two interrupted appends in a row
            f.write(b'{"id": "X", "previ\n{"id": "Y", "prev')
        store.append_alert_file(path, {"id": "B", "v": 2})                                  # closes the second and goes over both
        self.assertEqual(store.verify_alert_file(path), (4, None))
        return path, p

    def test_e2_R2_004_m2_R2_006_a_change_to_the_first_of_two_torn_lines_is_seen(self):
        path, p = self.file()
        lines = Path(p).read_bytes().split(b"\n")
        lines[1] = b'{"id": "X", "TAMPERED'                                                 # still not valid JSON
        Path(p).write_bytes(b"\n".join(lines))
        self.assertEqual(store.verify_alert_file(path), (4, 3))

    def test_removing_a_torn_line_is_seen(self):
        path, p = self.file()
        lines = Path(p).read_bytes().split(b"\n")
        Path(p).write_bytes(b"\n".join(lines[:1] + lines[2:]))
        self.assertEqual(store.verify_alert_file(path), (3, 2))

    def test_a_file_without_torn_lines_keeps_the_chain_of_one_line(self):
        con, path = db(self)
        for i in range(3):
            store.append_alert_file(path, {"id": str(i)})
        lines = Path(path + ".alerts.jsonl").read_bytes().split(b"\n")[:-1]
        self.assertEqual([json.loads(l)["previous_line_sha256"] for l in lines], ["0" * 64] + [lib.sha(l) for l in lines[:-1]])


class History(lib.Case):
    def capped(self, sim, rows_desc, more=True):
        """The data API answers these rows, newest first, with has_more=true: the newest 1,000 of a longer history."""
        for b, logs in sim.blocks.items():                                                  # every transaction of the chain has its receipt
            for l in logs:
                sim.receipts.setdefault(l["transactionHash"], {"blockNumber": hex(b), "logs": [l]})
        sim.get["/v2/activity"] = lambda url: {"data": rows_desc, "pagination": {"has_more": more}}

    def state(self, con):
        return (count(con, "views"), tuple(con.execute("select state, note from entries where wallet=?", (A,)).fetchone()))

    def world(self, b_block):
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim)
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),))                                        # purchase a, the entry
        sim.buy(A, b_block, 9000.0, 0.10, shown=False)                                      # purchase b, another transaction
        sim.head = 1205
        tx = lambda cash: next(f["tx"] for f in sim.fills if f["wallet"] == A and f["cash"] == cash)
        return sim, con, tx(2000.0), tx(9000.0)

    def test_e2_R2_003_a_purchase_in_the_oldest_second_of_a_capped_history_is_waited_for(self):
        sim, con, a, b = self.world(1200)                                                   # b in the same block as the entry
        t = [sim.ts(1205) + 5]
        self.capped(sim, [sim.row(A, "TRADE", sim.ts(1200), 2000.0, 0.05, tx=a)])           # oldest second 1200: shows a, not b
        self.one_pass(con, self.path(), lambda: t[0])
        self.assertEqual(self.state(con), (0, ("new", "the wallet's history does not show its latest purchase yet")))
        self.capped(sim, [sim.row(A, "TRADE", sim.ts(1200), 9000.0, 0.10, tx=b), sim.row(A, "TRADE", sim.ts(1200), 2000.0, 0.05, tx=a)])
        for _ in range(2):                                                                  # the history shows both now
            t[0] += 700; self.one_pass(con, self.path(), lambda: t[0])
        self.assertEqual(self.state(con)[0], 1, "never evaluated once the history showed both purchases")

    def test_m2_R2_004_an_entry_in_the_oldest_second_of_a_capped_history_is_waited_for(self):
        sim, con, a, b = self.world(1201)
        t = [sim.ts(1205) + 5]
        unrelated = sim.row(A, "DEPOSIT", sim.ts(1200), 5.0, tx="0x" + "99" * 32)           # another row in the entry's second
        self.capped(sim, [sim.row(A, "TRADE", sim.ts(1201), 9000.0, 0.10, tx=b), unrelated])
        self.one_pass(con, self.path(), lambda: t[0])
        self.assertEqual(self.state(con), (0, ("new", "the wallet's history does not show the entry yet")))

    def test_control_003_the_same_history_not_capped_is_waited_for(self):
        sim, con, a, b = self.world(1200)
        self.capped(sim, [sim.row(A, "TRADE", sim.ts(1200), 2000.0, 0.05, tx=a)], more=False)
        self.one_pass(con, self.path(), lambda: sim.ts(1205) + 5)
        self.assertEqual(self.state(con)[0], 0)

    def test_control_004_the_same_history_not_capped_is_waited_for(self):
        sim, con, a, b = self.world(1201)
        self.capped(sim, [sim.row(A, "TRADE", sim.ts(1201), 9000.0, 0.10, tx=b), sim.row(A, "DEPOSIT", sim.ts(1200), 5.0, tx="0x" + "99" * 32)], more=False)
        self.one_pass(con, self.path(), lambda: sim.ts(1205) + 5)
        self.assertEqual(self.state(con)[0], 0)


class BlockTime(lib.Case):
    def world(self):
        """crash-F7's world: an entry at block 1200, its 24 hours end between blocks 1210 and 1211, and no fill after 1210."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue()
        T = sim.base + 2 * 1200; W = asof.WATCH_S
        sim.ts = lambda b: sim.base + 2 * b if b < 1210 else T + W - 1 + 2 * (b - 1210)
        con = self.start(sim); t = [sim.ts(1210) + 5]
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.fill(1210, lib.SEED, 1500.0, side=1)
        sim.head = 1213; self.one_pass(con, self.path(), lambda: t[0])
        self.assertEqual(store.checkpoint(con, "chain")["block_ts"], T + W - 1)
        real, failed = feed._block_ts, []
        def flaky(block, rpc, times):                                                      # the time of block 1211 fails once
            if block == 1211 and not failed:
                failed.append(block); raise net.SourceError("block 1211 not served")
            return real(block, rpc, times)
        feed._block_ts = flaky; self.addCleanup(setattr, feed, "_block_ts", real)
        sim.head = 1214; t[0] = sim.ts(1211) + 700; self.one_pass(con, self.path(), lambda: t[0])
        self.assertEqual(failed, [1211], "the failing request was not made: scenario not reached")
        return sim, con, t, T + W

    def test_e2_R2_005_m2_R2_005_blocks_whose_time_was_not_served_are_read_again_at_the_same_tip(self):
        sim, con, t, end = self.world()
        self.assertEqual(store.checkpoint(con, "chain")["block"], 1210, "blocks kept without their time")
        for _ in range(2):                                                                  # the finalized tip does not move
            t[0] += 700; self.one_pass(con, self.path(), lambda: t[0])
        cp = store.checkpoint(con, "chain")
        self.assertEqual(cp["block"], 1211); self.assertGreater(cp["block_ts"], end)
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "done")

    def test_bound_the_next_finalized_blocks_close_the_entry_too(self):
        sim, con, t, end = self.world()
        sim.head = 1230
        for _ in range(2):
            t[0] += 700; self.one_pass(con, self.path(), lambda: t[0])
        self.assertGreater(store.checkpoint(con, "chain")["block_ts"], end)
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "done")


if __name__ == "__main__":
    unittest.main()
