"""Maker and taker fills of a wallet on hand-built fills and on two published archives, recounted independently, and the
rank of a wallet's profile in reference populations whose ranks are known by construction."""
import gzip
import json
import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from phi_forensics import behaviour
from phi_forensics.tests.test_server_tools import Tools
from phi_forensics.tests.world import F, V, W

ROWS = Path(__file__).resolve().parents[2] / "investigations" / "ledger-benchmark-20261128" / "sources" / "data" / "api_rows"
MIXED, MAKER_ONLY = "0x050eff8ecc821cafd29e98c88cf6a9fe7fb28095", "0x7ae7e40c2779de2390bc707ca2275df07ca53cb7"


def fill(n, side, size, price, token="1"):
    return {"transaction_hash": "0x" + f"{n:064x}", "token_id": token, "side": side, "size": size, "price": price}


def read(rows, complete=True):
    return {"rows": rows, "complete": complete}


def figures(part):
    return part["count"], part["cash"], part["BUY"]["count"], part["BUY"]["cash"], part["SELL"]["count"], part["SELL"]["cash"]


class Roles(unittest.TestCase):
    def test_only_a_taker(self):
        rows = [fill(1, "BUY", 100, 0.25), fill(2, "SELL", 40, 0.5)]
        got = behaviour.roles(read(rows), read(list(rows)))
        self.assertEqual(figures(got["taker"]), (2, "45.000000", 1, "25.000000", 1, "20.000000"))
        self.assertEqual(figures(got["maker"]), (0, "0.000000", 0, "0.000000", 0, "0.000000"))
        self.assertEqual(got["maker_share"], {"by_count": 0.0, "by_cash": 0.0, "BUY": {"by_count": 0.0, "by_cash": 0.0},
                                              "SELL": {"by_count": 0.0, "by_cash": 0.0}})

    def test_only_a_maker(self):
        got = behaviour.roles(read([]), read([fill(3, "BUY", 10, 0.3), fill(4, "BUY", 20, 0.6)]))
        self.assertEqual(figures(got["maker"]), (2, "15.000000", 2, "15.000000", 0, "0.000000"))
        # No sell at all: the share of sells is undefined, not zero.
        self.assertEqual(got["maker_share"], {"by_count": 1.0, "by_cash": 1.0, "BUY": {"by_count": 1.0, "by_cash": 1.0},
                                              "SELL": {"by_count": None, "by_cash": None}})

    def test_maker_and_taker_fills_in_one_transaction(self):
        # Transaction 1: the wallet takes 100 at 0.2 (20) and a resting order of its own is filled, 50 at 0.4 (20);
        # transaction 5: a resting sell of 30 at 0.9 (27). Taker 20 of cash, maker 47.
        taker = [fill(1, "BUY", 100, 0.2)]
        every = [fill(1, "BUY", 100, 0.2), fill(1, "BUY", 50, 0.4), fill(5, "SELL", 30, 0.9)]
        got = behaviour.roles(read(taker), read(every))
        self.assertEqual(figures(got["taker"]), (1, "20.000000", 1, "20.000000", 0, "0.000000"))
        self.assertEqual(figures(got["maker"]), (2, "47.000000", 1, "20.000000", 1, "27.000000"))
        share = got["maker_share"]
        self.assertEqual((share["by_count"], share["by_cash"], share["BUY"], share["SELL"]),
                         (2 / 3, 47 / 67, {"by_count": 0.5, "by_cash": 0.5}, {"by_count": 1.0, "by_cash": 1.0}))

    def test_a_repeated_fill_is_counted_with_its_multiplicity(self):
        twice = [fill(9, "BUY", 10, 0.5), fill(9, "BUY", 10, 0.5)]
        got = behaviour.roles(read(twice[:1]), read(twice))
        self.assertEqual((got["taker"]["count"], got["maker"]["count"], got["maker"]["cash"]), (1, 1, "5.000000"))

    def test_taker_fills_missing_from_the_full_list_are_reported_and_no_share_is_given(self):
        taker = [fill(1, "BUY", 10, 0.5), fill(2, "BUY", 7, 0.3)]
        every = [fill(1, "BUY", 10, 0.5), fill(3, "BUY", 5, 0.1)]
        got = behaviour.roles(read(taker), read(every))
        self.assertEqual(got["taker_fills_not_in_full_list"], {"count": 1, "transactions": ["0x" + f"{2:064x}"]})
        self.assertEqual((got["taker"]["count"], got["taker"]["cash"], got["maker"]["count"], got["maker"]["cash"]),
                         (2, "7.100000", 1, "0.500000"))
        self.assertIsNone(got["maker_share"])
        self.assertIn("inconsistent", got["cannot_say"][0])

    def test_a_cut_read_gives_counts_but_no_share(self):
        got = behaviour.roles(read([fill(1, "BUY", 10, 0.5)]), read([fill(1, "BUY", 10, 0.5), fill(2, "SELL", 1, 0.5)], complete=False))
        self.assertEqual((got["maker"]["count"], got["maker_share"], got["complete"]),
                         (1, None, {"taker_only": True, "with_maker_fills": False}))
        self.assertIn("with maker fills", got["cannot_say"][0])

    def test_no_fill_and_refusals(self):
        got = behaviour.roles(read([]), read([]))
        self.assertEqual((got["taker"]["count"], got["maker"]["count"], got["maker_share"]), (0, 0, None))
        self.assertIn("no fill", got["cannot_say"][0])
        for bad in ({**fill(1, "BUY", 1, 0.5), "side": ""}, {**fill(1, "BUY", 1, 0.5), "price": None}, {**fill(1, "BUY", 1, 0.5), "transaction_hash": ""}):
            with self.assertRaises(ValueError):
                behaviour.roles(read([]), read([bad]))


def recount(taker, every):
    """Independent recount: remove each taker fill from a copy of the full list, then add size x price in Decimal."""
    left = [(r["transaction_hash"].lower(), r["token_id"], r["side"], r["size"], r["price"]) for r in every]
    took = []
    for r in taker:
        key = (r["transaction_hash"].lower(), r["token_id"], r["side"], r["size"], r["price"])
        left.remove(key)  # raises if a taker fill were missing from the full list
        took.append(key)
    cash = lambda keys, side=None: str(sum((Decimal(str(k[3])) * Decimal(str(k[4])) for k in keys if side in (None, k[2])), Decimal(0))
                                       .quantize(Decimal("0.000001"), ROUND_HALF_UP))
    count = lambda keys, side: sum(k[2] == side for k in keys)
    return {name: (len(keys), cash(keys), count(keys, "BUY"), cash(keys, "BUY"), count(keys, "SELL"), cash(keys, "SELL"))
            for name, keys in (("taker", took), ("maker", left))}


@unittest.skipUnless((ROWS / f"{MIXED}.json.gz").exists(), "ledger benchmark archives not present")
class PublishedArchives(unittest.TestCase):
    def check(self, account):
        with gzip.open(ROWS / f"{account}.json.gz", "rt", encoding="utf-8") as f:
            record = json.load(f)
        got = behaviour.roles(record["trades_taker"], record["trades_all"])
        expected = recount(record["trades_taker"]["rows"], record["trades_all"]["rows"])
        self.assertEqual({"taker": figures(got["taker"]), "maker": figures(got["maker"])}, expected)
        self.assertEqual(got["taker_fills_not_in_full_list"]["count"], 0)
        return got, expected

    def test_a_wallet_that_both_takes_and_rests_orders(self):
        got, expected = self.check(MIXED)
        self.assertEqual((expected["taker"][0], expected["maker"][0]), (25, 20))
        self.assertEqual(got["maker_share"]["by_count"], 20 / 45)

    def test_a_wallet_whose_taker_only_list_is_empty(self):
        got, expected = self.check(MAKER_ONLY)
        self.assertEqual((expected["taker"][0], expected["maker"][0]), (0, 42))
        self.assertEqual((got["maker_share"]["by_count"], got["maker_share"]["by_cash"]), (1.0, 1.0))


def population(values, feature="buys"):
    return [{feature: v} for v in values]


class Standing(unittest.TestCase):
    def test_every_feature_exists_in_a_real_profile(self):
        from phi_forensics.tests.test_behaviour import WALLET
        profile = behaviour.profile(WALLET)
        self.assertEqual([name for name in behaviour.FEATURES if behaviour._feature(profile, name) is None], [])

    def test_rank_known_by_construction(self):
        got = behaviour.standing({"buys": 25}, population(range(1, 31)))["features"]["buys"]
        # 26 to 30 are above, 25 is equal, 1 to 24 below.
        self.assertEqual((got["rank"], got["above"], got["equal"], got["below"], got["population"]), (6, 5, 1, 24, 30))
        self.assertEqual((got["share_at_or_above"], got["percentile"]), (6 / 30, 100 * 25 / 30))

    def test_ties_share_the_best_rank(self):
        got = behaviour.standing({"buys": 5}, population([9] * 5 + [5] * 10 + [1] * 10))["features"]["buys"]
        self.assertEqual((got["rank"], got["above"], got["equal"], got["below"]), (6, 5, 10, 10))
        self.assertEqual((got["share_at_or_above"], got["percentile"]), (15 / 25, 80.0))

    def test_money_is_compared_as_numbers_not_as_text(self):
        # As text, "9.000000" sorts above "10.000000": the wallet would rank 15th instead of 8th.
        values = ["9.000000", "100.000000", "10.000000"] * 7
        got = behaviour.standing({"cash_bought": "10.000000"}, population(values, "cash_bought"))["features"]["cash_bought"]
        self.assertEqual((got["value"], got["rank"], got["above"], got["equal"], got["below"]), (10.0, 8, 7, 7, 7))

    def test_a_missing_feature_is_not_ranked_and_absent_values_leave_the_population(self):
        profiles = population(range(1, 21), "median_holding_hours") + [{"median_holding_hours": None}] * 3
        got = behaviour.standing({"median_holding_hours": None, "buys": 3}, profiles)["features"]
        self.assertEqual(got["median_holding_hours"], {"value": None, "population": 20, "reason": "the wallet has no value for this feature"})
        mine = behaviour.standing({"median_holding_hours": 15.5}, profiles)["features"]["median_holding_hours"]
        self.assertEqual((mine["population"], mine["population_without_value"], mine["rank"], mine["percentile"]), (20, 3, 6, 75.0))
        # Nobody in the population has a buy count: the rank is trivially 1 and no share or percentile exists.
        self.assertEqual({k: got["buys"][k] for k in ("population", "rank", "share_at_or_above", "percentile")},
                         {"population": 0, "rank": 1, "share_at_or_above": None, "percentile": None})

    def test_a_population_under_the_minimum_gives_a_rank_but_no_percentile(self):
        small = behaviour.standing({"buys": 10}, population(range(1, 20)))["features"]["buys"]
        self.assertEqual((small["population"], small["rank"], small["share_at_or_above"], small["percentile"]), (19, 10, 10 / 19, None))
        self.assertIn("under 20", small["reason"])
        lowered = behaviour.standing({"buys": 10}, population(range(1, 20)), min_population=19)["features"]["buys"]
        self.assertEqual((lowered["percentile"], "reason" in lowered), (100 * 10 / 19, False))
        with self.assertRaises(ValueError):
            behaviour.standing({"buys": 1}, [], min_population=0)


class Tool(Tools):
    def test_profile_behaviour_with_roles_and_a_reference(self):
        got = self.ok("profile_behaviour", wallet=W, roles=True, reference_wallets=[V, F])
        # The scenario's fill list has no maker fill (the world answers both requests alike): W's four trades are taker fills,
        # buys of 200 x 0.3, 100 x 0.4 and 50 x 0.6 (130) and a sale of 50 x 0.45 (22.5).
        roles = got["roles"]
        self.assertEqual(figures(roles["taker"]), (4, "152.500000", 3, "130.000000", 1, "22.500000"))
        self.assertEqual((roles["maker"]["count"], roles["maker_share"]["by_count"], roles["maker_share"]["by_cash"]), (0, 0.0, 0.0))
        trades = [u for u in self.world.urls if "/v2/trades?" in u]
        self.assertTrue(any("taker_only=false" in u for u in trades) and any("taker_only" not in u for u in trades), trades)
        # V bought once and is the only reference with activity; F has none. W's three buys rank first of one, without percentile.
        standing = got["standing"]
        self.assertEqual((standing["population"], standing["left_out"]["no_activity"]), (1, [F]))
        self.assertEqual({k: standing["features"]["buys"][k] for k in ("value", "rank", "population", "percentile")},
                         {"value": 3, "rank": 1, "population": 1, "percentile": None})

    def test_without_the_options_the_answer_is_unchanged(self):
        got = self.ok("profile_behaviour", wallet=W)
        self.assertEqual(("roles" in got, "standing" in got), (False, False))
        self.assertFalse(any("/v2/trades?" in u for u in self.world.urls))

    def test_a_reference_must_not_contain_the_wallet_or_repeat(self):
        for reference in ([W], [V, V.upper().replace("0X", "0x")]):
            self.assertEqual(self.refused("profile_behaviour", {"wallet": W, "reference_wallets": reference}),
                             "reference_wallets must be distinct and must not contain the wallet")


if __name__ == "__main__":
    unittest.main()
