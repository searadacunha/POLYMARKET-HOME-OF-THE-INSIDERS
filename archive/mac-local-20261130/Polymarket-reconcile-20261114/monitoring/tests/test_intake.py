"""Receipt-boundary failures: expected results come from the supplied RPC payloads."""
import json
import sqlite3
import unittest

from test_engine import db, log, FakeChain, W1, TOK_YES
from phi_engine import feed, intake, store
from phi_monitor import net


class Intake(unittest.TestCase):
    def world(self):
        con, path = db(self)
        with con:
            store.checkpoint(con, "chain", {"block": 10, "t": 0})
        return con, path

    def received(self, con):
        return [json.loads(r[0]) for r in con.execute("select raw from received_logs order by id")]

    def test_timestamp_failure_retains_received_log_across_restart(self):
        con, path = self.world()
        event = log(W1, TOK_YES, 60., 120., 11, 0)
        del event["blockTimestamp"]
        source = FakeChain([event], head=14)

        def rpc(method, params):
            if method == "eth_getBlockByNumber" and params[0] != "finalized":
                raise net.SourceError("timestamp unavailable")
            return source(method, params)

        with self.assertRaises(net.SourceError):
            feed.watch(con, rpc=rpc)
        con.close(); con = store.connect(path); self.addCleanup(con.close)
        self.assertEqual(self.received(con), [event])
        self.assertEqual(store.checkpoint(con, "chain")["block"], 10)
        self.assertEqual(store.audit_collection(con)["intake"]["pending_watch"], 1)
        feed.watch(con, rpc=source)
        self.assertEqual(self.received(con), [event])
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0], 1)
        self.assertEqual(store.audit_collection(con)["intake"]["pending_watch"], 0)

    def test_conflicting_batch_keeps_both_raw_variants_after_rollback(self):
        con, path = self.world()
        a = log(W1, TOK_YES, 2000., 4000., 11, 0)
        b = dict(a, data=log(W1, TOK_YES, 3000., 6000., 11, 0)["data"])
        with self.assertRaises(net.SourceError):
            feed.watch(con, rpc=FakeChain([a, b], head=14))
        con.close(); con = store.connect(path); self.addCleanup(con.close)
        self.assertCountEqual(self.received(con), [a, b])
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], 0)
        self.assertEqual(store.checkpoint(con, "chain")["block"], 10)

    def test_repeated_response_preserves_occurrences_but_not_duplicate_events(self):
        con, _ = self.world()
        a = log(W1, TOK_YES, 60., 120., 11, 0)
        for _ in range(2):
            with con:
                store.checkpoint(con, "chain", {"block": 10, "t": 0})
            feed.watch(con, rpc=FakeChain([a, a], head=14))
        self.assertEqual(self.received(con), [a])
        self.assertEqual(con.execute("select count(*) from read_logs").fetchone()[0], 4)
        self.assertEqual(con.execute("select sum(fills) from coverage").fetchone()[0], 1)
        self.assertEqual(store.audit_collection(con)["errors"], [])

    def test_removed_and_unproven_payloads_are_not_lost_by_chain_filter(self):
        con, _ = self.world()
        removed = dict(log(W1, TOK_YES, 60., 120., 11, 0), removed=True)
        feed.watch(con, rpc=FakeChain([removed], head=14, by_hash=-1))
        self.assertEqual(self.received(con), [removed])
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], 0)
        self.assertFalse(store.audit_collection(con)["complete"])

    def test_sentinel_keeps_payloads_without_claiming_them_processed_by_watch(self):
        con, _ = self.world()
        event = log(W1, TOK_YES, 60., 120., 11, 0, exchange="0x" + "ee" * 20)
        feed.sentinel(con, rpc=FakeChain([event], head=14))
        self.assertEqual(self.received(con), [event])
        audit = store.audit_collection(con)["intake"]
        self.assertEqual(audit["diagnostic_only"], 1)
        self.assertEqual(audit["pending_watch"], 0)

    def test_disk_error_stops_before_processing_or_checkpoint(self):
        con, _ = self.world()
        con.execute("create trigger disk_full before insert on received_logs begin select raise(abort, 'disk full'); end")
        con.commit()
        with self.assertRaises(sqlite3.DatabaseError):
            feed.watch(con, rpc=FakeChain([log(W1, TOK_YES, 60., 120., 11, 0)], head=14))
        self.assertEqual(store.checkpoint(con, "chain")["block"], 10)
        self.assertEqual(con.execute("select count(*) from collected_fills").fetchone()[0], 0)
        self.assertEqual(con.execute("select count(*) from read_logs").fetchone()[0], 0)

    def test_audit_detects_deleted_receipt_and_altered_payload(self):
        con, _ = self.world()
        feed.watch(con, rpc=FakeChain([log(W1, TOK_YES, 60., 120., 11, 0)], head=14))
        with con:
            con.execute("update received_logs set raw='{}'")
            con.execute("delete from source_reads where method='eth_getLogs'")
        errors = store.audit_collection(con)["errors"]
        self.assertTrue(any("received raw hash" in e for e in errors))
        self.assertTrue(any("receipt totals" in e for e in errors))

    def test_migration_is_additive_repeatable_and_preserves_legacy_rows(self):
        con, path = db(self)
        # Historical tables and rows survive adding the receipt schema. A
        # migration must never manufacture pre-installation raw observations.
        with con:
            for name in ("source_reads", "received_logs", "read_logs"):
                con.execute("drop table " + name)
            store.checkpoint(con, "chain", {"block": 10, "t": 123.})
            con.execute("insert into coverage values(0,'legacy',7,2,3210)")
            store.journal(con, "legacy", {"unmodified": True}, now=123.)
        tables = [r[0] for r in con.execute("select name from sqlite_master where type='table' and name!='sqlite_sequence'")]
        before = {t: [tuple(r) for r in con.execute('select * from "' + t + '"')] for t in tables}
        con.close()
        for _ in range(2):
            con = store.connect(path)
            after = {t: [tuple(r) for r in con.execute('select * from "' + t + '"')] for t in tables}
            self.assertEqual(after, before)
            self.assertEqual(self.received(con), [])
            self.assertEqual(con.execute("pragma synchronous").fetchone()[0], 2)
            self.assertEqual(store.verify_journal(con), (1, None))
            con.close()

    def test_non_list_response_is_retained_and_fails_the_audit(self):
        con, _ = self.world()
        response = {"unexpected": ["provider payload"]}
        wrapped = intake.observe(con, lambda method, params: response, "watch")
        self.assertEqual(wrapped("eth_getLogs", [{}]), response)
        self.assertEqual(json.loads(con.execute("select response from source_reads").fetchone()[0]), response)
        self.assertTrue(any("non-list log response" in e for e in store.audit_collection(con)["errors"]))


if __name__ == "__main__":
    unittest.main()
