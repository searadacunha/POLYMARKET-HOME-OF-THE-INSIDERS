"""Offline migration regressions; no historical dataset is modified."""
import json
import sqlite3
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from monitoring.phi_monitor import data_api, net
from monitoring.livecollect.decode import decode_market


def page(rows, cursor=None):
    return {"data": rows, "pagination": {"has_more": cursor is not None, "next_cursor": cursor}}


class Prices(unittest.TestCase):
    def test_upstream_fixture_and_legacy_refusal(self):
        rows = json.loads((Path(__file__).parents[1] / "fixtures/data_api_v2/py-sdk-prices-history.json").read_text())
        result = data_api.price_history("1", get_json=lambda _: page(rows))
        self.assertEqual([(r["t"], r["p"], r["resolution_seconds"]) for r in result],
                         [(1788800640, .955, 60), (1788800700, .955, 60)])
        with self.assertRaises(net.SourceError):
            data_api.price_history("1", get_json=lambda _: {"history": [{"t": 1788800640, "p": .955}]})

    def test_settlement_clamped_into_the_past_never_becomes_a_chart_price(self):
        rows = [{"timestamp": 10, "price": .4, "resolution_seconds": 60},
                {"timestamp": 20, "price": 1, "resolution_seconds": 0}]
        self.assertEqual(data_api.price_history("1", 1, 20, get_json=lambda _: page(rows)),
                         [{"t": 10, "p": .4, "resolution_seconds": 60}])

    def test_cursor_survives_short_and_empty_pages(self):
        urls = []
        responses = iter([page([], "c1"), page([{"timestamp": 10, "price": .4, "resolution_seconds": 60}], "c2"), page([])])
        def get(url):
            urls.append(url)
            return next(responses)
        self.assertEqual(len(data_api.price_history("1", 1, 20, fidelity=10, get_json=get)), 1)
        for url in urls:
            q = parse_qs(urlsplit(url).query)
            self.assertEqual((q["start"], q["end"], q["bucket_seconds"]), (["1"], ["20"], ["600"]))
            self.assertNotIn("offset", q)
        self.assertIn("cursor=c2", urls[-1])

    def test_page_caps_cycles_bad_values_and_errors_cannot_return_partial_history(self):
        for read in (lambda _: page([], "loop"), lambda _: {"data": [], "pagination": {"has_more": False, "next_cursor": "x"}},
                     lambda _: {"data": [], "pagination": {"has_more": False}},
                     lambda _: page([{"timestamp": 10, "price": float("nan"), "resolution_seconds": 60}]),
                     lambda _: page([{"timestamp": 10, "price": .4}]),
                     lambda _: page([{"timestamp": 10, "price": .4, "resolution_seconds": 43200}])):
            with self.subTest(read=read), self.assertRaises(net.SourceError):
                data_api.price_history("1", get_json=read, max_pages=2)
        with self.assertRaisesRegex(net.SourceError, "page limit"):
            data_api.price_history("1", get_json=lambda _: page([], "c"), max_pages=1)
        for args in (("1", None, 10), ("1", 0, 10), ("1", 10, 10), (True,), ("1", 1, 10, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                data_api.price_history(*args, get_json=lambda _: self.fail("network"))

    def test_multiple_windows_and_conflicting_duplicates(self):
        urls = []
        def get(url):
            urls.append(url)
            q = parse_qs(urlsplit(url).query)
            return page([{"timestamp": int(q["start"][0]), "price": .4, "resolution_seconds": 600}])
        self.assertEqual(len(data_api.price_history("1", 1, 30 * 86400, get_json=get)), 3)
        self.assertEqual(len(urls), 3)
        rows = [{"timestamp": 10, "price": p, "resolution_seconds": 600} for p in (.4, .5)]
        with self.assertRaisesRegex(net.SourceError, "conflicting"):
            data_api.price_history("1", get_json=lambda _: page(rows))

    def test_decoder_preserves_nex_sequence_fields(self):
        book = {"event_type": "book", "asset_id": "1", "bids": [], "asks": [], "epoch": "a", "seq": 1, "hash": ""}
        rows, errors = decode_market(book)
        self.assertEqual((errors, rows[0]["epoch"], rows[0]["seq"]), ([], "a", 1))
        delta = {"event_type": "price_change", "price_changes": [{"asset_id": "1", "price": ".5", "size": "2", "side": "BUY", "epoch": "a", "seq": 2}]}
        rows, errors = decode_market(delta)
        self.assertEqual((errors, rows[0]["epoch"], rows[0]["seq"]), ([], "a", 2))

    def test_interrupted_chart_cannot_replace_stored_prices(self):
        from monitoring.phi_monitor import collect
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE prices(token TEXT, t INTEGER, p REAL, PRIMARY KEY(token,t))")
        db.execute("INSERT INTO prices VALUES('1',10,0.2)")
        db.commit()
        first = page([{"timestamp": 10, "price": .4, "resolution_seconds": 600}], "next")
        with patch.object(collect.net, "get_json", side_effect=[first, net.SourceError("invalid cursor")]):
            with self.assertRaises(net.SourceError):
                collect.fetch_prices(db, "1", 1, 20)
        self.assertEqual(db.execute("SELECT * FROM prices").fetchall(), [("1", 10, .2)])


if __name__ == "__main__":
    unittest.main()
