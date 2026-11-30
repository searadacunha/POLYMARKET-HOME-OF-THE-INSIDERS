"""Funding and withdrawal reading against a fake chain: what is a deposit, where a trace stops and why."""
import unittest

from monitoring.phi_monitor import chain
from phi_forensics import funding

WALLET = "0x" + "aa" * 20
EXCHANGE = "0xe111180000d2663c0091e4f400237545b87b996b"
RELAY = "0xf70da97812cb96acdf810712aa562db8dfa3dbef"
P1, P2, P3, BIG, CODE = ("0x" + c * 40 for c in "12345")


def move(n, sender, receiver, amount, block=None):
    return {"tx": "0x" + f"{n:064x}", "log_index": n, "block": block or 1000 + n, "ts": 1_700_000_000 + n * 60, "from": sender, "to": receiver,
            "token": chain.USDC_E, "amount_raw": amount}


class Chain:
    def __init__(self, rows, head=10_000_000):
        self.rows, self.asked, self._head = rows, [], head

    def transfers(self, address, direction, from_block=0, to_block=None, tokens=None):
        self.asked.append((address, direction, from_block, to_block))
        key = "to" if direction == "in" else "from"
        rows = [r for r in self.rows if r[key] == address and from_block <= r["block"] <= (to_block if to_block is not None else 10 ** 12)]
        return {"rows": sorted(rows, key=lambda r: (r["block"], r["log_index"])), "from_block": from_block, "to_block": to_block, "calls": 1}

    def head(self):
        return self._head


KINDS = {P1: "key", P2: "key", P3: "key", BIG: "high_volume_key", CODE: "contract"}


def kinds(address, block):
    return {"address": address, "kind": KINDS.get(address, "unknown"), "nonce": 5, **({} if address in KINDS else {"unresolved": "historical_state_unavailable"})}


class CashFlows(unittest.TestCase):
    def test_deposits_and_withdrawals_exclude_trading_legs_and_protocol_contracts(self):
        rows = [move(1, P1, WALLET, 5_000_000_000), move(2, WALLET, EXCHANGE, 40_000_000), move(3, P2, WALLET, 7_000_000),
                move(4, WALLET, RELAY, 4_900_000_000), move(5, "0x" + "0" * 40, WALLET, 9), move(6, WALLET, WALLET, 3)]
        got = funding.cash_flows(Chain(rows), WALLET.upper().replace("0X", "0x"), trading_txs=[rows[2]["tx"].upper().replace("0X", "0x")], kind_reader=kinds)
        # A mint to the wallet outside a trade is collateral arriving from a bridge or the onramp: a deposit whose payer is elsewhere.
        self.assertEqual([(d["counterparty"], d["amount"], d["counterparty_kind"], d.get("payer_not_in_own_transfers", False)) for d in got["deposits"]],
                         [(P1, "5000.000000", "key", False), ("0x" + "0" * 40, "0.000009", "mint", True)])
        self.assertEqual([(w["counterparty"], w["counterparty_kind"], w["counterparty_label"]) for w in got["withdrawals"]],
                         [(RELAY, "labelled_service", "Relay solver")])
        self.assertEqual(got["trading_legs_excluded"], 2)       # the trade transaction, and the payment to the exchange no row lists
        self.assertEqual(got["conversion_legs_excluded"], 2)    # the self transfer, seen from both of its ends
        self.assertEqual((got["trading_contract_transactions_without_activity_row"], got["transactions_through_the_protocol_only"]), (1, 1))
        self.assertEqual(got["totals"], {"deposited": {chain.USDC_E: "5000.000009"}, "withdrawn": {chain.USDC_E: "4900.000000"},
                                         "net_deposited": "5000.000009", "net_withdrawn": "4900.000000",
                                         "net_of_pass_through_transactions": "0.000000"})
        self.assertEqual(got["first_deposit"]["tx"], rows[0]["tx"])
        self.assertEqual(got["scan"]["calls"], 2)

    def test_changing_one_stablecoin_for_another_is_neither_a_deposit_nor_a_withdrawal(self):
        swap_out = {**move(7, WALLET, CODE, 121_109_322_288), "token": chain.USDC}
        swap_in = {**move(7, CODE, WALLET, 121_086_855_280), "log_index": 8}
        got = funding.cash_flows(Chain([move(1, P1, WALLET, 121_109_322_288), swap_out, swap_in, move(9, WALLET, P2, 168_236_525_569)]), WALLET, kind_reader=kinds)
        self.assertEqual(([d["counterparty"] for d in got["deposits"]], [w["counterparty"] for w in got["withdrawals"]]), ([P1], [P2]))
        self.assertEqual((got["collateral_swap_legs_excluded"], got["trading_legs_excluded"]), (2, 0))
        self.assertEqual(got["totals"]["net_of_pass_through_transactions"], "-22.467008")   # what the exchange cost
        self.assertEqual(got["net_collateral_moved_raw"], 121_109_322_288 + 121_086_855_280 - 121_109_322_288 - 168_236_525_569)

    def test_a_counterparty_is_classified_at_the_block_of_its_first_payment(self):
        asked = []

        def reader(address, block):
            asked.append((address, block))
            return {"address": address, "kind": "key", "nonce": 1}

        funding.cash_flows(Chain([move(1, P1, WALLET, 5, block=700), move(2, P1, WALLET, 6, block=900)]), WALLET, kind_reader=reader)
        self.assertEqual(asked, [(P1, 700)])

    def test_an_address_whose_past_state_cannot_be_read_stays_unknown(self):
        got = funding.cash_flows(Chain([move(1, "0x" + "9" * 40, WALLET, 5)]), WALLET, kind_reader=kinds)
        self.assertEqual(got["deposits"][0]["counterparty_kind"], "unknown")
        self.assertEqual(got["counterparties"]["0x" + "9" * 40]["unresolved"], "historical_state_unavailable")

    def test_an_empty_wallet(self):
        got = funding.cash_flows(Chain([]), WALLET, kind_reader=kinds)
        self.assertEqual((got["deposits"], got["withdrawals"], got["first_deposit"]), ([], [], None))
        self.assertEqual(got["totals"], {"deposited": {}, "withdrawn": {}, "net_deposited": "0.000000", "net_withdrawn": "0.000000",
                                         "net_of_pass_through_transactions": "0.000000"})


RESERVE, PUSD, ZERO = "0xc417fd8e9661c0d2120b64a04bb3278c17e99db1", chain.PUSD, "0x" + "0" * 40


def leg(n, index, sender, receiver, amount, token=chain.USDC_E):
    return {**move(n, sender, receiver, amount), "log_index": index, "token": token}


class CollateralForms(unittest.TestCase):
    """The collateral is wrapped on its way in and unwrapped on its way out, sometimes in the same transaction."""

    def flows(self, rows, trading=()):
        return funding.cash_flows(Chain(rows), WALLET, trading_txs=trading, kind_reader=kinds)

    def test_a_deposit_wrapped_in_its_own_transaction_is_a_deposit_from_its_payer(self):
        got = self.flows([leg(1, 1, P1, WALLET, 100_000_000), leg(1, 2, WALLET, RESERVE, 100_000_000), leg(1, 3, ZERO, WALLET, 100_000_000, PUSD)])
        self.assertEqual([(d["counterparty"], d["amount"], d["token"], d["transaction_net"]) for d in got["deposits"]],
                         [(P1, "100.000000", chain.USDC_E, "100.000000")])
        self.assertEqual((got["withdrawals"], got["trading_legs_excluded"], got["totals"]["net_deposited"]), ([], 2, "100.000000"))

    def test_a_withdrawal_unwrapped_before_it_leaves_is_a_withdrawal_to_its_payee(self):
        got = self.flows([leg(2, 1, WALLET, ZERO, 50_000_000, PUSD), leg(2, 2, RESERVE, WALLET, 50_000_000), leg(2, 3, WALLET, P2, 50_000_000)])
        self.assertEqual([(w["counterparty"], w["amount"]) for w in got["withdrawals"]], [(P2, "50.000000")])
        self.assertEqual((got["deposits"], got["totals"]["net_withdrawn"]), ([], "50.000000"))

    def test_collateral_minted_to_the_wallet_is_a_deposit_whose_payer_the_wallet_does_not_show(self):
        got = self.flows([leg(3, 1, ZERO, WALLET, 20_000_000, PUSD)])
        deposit = got["deposits"][0]
        self.assertEqual((deposit["counterparty_kind"], deposit["payer_not_in_own_transfers"], deposit["amount"]), ("mint", True, "20.000000"))
        self.assertEqual(got["transactions_through_the_protocol_only"], 1)

    def test_collateral_sent_to_its_own_contract_is_a_withdrawal_whose_payee_the_wallet_does_not_show(self):
        got = self.flows([leg(4, 1, WALLET, PUSD, 30_000_000, PUSD)])
        withdrawal = got["withdrawals"][0]
        self.assertEqual((withdrawal["counterparty"], withdrawal["payee_not_in_own_transfers"], withdrawal["counterparty_kind"]), (PUSD, True, "protocol"))
        self.assertEqual(got["totals"]["net_withdrawn"], "30.000000")

    def test_a_wrap_alone_brings_nothing_in_and_takes_nothing_out(self):
        got = self.flows([leg(5, 1, WALLET, RESERVE, 10_000_000), leg(5, 2, ZERO, WALLET, 10_000_000, PUSD)])
        self.assertEqual((got["deposits"], got["withdrawals"], got["conversion_legs_excluded"]), ([], [], 2))

    def test_money_from_a_trading_contract_that_no_activity_row_lists_is_not_called_a_deposit(self):
        got = self.flows([leg(6, 1, EXCHANGE, WALLET, 7_000_000, PUSD)])
        self.assertEqual((got["deposits"], got["trading_contract_transactions_without_activity_row"], got["trading_legs_excluded"]), ([], 1, 1))

    def test_a_listed_trade_is_never_funding_whatever_moves_in_it(self):
        rows = [leg(7, 1, P1, WALLET, 9_000_000), leg(7, 2, WALLET, EXCHANGE, 9_000_000)]
        got = self.flows(rows, trading=[rows[0]["tx"]])
        self.assertEqual((got["deposits"], got["withdrawals"], got["trading_legs_excluded"]), ([], [], 2))


class Trace(unittest.TestCase):
    ROWS = [move(10, P1, WALLET, 900_000_000, block=5000), move(8, P2, P1, 950_000_000, block=4000), move(7, BIG, P2, 990_000_000, block=3000),
            move(9, CODE, P1, 5_000_000, block=4500), move(6, P3, P1, 500_000, block=4200), move(5, P3, P2, 77_000_000, block=100)]

    def test_upstream_stops_at_services_and_at_the_hop_limit(self):
        got = funding.trace(Chain(self.ROWS), WALLET, "upstream", at_block=6000, hops=3, look_blocks=3000, kind_reader=kinds)
        self.assertEqual([(e["from"], e["to"], e["hop"]) for e in got["edges"]],
                         [(P1, WALLET, 1), (P2, P1, 2), (CODE, P1, 2), (BIG, P2, 3)])
        self.assertEqual(sorted((s["address"], s["reason"]) for s in got["stops"]), [(BIG, "high_volume_key"), (CODE, "contract")])
        self.assertEqual((got["nodes"][P1]["kind"], got["nodes"][BIG]["kind"]), ("key", "high_volume_key"))
        self.assertIn("does not show", got["limits"]["reading"])

    def test_small_payments_and_payments_outside_the_window_are_not_followed(self):
        got = funding.trace(Chain(self.ROWS), WALLET, "upstream", at_block=6000, hops=3, look_blocks=3000, kind_reader=kinds)
        self.assertNotIn(P3, got["nodes"])                      # 0.50 is under the floor; block 100 is before the window of P2

    def test_the_hop_limit_is_a_stated_stop(self):
        got = funding.trace(Chain(self.ROWS), WALLET, "upstream", at_block=6000, hops=1, look_blocks=3000, kind_reader=kinds)
        self.assertEqual(got["stops"], [{"address": P1, "reason": "hop limit", "hop": 1}])
        self.assertEqual(len(got["edges"]), 1)

    def test_branches_beyond_the_cap_are_counted(self):
        rows = [move(i, "0x" + f"{i:040x}", WALLET, 10_000_000 * i, block=100 + i) for i in range(1, 8)]
        got = funding.trace(Chain(rows), WALLET, "upstream", at_block=500, hops=1, branch=3, look_blocks=1000, kind_reader=lambda a, b: {"address": a, "kind": "key"})
        self.assertEqual(([e["amount"] for e in got["edges"]], got["payments_not_followed"]), (["70.000000", "60.000000", "50.000000"], 4))

    def test_downstream_follows_payees_forward_and_never_asks_past_the_head(self):
        rows = [move(1, WALLET, P1, 800_000_000, block=100), move(2, P1, RELAY, 799_000_000, block=150), move(3, P1, P2, 2_000_000, block=90)]
        fake = Chain(rows, head=160)
        got = funding.trace(fake, WALLET, "downstream", at_block=50, hops=2, look_blocks=1000, kind_reader=kinds)
        self.assertEqual([(e["from"], e["to"]) for e in got["edges"]], [(WALLET, P1), (P1, RELAY)])
        self.assertEqual(got["stops"], [{"address": RELAY, "reason": "Relay solver", "hop": 2}])
        self.assertEqual(fake.asked, [(WALLET, "out", 50, 160), (P1, "out", 100, 160)])

    def test_a_loop_is_walked_once(self):
        rows = [move(1, P1, WALLET, 5_000_000, block=100), move(2, WALLET, P1, 5_000_000, block=90), move(3, P1, P1, 5_000_000, block=80)]
        got = funding.trace(Chain(rows), WALLET, "upstream", at_block=200, hops=4, look_blocks=1000, kind_reader=kinds)
        self.assertEqual(list(got["nodes"]), [P1])

    def test_direction_is_checked(self):
        with self.assertRaises(ValueError):
            funding.trace(Chain([]), WALLET, "sideways", at_block=1)


class PassThrough(unittest.TestCase):
    def test_an_exact_amount_sent_on_within_a_day_is_reported(self):
        deposits = [move(1, P1, WALLET, 9_990_030_000), move(2, P2, WALLET, 5)]
        withdrawals = [move(30, WALLET, P3, 9_990_030_000), move(4000, WALLET, P3, 5)]
        got = funding.pass_throughs(deposits, withdrawals)
        self.assertEqual(got, [{"received": deposits[0]["tx"], "sent": withdrawals[0]["tx"], "amount": "9990.030000", "token": chain.USDC_E,
                                "seconds_between": 29 * 60, "from": P1, "to": P3}])

    def test_a_withdrawal_before_the_deposit_is_not_a_relay(self):
        self.assertEqual(funding.pass_throughs([move(9, P1, WALLET, 7)], [move(3, WALLET, P3, 7)]), [])



A, B, C = WALLET, "0x" + "bb" * 20, "0x" + "cc" * 20
HOUR, DAY = 3600, 86_400


def pay(n, other, units, at, kind="key"):
    """One leg of a cash_flows answer: `units` whole dollars at time `at`, with `other` on the other side."""
    return {**move(n, A, other, units * 1_000_000, block=1000 + at), "ts": 1_700_000_000 + at, "counterparty": other, "counterparty_kind": kind}


def flow(wallet, deposits=(), withdrawals=(), kinds=None):
    return {"wallet": wallet, "deposits": list(deposits), "withdrawals": list(withdrawals),
            "counterparties": {a: {"address": a, "kind": k} for a, k in (kinds or {}).items()}}


class Recycling(unittest.TestCase):
    """Expected answers are worked out by hand from the legs of each case."""

    def found(self, *flows):
        got = funding.recycling(list(flows))
        return [(c["from_wallet"], c["to_wallet"], c["via"], c["grade"], c["explained"], c["seconds_between"]) for c in got["cases"]], got

    def test_a_transfer_between_two_wallets_is_a_demonstrated_transfer(self):
        leg = pay(1, B, 500, 0)
        cases, got = self.found(flow(A, withdrawals=[leg]), flow(B, deposits=[{**leg, "counterparty": A}]))
        self.assertEqual(cases, [(A, B, None, funding.DEMONSTRATED, "500.000000", 0)])
        self.assertEqual((got["cases"][0]["withdrawal"]["tx"], got["cases"][0]["funding"]["tx"]), (leg["tx"], leg["tx"]))

    def test_a_payment_to_another_wallet_in_another_transaction_is_not_that_wallets_funding(self):
        cases, _ = self.found(flow(A, withdrawals=[pay(1, B, 500, 0)]), flow(B, deposits=[pay(2, A, 500, 10)]))
        self.assertEqual(cases, [])

    def test_through_a_personal_key_paid_on_within_the_hour_and_within_one_percent_is_a_tight_path(self):
        sent, got = pay(1, P1, 1000, 0), pay(2, P1, 995, HOUR)
        cases, answer = self.found(flow(A, withdrawals=[sent], kinds={P1: "key"}), flow(B, deposits=[got], kinds={P1: "key"}))
        self.assertEqual(cases, [(A, B, P1, funding.TIGHT, "995.000000", HOUR)])
        self.assertEqual((answer["cases"][0]["withdrawal"]["tx"], answer["cases"][0]["funding"]["tx"]), (sent["tx"], got["tx"]))
        self.assertEqual(answer["rejected_pairs"], {})

    def test_a_service_never_carries_the_relation(self):
        for via, kind in ((RELAY, "labelled_service"), (BIG, "high_volume_key"), (CODE, "contract"), (P3, "unknown")):
            with self.subTest(kind=kind):
                cases, got = self.found(flow(A, withdrawals=[pay(1, via, 1000, 0)], kinds={via: kind}), flow(B, deposits=[pay(2, via, 1000, HOUR)]))
                self.assertEqual((cases, got["rejected_pairs"]), ([], {"through a service": 1}))

    def test_a_key_that_one_wallet_reads_as_a_long_history_key_is_a_service_for_all(self):
        for first, second in (("key", "high_volume_key"), ("high_volume_key", "key")):
            with self.subTest(first=first):
                cases, got = self.found(flow(A, withdrawals=[pay(1, P1, 1000, 0)], kinds={P1: first}),
                                        flow(B, deposits=[pay(2, P1, 1000, HOUR)], kinds={P1: second}))
                self.assertEqual((cases, got["rejected_pairs"]), ([], {"through a service": 1}))

    def test_a_key_that_pays_more_than_ten_wallets_of_the_set_is_a_service(self):
        others = [flow("0x" + f"{i:040x}", deposits=[pay(10 + i, P1, 5, 2 * HOUR)]) for i in range(1, 11)]   # B and ten more: eleven paid
        cases, got = self.found(flow(A, withdrawals=[pay(1, P1, 1000, 0)], kinds={P1: "key"}), flow(B, deposits=[pay(2, P1, 1000, HOUR)]), *others)
        self.assertEqual((cases, got["rejected_pairs"]), ([], {"through a service": 11}))

    def test_a_funding_before_the_withdrawal_is_not_explained_by_it(self):
        cases, got = self.found(flow(A, withdrawals=[pay(2, P1, 1000, HOUR)], kinds={P1: "key"}), flow(B, deposits=[pay(1, P1, 1000, 0)]))
        self.assertEqual((cases, got["rejected_pairs"]), ([], {"funding not after the withdrawal": 1}))

    def test_amounts_far_apart_or_a_long_delay_give_a_loose_path_and_past_thirty_days_none(self):
        far = self.found(flow(A, withdrawals=[pay(1, P1, 1000, 0)], kinds={P1: "key"}), flow(B, deposits=[pay(2, P1, 10, HOUR)]))[0]
        self.assertEqual(far, [(A, B, P1, funding.LOOSE, "10.000000", HOUR)])   # 10 of the 1000 explained, 990 apart
        slow = self.found(flow(A, withdrawals=[pay(1, P1, 1000, 0)], kinds={P1: "key"}), flow(B, deposits=[pay(2, P1, 1000, 2 * DAY)]))[0]
        self.assertEqual(slow, [(A, B, P1, funding.LOOSE, "1000.000000", 2 * DAY)])
        cases, got = self.found(flow(A, withdrawals=[pay(1, P1, 1000, 0)], kinds={P1: "key"}), flow(B, deposits=[pay(2, P1, 1000, 31 * DAY)]))
        self.assertEqual((cases, got["rejected_pairs"]), ([], {"more than thirty days apart": 1}))

    def test_one_withdrawal_never_explains_more_than_its_amount(self):
        sent = flow(A, withdrawals=[pay(1, P1, 100, 0)], kinds={P1: "key"})
        cases, _ = self.found(sent, flow(B, deposits=[pay(2, P1, 60, HOUR)]), flow(C, deposits=[pay(3, P1, 60, 2 * HOUR)]))
        self.assertEqual(cases, [(A, B, P1, funding.LOOSE, "60.000000", HOUR), (A, C, P1, funding.LOOSE, "40.000000", 2 * HOUR)])
        cases, got = self.found(sent, flow(B, deposits=[pay(2, P1, 100, HOUR)]), flow(C, deposits=[pay(3, P1, 100, 2 * HOUR)]))
        self.assertEqual((cases, got["rejected_pairs"]), ([(A, B, P1, funding.TIGHT, "100.000000", HOUR)], {"amount already explained": 1}))

    def test_one_funding_is_never_explained_beyond_its_amount_by_two_withdrawals(self):
        cases, _ = self.found(flow(A, withdrawals=[pay(1, P1, 50, 0)], kinds={P1: "key"}), flow(C, withdrawals=[pay(2, P1, 80, HOUR)]),
                              flow(B, deposits=[pay(3, P1, 100, 2 * HOUR)]))
        # the closer withdrawal (C, an hour before) is taken first; A explains only the 20 left
        self.assertEqual(cases, [(A, B, P1, funding.LOOSE, "20.000000", 2 * HOUR), (C, B, P1, funding.LOOSE, "80.000000", HOUR)])

    def test_money_sent_back_to_the_same_wallet_and_small_payments_are_not_recycling(self):
        self.assertEqual(self.found(flow(A, withdrawals=[pay(1, P1, 100, 0)], deposits=[pay(2, P1, 100, HOUR)], kinds={P1: "key"}))[0], [])
        small = {**pay(2, P1, 0, HOUR), "amount_raw": 999_999}
        self.assertEqual(self.found(flow(A, withdrawals=[pay(1, P1, 100, 0)], kinds={P1: "key"}), flow(B, deposits=[small]))[0], [])

    def test_on_the_answers_of_cash_flows(self):
        rows = [move(1, A, P1, 700_000_000), move(2, P1, B, 700_000_000), move(3, A, B, 50_000_000)]
        flows = [funding.cash_flows(Chain(rows), wallet, kind_reader=kinds) for wallet in (A, B)]
        got = funding.recycling(flows)
        self.assertEqual([(c["grade"], c["via"], c["explained"], c["seconds_between"], c["withdrawal"]["tx"], c["funding"]["tx"]) for c in got["cases"]],
                         [(funding.TIGHT, P1, "700.000000", 60, rows[0]["tx"], rows[1]["tx"]),
                          (funding.DEMONSTRATED, None, "50.000000", 0, rows[2]["tx"], rows[2]["tx"])])


if __name__ == "__main__":
    unittest.main()
