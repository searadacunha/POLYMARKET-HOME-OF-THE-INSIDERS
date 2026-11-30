"""Findings crash-F3 and crash-F4 of the independent counter-review of 15 November 2026 (GPT through the Codex CLI),
each reproduced by a reviewer that did not write the fix. Offline."""
import hashlib, json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_engine                                              # noqa: E402  (its test classes are not imported here: they would run twice)
from test_engine import db, gamma, T0, W1, TOK_YES              # noqa: E402
from phi_engine import feed, store                              # noqa: E402


class CounterReview(unittest.TestCase):
    def test_crash_F3(self):
        """A3: the hash chain is verifiable. Modify alert A's body, keep its id and previous hash: verification must see it."""
        con, path = db(self)
        store.append_alert_file(path, {"id": "A", "v": 1})
        with open(path + ".alerts.jsonl", "ab") as f:
            f.write(b'{"id": "B", "previ')                     # torn append of B
        store.append_alert_file(path, {"id": "B", "v": 2})     # recovery closes T and appends complete B (hash of T)
        n, cut = store.verify_alert_file(path)
        self.assertEqual((n, cut), (3, None))                  # sanity: intact before tampering
        p = path + ".alerts.jsonl"
        with open(p, "rb") as f:
            lines = f.read().split(b"\n")
        a = json.loads(lines[0]); a["v"] = 999                 # body changed, id and previous_line_sha256 kept
        lines[0] = json.dumps(a, sort_keys=True).encode()
        with open(p, "wb") as f:
            f.write(b"\n".join(lines))
        n, cut = store.verify_alert_file(path)
        self.assertIsNotNone(cut, "modified alert A (before a closed torn line) is not detected: chain reported intact")

    def test_crash_F4(self):
        """A5: one token that fails never holds back the others. 401 pending fills, cursor through 401, the first 400 unknown."""
        con, _ = db(self)
        helper = test_engine.Entries("fill")
        for n in range(1, 401):
            helper.fill(con, W1, str(5000000 + n), 1500.0, 0.2, T0 + n, n)
        helper.fill(con, W1, TOK_YES, 1500.0, 0.2, T0 + 401, 401)
        asked = []
        ok = gamma()
        def cat(url):
            if "markets?" in url and url.split("=")[1].split("&")[0] == TOK_YES:
                if not state["live"]:
                    return []
                asked.append(url); return ok(url)
            if "markets?" in url:
                return []
            return ok(url)
        state = {"live": False}
        now = lambda: 1000.0
        _, last, _ = feed.open_entries(con, 0, get_json=cat, now=now)        # pass 1: fills 1-400 pending, cursor 400
        _, last, _ = feed.open_entries(con, last, get_json=cat, now=now)     # pass 2: fill 401 pending, cursor 401
        self.assertEqual(last, 401)
        self.assertEqual(con.execute("select count(*) from pending_fills").fetchone()[0], 401)
        state["live"] = True                                                 # the catalogue now knows token 401
        for _ in range(3):
            con.execute("update tokens set checked=0"); con.commit()
            feed.open_entries(con, last, get_json=cat, now=now)
        self.assertTrue(asked, "token 401 was never requested: held back by the 400 failing tokens")
        self.assertEqual(con.execute("select count(*) from entries").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
