"""Findings monitor-F1 of the independent counter-review of 15 November 2026 (GPT through the Codex CLI),
each reproduced by a reviewer that did not write the fix. Offline.
Counter-review: monitor-F1. Offline. The Nobel evening fixture without the initiator's baseline and funding; the baseline
and the transfer collection succeed, only the added chain.head() request fails once."""
import json, os, sys, tempfile, unittest

ROOT = os.environ.get("PHI_MONITORING") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from phi_monitor import chain, collect, detect, net, store   # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "nobel_machado_20251009.json")
ACCOUNT = "0xa430506774f9efaf39903ee7e0db1351f66891ca"
T_FIRST, T_ALERT = 1760049777, 1760050815


class F1(unittest.TestCase):
    def world(self, head_fails):
        with open(FIX) as f_:
            fx = json.load(f_)
        con = store.connect(os.path.join(tempfile.mkdtemp(), "t.sqlite")); self.addCleanup(con.close)
        with con:
            store.put_market(con, dict(fx["market"], tags=json.loads(fx["market"]["tags"])))
            con.executemany("insert into prices values(?,?,?)", [(fx["market"]["yes_token"], t, p) for t, p in fx["prices"]])
            store.add_fills(con, fx["fills"], "api")
            con.execute("insert into candidates values(?,?,?,?,?)", (fx["market"]["condition_id"], "YES", T_FIRST, "pending", ""))
        base = json.loads(fx["baselines"][0]["body"]); pay = fx["funding"]
        saved = [(o, n, getattr(o, n)) for o, n in ((net, "get_json"), (net, "fetch"), (collect, "fetch_prices"), (collect, "fetch_tape"),
                                                    (chain, "block_at"), (chain, "transfers_to"), (chain, "account_kind"), (chain, "head"),
                                                    (chain, "block_ts"))]
        self.addCleanup(lambda: [setattr(o, n, v) for o, n, v in saved])
        def get_json(url, **kw):
            if ACCOUNT in url and "sort_direction=ASC" in url: return {"data": [{"timestamp": base["first_activity"], "type": "DEPOSIT"}]}
            if ACCOUNT in url: return {"data": [{"timestamp": base["first_activity"], "type": "DEPOSIT", "usdc_size": 1.0}], "pagination": {}}
            raise net.SourceError("offline: " + url)
        net.get_json = get_json; net.fetch = lambda url, **kw: (404, b"{}")
        collect.fetch_prices = lambda *a, **k: 0
        collect.fetch_tape = lambda *a, **k: {"rows": 0, "pages": 1, "complete": True}
        chain.block_at = lambda ts: 1000; chain.block_ts = lambda b: T_FIRST
        chain.transfers_to = lambda addr, a, b, **k: [{k_: r[k_] for k_ in ("tx", "log_index", "block", "ts", "payer", "token", "amount")} for r in pay] if addr == ACCOUNT else []
        chain.account_kind = lambda addr, block=None: {"address": addr, "kind": next((r["payer_kind"] for r in pay if r["payer"] == addr), "key"),
                                                        "nonce": next((r["payer_nonce"] for r in pay if r["payer"] == addr), 240)}
        calls = {"head": 0}
        def head():
            calls["head"] += 1
            if head_fails and calls["head"] == 1: raise net.SourceError("no RPC endpoint answered eth_blockNumber")
            return 10 ** 9
        chain.head = head
        return con, calls

    def passes(self, con, n):
        out = []
        for i in range(n):
            out.append(detect.scan(con, now=T_ALERT + 60 + i))
        return out

    def test_control_no_head_failure_funding_is_stored(self):
        con, _ = self.world(False); new = self.passes(con, 1)
        self.assertEqual(len(new[0]), 1)
        self.assertTrue(new[0][0]["funding"])

    def test_monitor_F1(self):
        con, calls = self.world(True)
        self.passes(con, 1)                                                       # pass 1: baseline committed, head fails, funding rolled back
        self.assertEqual(con.execute("select count(*) from baselines").fetchone()[0], 1, "precondition: baseline committed")
        self.assertEqual(con.execute("select state from candidates").fetchone()[0], "pending", "precondition: candidate left pending")
        new = self.passes(con, 2)[1:]                                             # later passes succeed
        alerts = [json.loads(r[0]) for r in con.execute("select body from alerts")]
        self.assertEqual(len(alerts), 1, "an alert is recorded")
        self.assertEqual(con.execute("select state from candidates").fetchone()[0], "alerted")
        n = con.execute("select count(*) from funding where proxy=?", (ACCOUNT,)).fetchone()[0]
        self.assertGreater(n, 0, f"the initiator's funding was never collected (rows={n}, alert funding={alerts[0]['funding']}, "
                                 f"checkpoints={[r[0] for r in con.execute('select key from checkpoints')]})")
        self.assertTrue(alerts[0]["funding"])


if __name__ == "__main__":
    unittest.main()
