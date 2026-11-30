"""Deposit address or shared wallet, on hand-built histories whose answer is known by construction."""
import csv
import unittest
from pathlib import Path

from phi_forensics import addresses
from phi_forensics.addresses import DEPOSIT, NOT_SHOWN, SHARED, classify, exclude_contracts, fan_in, identity, protocol_contract_addresses

IRAN_LABELS = Path(__file__).resolve().parents[2] / "research_notes/iran-solana-beneficiary-2026-11-05/labels.csv"

D, C, A, B, G, P, Q = "0xd0", "0xc0", "0xa0", "0xb0", "0x90", "0x70", "0x80"
_n = iter(range(10 ** 9))


def row(frm, to, amount, ts, token="USDC", tx=None):
    """One transfer; each gets its own transaction unless one is given."""
    return {"tx": tx or f"0x{next(_n):x}", "log_index": 0, "block": ts, "ts": ts, "token": token, "amount_raw": amount, "from": frm, "to": to}


def collector(address, senders):
    """The history of an address paid by `senders` distinct other addresses."""
    return [row(f"0xe{i}", address, 1, i) for i in range(senders)]


class DepositOrShared(unittest.TestCase):
    def test_deposit_swept_to_a_collector_that_collects_from_many(self):
        rows = [row(A, D, 100, 0), row(A, D, 50, 100), row(D, C, 150, 600)]
        got = classify(D, rows, fan_in(collector(C, 59) + rows))
        self.assertEqual(got["kind"], DEPOSIT)
        f = got["features"]
        self.assertEqual((f["senders"], f["recipients"], f["receipts"], f["payments"]), (1, 1, 2, 1))
        self.assertEqual(f["tokens"]["USDC"]["kept_raw"], 0)
        self.assertEqual(f["tokens"]["USDC"]["forwarded_share"], 1.0)
        self.assertEqual(f["destinations"][C], {"paid_raw": {"USDC": 150}, "collects_from": 60})
        # receipts at 0 and 100, sweep at 600: waits of 600 and 500 seconds
        self.assertEqual(f["delay_seconds"], {"median": 550, "max": 600, "receipts_not_followed": 0})

    def test_hot_wallet_with_many_senders_and_recipients(self):
        rows = [row(f"0xs{i}", C, 10, i) for i in range(60)] + [row(C, f"0xr{i}", 5, 100 + i) for i in range(70)]
        got = classify(C, rows, {})
        self.assertEqual(got["kind"], SHARED)
        self.assertEqual((got["features"]["senders"], got["features"]["recipients"]), (60, 70))

    def test_payout_wallet_with_one_funder_and_many_recipients_is_shared(self):
        rows = [row(A, C, 10_000, 0)] + [row(C, f"0xr{i}", 100, 10 + i) for i in range(50)]
        self.assertEqual(classify(C, rows)["kind"], SHARED)
        # a window that holds only its payments still shows a payout wallet
        self.assertEqual(classify(C, rows[1:])["kind"], SHARED)

    def test_personal_wallet_that_keeps_a_balance_and_pays_several_unrelated_addresses(self):
        rows = [row(A, P, 1000, 0), row(P, "0x01", 100, 50), row(P, "0x02", 200, 60), row(P, "0x03", 50, 70)]
        got = classify(P, rows, {"0x01": 80, "0x02": 80, "0x03": 80})   # even when every destination collects from many
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertIn("keeps more than 1% of USDC", got["rule"])
        self.assertEqual(got["features"]["tokens"]["USDC"]["kept_raw"], 650)
        self.assertEqual(got["features"]["tokens"]["USDC"]["forwarded_share"], 0.35)

    def test_two_unrelated_senders_do_not_make_a_deposit_address_shared(self):
        # anyone can pay a deposit address: the HTX deposit of changenow-proof F-012 had 26 senders
        rows = [row(A, D, 100, 0), row(B, D, 40, 10), row(D, C, 140, 500)]
        got = classify(D, rows, {C: 300})
        self.assertEqual((got["kind"], got["features"]["senders"]), (DEPOSIT, 2))

    def test_two_unrelated_senders_paid_on_to_two_ordinary_addresses_is_not_shown(self):
        rows = [row(A, P, 100, 0), row(B, P, 40, 10), row(P, "0x01", 100, 20), row(P, "0x02", 40, 30)]
        got = classify(P, rows, {"0x01": 1, "0x02": 2})
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertIn("collect from 50 senders or more", got["rule"])

    def test_too_little_history_is_not_shown(self):
        for rows in ([], [row(A, D, 100, 0)], [row(D, C, 100, 0)]):
            got = classify(D, rows, {C: 500})
            self.assertEqual(got["kind"], NOT_SHOWN)
            self.assertIn("at least one receipt and one payment", got["rule"])

    def test_pass_through_whose_destination_collects_from_nobody_else_is_not_a_deposit_address(self):
        rows = [row(A, P, 100, 0), row(P, Q, 100, 30)]
        got = classify(P, rows, fan_in(rows))   # Q is paid by P alone
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertEqual(got["features"]["destinations"][Q]["collects_from"], 1)

    def test_personal_wallet_emptied_into_an_exchange_deposit_address_is_not_a_deposit_address(self):
        # the shape of iran-solana N2: everything forwarded within seconds, to an address that collects from few
        rows = [row(A, P, 100, 0), row(P, D, 100, 19)]
        got = classify(P, rows, {D: 6})
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertEqual(got["features"]["tokens"]["USDC"]["to_collectors_raw"], 0)

    def test_destination_without_measured_fan_in_is_named(self):
        got = classify(P, [row(A, P, 100, 0), row(P, Q, 100, 30)], {})
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertIn("fan-in not given for 0x80", got["rule"])

    def test_without_fan_in_no_address_is_called_a_deposit_address(self):
        got = classify(D, [row(A, D, 100, 0), row(D, C, 100, 30)])
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertEqual(got["rule"], "the fan-in of its destinations is not given")
        self.assertIsNone(got["features"]["destinations"][C]["collects_from"])

    def test_payment_larger_than_the_receipts_means_an_incomplete_history(self):
        got = classify(D, [row(A, D, 100, 0), row(D, C, 150, 30)], {C: 500})
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertIn("history incomplete", got["rule"])
        self.assertEqual(got["features"]["tokens"]["USDC"]["kept_raw"], -50)

    def test_one_log_read_from_both_ends_counts_once_and_self_transfers_are_left_out(self):
        receipt = row(A, D, 100, 0)
        rows = [receipt, dict(receipt), row(D, D, 7, 5), row(D, C, 100, 30), row(A, B, 9, 1)]
        got = classify(D.upper().replace("X", "x"), rows, {C: 500})
        self.assertEqual(got["kind"], DEPOSIT)   # counted twice, 100 of 200 would be kept
        self.assertEqual((got["features"]["receipts"], got["features"]["payments"]), (1, 1))

    def test_rows_without_time_classify_without_delays_or_gas(self):
        rows = [row(A, D, 100, 0), row(D, C, 100, 30)]
        for r in rows:
            del r["ts"]
        got = classify(D, rows, {C: 500})
        self.assertEqual(got["kind"], DEPOSIT)
        self.assertIsNone(got["features"]["delay_seconds"])
        self.assertIsNone(got["features"]["gas_payers"])

    def test_fan_in_counts_distinct_senders_whatever_the_case(self):
        rows = [row(A, C, 1, 0), row(A.upper(), C, 1, 1), row(B, C.upper(), 1, 2), row(C, A, 1, 3)]
        self.assertEqual(fan_in(rows), {"0xc0": 2, "0xa0": 1})


class Boundaries(unittest.TestCase):
    def test_senders_limit(self):
        for senders, kind in ((49, DEPOSIT), (50, SHARED)):
            rows = [row(f"0xs{i}", D, 1, i) for i in range(senders)] + [row(D, C, senders, 100)]
            self.assertEqual(classify(D, rows, {C: 500})["kind"], kind, senders)

    def test_recipients_limit_of_a_shared_wallet(self):
        for recipients, kind in ((49, NOT_SHOWN), (50, SHARED)):
            rows = [row(A, C, 10_000, 0)] + [row(C, f"0xr{i}", 1, 10 + i) for i in range(recipients)]
            self.assertEqual(classify(C, rows)["kind"], kind, recipients)

    def test_destinations_limit_of_a_deposit_address(self):
        for destinations, kind in ((10, DEPOSIT), (11, NOT_SHOWN)):
            rows = [row(A, D, destinations, 0)] + [row(D, f"0xc{i}", 1, 10 + i) for i in range(destinations)]
            got = classify(D, rows, {f"0xc{i}": 500 for i in range(destinations)})
            self.assertEqual(got["kind"], kind, destinations)
        self.assertIn("pays 11 recipients", got["rule"])

    def test_collector_fan_in_limit(self):
        for senders, kind in ((49, NOT_SHOWN), (50, DEPOSIT)):
            self.assertEqual(classify(D, [row(A, D, 100, 0), row(D, C, 100, 30)], {C: senders})["kind"], kind, senders)

    def test_forwarded_share_limit(self):
        for sent, kind in ((9_900, DEPOSIT), (9_899, NOT_SHOWN)):
            self.assertEqual(classify(D, [row(A, D, 10_000, 0), row(D, C, sent, 30)], {C: 500})["kind"], kind, sent)

    def test_share_paid_to_collectors_limit(self):
        for to_collector, kind in ((9_900, DEPOSIT), (9_899, NOT_SHOWN)):
            rows = [row(A, D, 10_000, 0), row(D, C, to_collector, 30), row(D, Q, 10_000 - to_collector, 40)]
            self.assertEqual(classify(D, rows, {C: 500, Q: 1})["kind"], kind, to_collector)

    def test_gas_top_up_window(self):
        # a top-up of another token followed by the sweep within a day is gas, and the gas token is not tested
        for wait, kind, payers in ((86_400, DEPOSIT, [G]), (86_401, NOT_SHOWN, [])):
            rows = [row(A, D, 500, 0), row(G, D, 5, 1_000, token="ETH"), row(D, C, 500, 1_000 + wait)]
            got = classify(D, rows, {C: 500})
            self.assertEqual((got["kind"], got["features"]["gas_payers"]), (kind, payers), wait)
        self.assertIn("keeps more than 1% of ETH", got["rule"])

    def test_constants_come_from_the_package_rules_they_cite(self):
        from phi_forensics import cluster, funding
        self.assertEqual(addresses.MAX_DESTINATIONS, cluster.MAX_PERSONAL_FANOUT)
        self.assertEqual(addresses.FORWARD_SHARE, 1 - addresses.Fraction(str(funding.TIGHT_SHARE)))
        self.assertEqual(addresses.GAS_SECONDS, funding.TIGHT_SECONDS)


class ContractExclusion(unittest.TestCase):
    """Lock the documented contract exclusion on fixtures, not on the scored samples."""

    # A pre-existing protocol address, used only as a fixture destination (synthetic rows).
    EXCHANGE = "0xe111180000d2663c0091e4f400237545b87b996b"
    PUSD = "0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb"

    def test_default_is_unchanged_when_the_destination_is_a_high_fan_in_contract(self):
        rows = [row(A, P, 100, 0), row(P, self.EXCHANGE, 100, 30)]
        collects = {self.EXCHANGE: 500}
        without = classify(P, rows, collects)
        with_none = classify(P, rows, collects, contracts=None)
        self.assertEqual(without, with_none)
        self.assertEqual(without["kind"], DEPOSIT)
        self.assertNotIn("known_contract", without["features"]["destinations"][self.EXCHANGE])

    def test_wallet_emptied_into_a_known_contract_is_not_shown_when_the_contract_is_excluded(self):
        rows = [row(A, P, 100, 0), row(P, self.EXCHANGE, 100, 30)]
        got = classify(P, rows, {self.EXCHANGE: 500}, contracts=[self.EXCHANGE])
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertIn("known contract", got["rule"])
        self.assertEqual(got["features"]["tokens"]["USDC"]["to_collectors_raw"], 0)
        self.assertTrue(got["features"]["destinations"][self.EXCHANGE]["known_contract"])
        self.assertEqual(got["features"]["destinations"][self.EXCHANGE]["collects_from"], 500)

    def test_a_real_collector_is_still_a_collector_when_unrelated_contracts_are_excluded(self):
        rows = [row(A, D, 100, 0), row(D, C, 100, 30)]
        got = classify(D, rows, {C: 500}, contracts=[self.EXCHANGE, self.PUSD])
        self.assertEqual(got["kind"], DEPOSIT)
        self.assertFalse(got["features"]["destinations"][C]["known_contract"])

    def test_exclude_contracts_drops_only_the_named_addresses(self):
        collects = {C: 515, self.EXCHANGE: 900, self.PUSD.upper(): 800, Q: 2}
        got = exclude_contracts(collects, [self.EXCHANGE, self.PUSD])
        self.assertEqual(got, {C: 515, Q: 2})

    def test_protocol_contract_addresses_is_the_pre_existing_registry(self):
        found = protocol_contract_addresses()
        self.assertEqual(len(found), 26)
        self.assertIn(self.EXCHANGE, found)
        self.assertIn(self.PUSD, found)
        # every address is lowercase and 20 bytes
        for address in found:
            self.assertTrue(address.startswith("0x") and address == address.lower() and len(address) == 42)

    def test_passing_the_registry_excludes_a_listed_contract_and_not_a_hot_wallet(self):
        rows = [row(A, P, 200, 0), row(P, self.PUSD, 100, 20), row(P, C, 100, 21)]
        got = classify(P, rows, {self.PUSD: 800, C: 515}, contracts=protocol_contract_addresses())
        self.assertEqual(got["kind"], NOT_SHOWN)  # only 50% went to the collector once pUSD is excluded
        self.assertEqual(got["features"]["tokens"]["USDC"]["to_collectors_raw"], 100)
        self.assertTrue(got["features"]["destinations"][self.PUSD]["known_contract"])
        self.assertFalse(got["features"]["destinations"][C]["known_contract"])

    def test_contract_addresses_are_matched_case_insensitively(self):
        rows = [row(A, P, 100, 0), row(P, self.EXCHANGE, 100, 30)]
        got = classify(P, rows, {self.EXCHANGE: 500}, contracts=[self.EXCHANGE.upper()])
        self.assertEqual(got["kind"], NOT_SHOWN)
        self.assertTrue(got["features"]["destinations"][self.EXCHANGE]["known_contract"])


class Identity(unittest.TestCase):
    """Base58 case is significant; 0x-hex is not. Locked on archived Solana addresses and fixtures."""

    BYBIT_DEPOSIT = "Agnhk1VsurW1ic3YNDtp3NeLTGYCiaaUwpRSKag9PdpV"
    BYBIT_HOT = "iGdFcQoyR2MwbXMHQskhmNsqddZ6rinsipHc4TNSdwu"

    def archived_solana(self):
        self.assertTrue(IRAN_LABELS.is_file(), IRAN_LABELS)
        found = []
        with IRAN_LABELS.open(newline="") as fh:
            for rec in csv.DictReader(fh):
                if rec.get("network") == "solana" and rec.get("address"):
                    found.append(rec["address"])
        self.assertGreaterEqual(len(found), 8)
        self.assertTrue(any(any(c.isupper() for c in a) and any(c.islower() for c in a) for a in found))
        return found

    def test_evm_addresses_are_still_lowercased(self):
        self.assertEqual(identity("0xABC"), "0xabc")
        self.assertEqual(identity("0xd0"), "0xd0")
        self.assertEqual(identity("0xD0"), "0xd0")
        self.assertEqual(identity(D.upper().replace("X", "x")), D)
        self.assertIsNone(identity(None))

    def test_solana_addresses_that_differ_only_by_case_must_not_merge(self):
        a, flipped = self.BYBIT_DEPOSIT, self.BYBIT_DEPOSIT.swapcase()
        self.assertNotEqual(a, flipped)
        self.assertEqual(identity(a), a)
        self.assertEqual(identity(flipped), flipped)
        self.assertNotEqual(identity(a), identity(flipped))
        # two senders that differ only by case stay two senders; two destinations stay two destinations
        rows = [row(a, self.BYBIT_HOT, 1, 0), row(flipped, self.BYBIT_HOT, 1, 1),
                row(self.BYBIT_HOT, a, 1, 2), row(self.BYBIT_HOT, flipped, 1, 3)]
        self.assertEqual(fan_in(rows), {self.BYBIT_HOT: 2, a: 1, flipped: 1})
        paid = classify(self.BYBIT_HOT, rows)
        self.assertEqual(paid["features"]["senders"], 2)
        self.assertEqual(paid["features"]["recipients"], 2)
        self.assertIn(a, paid["features"]["destinations"])
        self.assertIn(flipped, paid["features"]["destinations"])
        self.assertNotIn(a.lower(), paid["features"]["destinations"])

    def test_archived_solana_addresses_round_trip_through_identity(self):
        found = self.archived_solana()
        self.assertIn(self.BYBIT_DEPOSIT, found)
        self.assertIn(self.BYBIT_HOT, found)
        for address in found:
            self.assertEqual(identity(address), address)
            self.assertTrue(address[0] != "0" or address[1] != "x")  # not 0x-hex
        # classify keeps the archived spelling as the destination key
        rows = [row(self.BYBIT_DEPOSIT, self.BYBIT_HOT, 1, 0), row(self.BYBIT_HOT, self.BYBIT_DEPOSIT, 1, 1)]
        got = classify(self.BYBIT_HOT, rows)
        self.assertEqual(got["address"], self.BYBIT_HOT)
        self.assertEqual(list(got["features"]["destinations"]), [self.BYBIT_DEPOSIT])

    def test_missing_mixed_case_key_does_not_inherit_lowercase_lookalike_fan_in(self):
        # only a lowercase lookalike is in collects; the archived mixed-case
        # key must not inherit that fan-in
        rows = [row(self.BYBIT_DEPOSIT, self.BYBIT_HOT, 100, 0), row(self.BYBIT_HOT, self.BYBIT_DEPOSIT, 100, 30)]
        lookalike = self.BYBIT_DEPOSIT.lower()
        self.assertNotEqual(self.BYBIT_DEPOSIT, lookalike)
        got = classify(self.BYBIT_HOT, rows, {lookalike: 80})
        dest = got["features"]["destinations"]
        self.assertIn(self.BYBIT_DEPOSIT, dest)
        self.assertNotIn(lookalike, dest)
        self.assertIsNone(dest[self.BYBIT_DEPOSIT]["collects_from"])

    def test_exact_base58_collects_key_still_resolves(self):
        rows = [row(self.BYBIT_DEPOSIT, self.BYBIT_HOT, 100, 0), row(self.BYBIT_HOT, self.BYBIT_DEPOSIT, 100, 30)]
        got = classify(self.BYBIT_HOT, rows, {self.BYBIT_DEPOSIT: 80})
        self.assertEqual(got["features"]["destinations"][self.BYBIT_DEPOSIT]["collects_from"], 80)

    def test_evm_collects_keys_still_match_across_case(self):
        dest_mixed = "0x" + "AB" * 20
        dest = identity(dest_mixed)
        self.assertNotEqual(dest_mixed, dest)
        rows = [row(dest_mixed, D, 100, 0), row(D, dest_mixed, 100, 30)]
        got = classify(D, rows, {dest_mixed: 80})
        self.assertEqual(got["features"]["destinations"][dest]["collects_from"], 80)
        self.assertEqual(classify(dest_mixed, rows)["address"], dest)


if __name__ == "__main__":
    unittest.main()
