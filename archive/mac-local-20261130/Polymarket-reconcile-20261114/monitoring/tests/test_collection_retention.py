"""Collection conservation, independently reconciled with the simulated source."""
import hashlib
import json
import sqlite3
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from test_engine import db, log, FakeChain, gamma, W1, W2, TOK_YES
from phi_engine import feed, store
from phi_engine import __main__ as cli
from phi_monitor import net


class Collection(unittest.TestCase):
    def world(self, logs):
        con, path = db(self)
        with con:
            store.checkpoint(con, "chain", {"block": 10, "t": 0})
        rpc = FakeChain(logs, head=max(int(l["blockNumber"], 16) for l in logs) + 3)
        return con, path, rpc

    def test_small_fills_survive_chunks_restart_and_late_catalogue(self):
        logs = [log(W1, TOK_YES, 50., 100., 11, 0),
                log(W1, TOK_YES, 2000., 4000., 12, 0),
                log(W1, TOK_YES, 60., 120., 12, 1),
                log(W1, TOK_YES, 70., 140., 55, 0),
                log(W2, TOK_YES, 80., 160., 56, 0)]
        con, path, rpc = self.world(logs)
        feed.watch(con, rpc=rpc)
        _, last, _ = feed.open_entries(con, get_json=gamma(known=False), now=lambda: 1000.)
        con.close()
        con = store.connect(path); self.addCleanup(con.close)
        with con:
            con.execute("update tokens set checked=0")
        feed.open_entries(con, last, get_json=gamma(), now=lambda: 2000.)
        wanted = {(l["transactionHash"], int(l["logIndex"], 16)) for l in logs[1:4]}
        self.assertEqual({tuple(r) for r in con.execute("select tx, log_index from fills")}, wanted)
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], len(logs))
        self.assertEqual(con.execute("select count(*) from pending_fills").fetchone()[0], 0)

    def test_duplicate_rpc_rows_and_range_replays_count_each_log_once(self):
        logs = [log(W1, TOK_YES, 2000., 4000., 11, 0), log(W1, TOK_YES, 60., 120., 11, 1)]
        logs[1]["transactionHash"] = logs[0]["transactionHash"]
        con, _, rpc = self.world(logs * 2)
        for _ in range(3):
            with con:
                store.checkpoint(con, "chain", {"block": 10, "t": 0})
            feed.watch(con, rpc=rpc)
            feed.open_entries(con, get_json=gamma())
        self.assertEqual(tuple(con.execute("select sum(fills), sum(cash) from coverage").fetchone()), (2, 2060.))
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 2)
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], 2)
        self.assertEqual(store.audit_collection(con)["errors"], [])

    def test_unknown_and_malformed_events_remain_traceable(self):
        unknown = log(W1, TOK_YES, 60., 120., 11, 0, exchange="0x" + "ee" * 20)
        bad = dict(log(W2, TOK_YES, 50., 100., 11, 1), data="0xbroken")
        con, _, rpc = self.world([unknown, bad])
        feed.watch(con, rpc=rpc)
        row = con.execute("select raw, raw_sha256, decision from collected_fills").fetchone()
        self.assertEqual(json.loads(row["raw"]), unknown)
        self.assertEqual(hashlib.sha256(row["raw"].encode()).hexdigest(), row["raw_sha256"])
        self.assertEqual(row["decision"], "unknown_exchange")
        self.assertEqual(json.loads(con.execute("select raw from quarantine").fetchone()[0]), bad)
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 0)
        self.assertEqual(store.audit_collection(con)["errors"], [])

    def test_crash_rolls_back_capture_counts_and_checkpoint_together(self):
        con, _, rpc = self.world([log(W1, TOK_YES, 2000., 4000., 11, 0)])
        con.execute("create trigger fail_capture before insert on collected_fills begin select raise(abort, 'crash'); end")
        con.commit()
        with self.assertRaises(sqlite3.DatabaseError):
            feed.watch(con, rpc=rpc)
        self.assertEqual(store.checkpoint(con, "chain")["block"], 10)
        for table in ("collected_fills", "fills", "coverage"):
            self.assertEqual(con.execute("select count(*) from " + table).fetchone()[0], 0)
        con.execute("drop trigger fail_capture"); con.commit()
        feed.watch(con, rpc=rpc)
        self.assertEqual(store.audit_collection(con)["errors"], [])

    def test_conflicting_event_cannot_silently_replace_a_collected_fill(self):
        first = log(W1, TOK_YES, 2000., 4000., 11, 0)
        con, _, rpc = self.world([first])
        feed.watch(con, rpc=rpc)
        rpc.logs = [dict(first, data=log(W1, TOK_YES, 3000., 6000., 11, 0)["data"])]
        with con:
            store.checkpoint(con, "chain", {"block": 10, "t": 0})
        with self.assertRaises(net.SourceError):
            feed.watch(con, rpc=rpc)
        self.assertEqual(store.checkpoint(con, "chain")["block"], 10)
        self.assertEqual(con.execute("select cash from fills").fetchone()[0], 2000.)

    def test_promotion_failure_leaves_entry_and_pending_queue_retryable(self):
        logs = [log(W1, TOK_YES, 2000., 4000., 11, 0), log(W1, TOK_YES, 60., 120., 12, 0)]
        con, _, rpc = self.world(logs)
        feed.watch(con, rpc=rpc)
        _, last, _ = feed.open_entries(con, get_json=gamma(known=False), now=lambda: 1000.)
        with con:
            con.execute("update tokens set checked=0")
            con.execute("create trigger fail_context before insert on fills when new.cash<1000 begin select raise(abort, 'crash'); end")
        with self.assertRaises(sqlite3.DatabaseError):
            feed.open_entries(con, last, get_json=gamma(), now=lambda: 2000.)
        self.assertEqual(con.execute("select count(*) from entries").fetchone()[0], 0)
        self.assertEqual(con.execute("select count(*) from pending_fills").fetchone()[0], 1)
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], 2)
        with con:
            con.execute("drop trigger fail_context")
        feed.open_entries(con, last, get_json=gamma(), now=lambda: 2000.)
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 2)
        self.assertEqual(store.audit_collection(con)["errors"], [])

    def test_legacy_baseline_is_preserved_and_not_claimed_as_reconstructed(self):
        con, _, rpc = self.world([log(W1, TOK_YES, 60., 120., 11, 0)])
        with con:
            con.execute("insert into coverage values(?,?,?,?,?)", (0, "legacy", 7, 2, 3210.))
        feed.watch(con, rpc=rpc)
        audit = store.audit_collection(con)
        self.assertEqual(audit["origin"]["block"], 10)
        self.assertEqual(audit["origin"]["coverage"], [[0, "legacy", 7, 2, 3210.]])
        self.assertEqual(audit["captured"], 1)
        self.assertEqual(audit["errors"], [])
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0], 8)

    def test_audit_detects_raw_tampering_and_a_missing_selected_small_fill(self):
        con, _, rpc = self.world([log(W1, TOK_YES, 2000., 4000., 11, 0), log(W1, TOK_YES, 60., 120., 12, 0)])
        feed.watch(con, rpc=rpc); feed.open_entries(con, get_json=gamma())
        with con:
            con.execute("delete from fills where cash=60")
            con.execute("update collected_fills set raw='{}' where block=11")
        errors = store.audit_collection(con)["errors"]
        self.assertTrue(any("raw hash mismatch" in e for e in errors))
        self.assertTrue(any("selection receipt mismatch" in e for e in errors))

    def test_transaction_hash_case_does_not_create_another_event(self):
        first = log(W1, TOK_YES, 60., 120., 11, 0)
        first["transactionHash"] = "0x" + "ab" * 32
        con, _, rpc = self.world([first, dict(first, transactionHash=first["transactionHash"].upper())])
        feed.watch(con, rpc=rpc)
        rpc.logs = [dict(first, transactionHash=first["transactionHash"].upper())]
        with con:
            store.checkpoint(con, "chain", {"block": 10, "t": 0})
        feed.watch(con, rpc=rpc)
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], 1)
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0], 1)
        self.assertEqual(con.execute("select tx from collected_fills").fetchone()[0], first["transactionHash"])

    def test_audit_reports_legacy_case_duplicates_without_removing_them(self):
        first = log(W1, TOK_YES, 2000., 4000., 11, 0)
        first["transactionHash"] = "0x" + "ab" * 32
        con, _, rpc = self.world([first]); feed.watch(con, rpc=rpc)
        with con:
            con.execute("insert into fills select upper(tx),log_index,block,ts,exchange,wallet,counterparty,token_id,side,shares,cash,fee,price,seen from fills")
        self.assertTrue(any("duplicate selected event" in e for e in store.audit_collection(con)["errors"]))
        self.assertEqual(con.execute("select count(*) from fills").fetchone()[0], 2)

    def test_audit_cli_is_read_only_and_does_not_create_an_absent_database(self):
        con, path, rpc = self.world([log(W1, TOK_YES, 60., 120., 11, 0)])
        feed.watch(con, rpc=rpc); con.close()
        before = Path(path).read_bytes()
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(cli.main(["audit-collection", "--db", path]), 0)
        self.assertEqual(json.loads(output.getvalue())["captured"], 1)
        self.assertEqual(Path(path).read_bytes(), before)
        missing = path + ".missing"
        with redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["audit-collection", "--db", missing]), 2)
        self.assertFalse(Path(missing).exists())


if __name__ == "__main__":
    unittest.main()
