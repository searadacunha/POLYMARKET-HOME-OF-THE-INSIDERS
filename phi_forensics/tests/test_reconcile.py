"""reconcile.reconcile on wallets whose answers are computed by hand, the inputs built by funding.cash_flows and ledger.build."""
import unittest
from fractions import Fraction

from phi_forensics import funding, ledger
from phi_forensics.reconcile import reconcile

WALLET, PAYER, PAYEE, OTHER = "0x" + "a" * 40, "0x" + "b" * 40, "0x" + "c" * 40, "0x" + "d" * 40
EXCHANGE = "0xe111180000d2663c0091e4f400237545b87b996b"   # CTF Exchange (2026), a protocol contract of the registry
USDC = "0x2791bca1f2de4661ed88a30c99a7a9449aa84174"
A, B, C = "0x" + "1" * 64, "0x" + "2" * 64, "0x" + "3" * 64
M = 1_000_000


class Transfers:
    """The collateral transfers of one wallet, answered from a list."""

    def __init__(self, rows):
        self.rows = rows

    def transfers(self, address, direction, from_block=0, to_block=None):
        side = "to" if direction == "in" else "from"
        return {"rows": [r for r in self.rows if r[side] == address], "from_block": from_block, "to_block": to_block, "calls": 0}


def pay(tx, block, payer, payee, raw):
    return {"tx": tx, "log_index": 0, "block": block, "ts": 1_000 + block, "from": payer, "to": payee, "token": USDC, "amount_raw": raw}


def trade(tx, block, side, condition, token, size, cash):
    return {"type": "TRADE", "side": side, "condition_id": condition, "token_id": token, "size": size, "usdc_size": cash,
            "outcome": "Yes", "outcome_index": 0, "timestamp": 1_000 + block, "transaction_hash": tx}


# The base wallet: deposits 100, buys 50 Yes of A for 20 and redeems them for 50 (A resolved Yes), buys 100 Yes of B
# for 30 (B open, marked 0.25), withdraws 60. Balance 100 - 20 + 50 - 30 - 60 = 40. Value held 100 x 0.25 = 25.
# Result by market: A +30, B -5, so 25; by cash: 60 + 40 + 25 - 100 = 25.
BASE_TRANSFERS = [pay("d1", 1, PAYER, WALLET, 100 * M), pay("t1", 2, WALLET, EXCHANGE, 20 * M), pay("r1", 3, EXCHANGE, WALLET, 50 * M),
                  pay("t2", 4, WALLET, EXCHANGE, 30 * M), pay("w1", 5, WALLET, PAYEE, 60 * M)]
BASE_ROWS = [trade("t1", 2, "BUY", A, "11", 50, 20),
             {"type": "REDEEM", "condition_id": A, "size": 50, "usdc_size": 50, "timestamp": 1_003, "transaction_hash": "r1"},
             trade("t2", 4, "BUY", B, "21", 100, 30)]
MARK = {B: {"prices": {0: Fraction(1, 4)}, "source": "MARK"}}


def key(address, block):
    return {"kind": "key", "nonce": 1}


def inputs(transfers, rows, trading=None, prices=MARK):
    """(flows, built) for the wallet; trading defaults to the transactions of its activity rows, as wallet_funding passes them."""
    trading = {r["transaction_hash"] for r in rows} if trading is None else trading
    return funding.cash_flows(Transfers(transfers), WALLET, trading, kind_reader=key), ledger.build(rows, prices)


def plain(deposited, withdrawn, cash, inventory="0", income=None, passed="0", moved=None):
    """The fields reconcile reads, as cash_flows and ledger.build write them, for amounts given in units."""
    flows = {"totals": {"net_deposited": ledger.amount(deposited), "net_withdrawn": ledger.amount(withdrawn),
                        "net_of_pass_through_transactions": passed},
             "net_collateral_moved_raw": deposited - withdrawn + cash if moved is None else moved,
             "trading_contract_transactions_without_activity_row": 0, "collateral_swap_legs_excluded": 0}
    built = {"markets": [], "unknown_row_types": {}, "chain": None,
             "totals": {"trading_cash": ledger.amount(cash), "inventory_value_known": inventory, "other_income": income or {},
                        "markets_not_valued": 0, "net_is_complete": True}}
    return flows, built


class Base(unittest.TestCase):
    def check(self, answer):
        """The parts of each residual add up to it: a decomposition that loses money would hide it."""
        cash = answer["cash"]
        self.assertEqual(sum(cash["parts"].values()), cash["residual"])
        if answer["result"]["parts"] is not None:
            self.assertEqual(sum(answer["result"]["parts"].values()), answer["result"]["difference"])
        return answer

    def parts(self, answer):
        return {(e["identity"], e["part"]): e["amount"] for e in answer["explanations"]}


class TestClosingWallet(Base):
    def test_deposit_two_markets_and_withdrawal_close_on_both_identities(self):
        answer = self.check(reconcile(*inputs(BASE_TRANSFERS, BASE_ROWS), 40 * M, 25 * M))
        self.assertEqual(answer["cash"], {
            "deposited": 100 * M, "withdrawn": 60 * M, "net_funding": 40 * M, "pass_through_net": 0, "trading_cash": 0, "other_income": 0,
            "implied_balance": 40 * M, "observed_balance": 40 * M, "residual": 0, "closes": True,
            "parts": {"collateral_the_scanned_transfers_do_not_explain": 0, "non_funding_collateral_the_ledger_does_not_book": 0}})
        result = answer["result"]
        self.assertEqual((result["cash_implied"], result["ledger_result"], result["ledger_inventory_value"], result["difference"], result["closes"]),
                         (25 * M, 25 * M, 25 * M, 0, True))
        self.assertEqual(answer["explanations"], [])

    def test_empty_wallet_closes_at_zero(self):
        answer = self.check(reconcile(*inputs([], []), 0, 0))
        self.assertEqual((answer["cash"]["implied_balance"], answer["cash"]["residual"], answer["cash"]["closes"]), (0, 0, True))
        self.assertEqual((answer["result"]["cash_implied"], answer["result"]["ledger_result"], answer["result"]["closes"]), (0, 0, True))
        self.assertEqual(answer["explanations"], [])

    def test_unknown_value_held_leaves_the_result_identity_unevaluated(self):
        answer = reconcile(*inputs(BASE_TRANSFERS, BASE_ROWS), 40 * M, None)
        self.assertTrue(answer["cash"]["closes"])
        self.assertEqual((answer["result"]["cash_implied"], answer["result"]["difference"], answer["result"]["closes"]), (None, None, None))


class TestMissingWithdrawal(Base):
    def test_withdrawal_taken_for_a_trading_leg_leaves_minus_its_amount_on_both_identities(self):
        trading = {r["transaction_hash"] for r in BASE_ROWS} | {"w1"}
        answer = self.check(reconcile(*inputs(BASE_TRANSFERS, BASE_ROWS, trading), 40 * M, 25 * M))
        self.assertEqual((answer["cash"]["withdrawn"], answer["cash"]["implied_balance"], answer["cash"]["residual"]), (0, 100 * M, -60 * M))
        self.assertEqual((answer["result"]["cash_implied"], answer["result"]["difference"]), (-35 * M, -60 * M))
        self.assertEqual((answer["cash"]["closes"], answer["result"]["closes"]), (False, False))
        # the scan holds the withdrawal, so the gap is collateral the flows left out and the ledger does not book
        self.assertEqual(self.parts(answer), {("cash", "non_funding_collateral_the_ledger_does_not_book"): -60 * M,
                                              ("result", "cash_residual"): -60 * M})

    def test_withdrawal_missing_from_the_scan_is_collateral_the_transfers_do_not_explain(self):
        scanned = [t for t in BASE_TRANSFERS if t["tx"] != "w1"]
        answer = self.check(reconcile(*inputs(scanned, BASE_ROWS), 40 * M, 25 * M))
        self.assertEqual(answer["cash"]["residual"], -60 * M)
        self.assertEqual(self.parts(answer), {("cash", "collateral_the_scanned_transfers_do_not_explain"): -60 * M,
                                              ("result", "cash_residual"): -60 * M})


class TestTokensReceivedOutsideATrade(Base):
    # 40 Yes of C arrive from another wallet without payment (g1), then are sold for 20 (s1). C resolved Yes.
    ROWS = [trade("s1", 2, "SELL", C, "31", 40, 20)]
    TRANSFERS = [pay("s1", 2, EXCHANGE, WALLET, 20 * M)]
    PAYOUT = {C: {"prices": {0: 1}, "source": "RESOLUTION"}}

    def test_api_ledger_closes_on_cash_and_shows_the_received_tokens_in_the_result(self):
        answer = self.check(reconcile(*inputs(self.TRANSFERS, self.ROWS, prices=self.PAYOUT), 20 * M, 0))
        self.assertEqual((answer["cash"]["residual"], answer["cash"]["closes"]), (0, True))
        # the ledger sold 40 shares it never saw arrive: -40 held, worth -40 at the payout; the chain holds nothing
        self.assertEqual((answer["result"]["cash_implied"], answer["result"]["ledger_result"], answer["result"]["difference"]),
                         (20 * M, -20 * M, 40 * M))
        self.assertEqual(self.parts(answer), {("result", "holdings_difference"): 40 * M})
        shown = answer["explanations"][0]["shown_by"]
        self.assertTrue(any(s.startswith("1 markets where the ledger holds fewer than zero shares") for s in shown), shown)

    def test_exact_ledger_books_the_gift_at_no_cost_and_neither_identity_sees_it(self):
        tokens_in = [{"tx": "g1", "token_id": "31", "amount_raw": 40 * M, "ts": 1_001}]
        tokens_out = [{"tx": "s1", "token_id": "31", "amount_raw": 40 * M, "ts": 1_002}]
        deltas = ledger.chain_deltas(self.TRANSFERS, [], tokens_in, tokens_out)
        homes = {"31": {"condition_id": C, "outcome_index": 0, "outcome": "Yes", "title": ""}}
        built = ledger.build(self.ROWS, self.PAYOUT, chain=deltas, token_markets=homes)
        flows = funding.cash_flows(Transfers(self.TRANSFERS), WALLET, {"s1", "g1"}, kind_reader=key)
        answer = self.check(reconcile(flows, built, 20 * M, 0))
        self.assertEqual((answer["cash"]["closes"], answer["result"]["closes"], answer["result"]["ledger_result"]), (True, True, 20 * M))
        self.assertIn(ledger.CHAIN_ONLY, built["markets"][0]["flags"])   # the only trace of the gift: a stated limit


class TestOtherCash(Base):
    def test_reward_closes_the_cash_identity_and_is_the_whole_result_difference(self):
        rows = BASE_ROWS + [{"type": "REWARD", "usdc_size": 5, "timestamp": 1_006, "transaction_hash": "rw1"}]
        transfers = BASE_TRANSFERS + [pay("rw1", 6, OTHER, WALLET, 5 * M)]
        answer = self.check(reconcile(*inputs(transfers, rows), 45 * M, 25 * M))
        self.assertEqual((answer["cash"]["other_income"], answer["cash"]["residual"], answer["cash"]["closes"]), (5 * M, 0, True))
        self.assertEqual((answer["result"]["cash_implied"], answer["result"]["difference"]), (30 * M, 5 * M))
        self.assertEqual(answer["explanations"], [{"identity": "result", "part": "other_income", "amount": 5 * M, "shown_by": ["REWARD: 5.000000"]}])

    def test_collateral_from_a_trading_contract_without_activity_row_is_left_unbooked_and_named(self):
        transfers = BASE_TRANSFERS + [pay("x1", 6, EXCHANGE, WALLET, 7 * M)]
        answer = self.check(reconcile(*inputs(transfers, BASE_ROWS), 47 * M, 25 * M))
        self.assertEqual((answer["cash"]["net_funding"], answer["cash"]["residual"], answer["result"]["difference"]), (40 * M, 7 * M, 7 * M))
        entry = answer["explanations"][0]
        self.assertEqual((entry["part"], entry["amount"]), ("non_funding_collateral_the_ledger_does_not_book", 7 * M))
        self.assertTrue(entry["shown_by"][0].startswith("1 transactions moved collateral with trading contracts without an activity row"))

    def test_pass_through_closes_cash_and_appears_in_the_result(self):
        # one transaction receives 10 from one key and pays 9 to another: neither deposit nor withdrawal, 1 stays
        transfers = BASE_TRANSFERS + [pay("p1", 6, PAYER, WALLET, 10 * M), {**pay("p1", 6, WALLET, OTHER, 9 * M), "log_index": 1}]
        answer = self.check(reconcile(*inputs(transfers, BASE_ROWS), 41 * M, 25 * M))
        self.assertEqual((answer["cash"]["pass_through_net"], answer["cash"]["residual"], answer["result"]["difference"]), (1 * M, 0, 1 * M))
        self.assertEqual(self.parts(answer), {("result", "pass_through_net"): 1 * M})

    def test_market_the_ledger_does_not_value_is_the_holdings_difference(self):
        answer = self.check(reconcile(*inputs(BASE_TRANSFERS, BASE_ROWS, prices={}), 40 * M, 25 * M))
        self.assertTrue(answer["cash"]["closes"])
        self.assertEqual((answer["result"]["ledger_complete"], answer["result"]["ledger_result"], answer["result"]["difference"]), (False, 0, 25 * M))
        shown = answer["explanations"][0]["shown_by"]
        self.assertIn("1 markets with inventory the ledger does not value: they count zero in its result", shown)


class TestExactness(Base):
    def test_amounts_near_1e12_close_exactly_where_float_sums_do_not(self):
        deposited, withdrawn, cash = 1_055_195_912_693, 137_640_125_380, -36_019_584_964
        balance = 881_536_202_349   # deposited - withdrawn + cash
        self.assertNotEqual(deposited / 1e6 - withdrawn / 1e6 + cash / 1e6, balance / 1e6)   # the case defeats float dollars
        answer = self.check(reconcile(*plain(deposited, withdrawn, cash), balance, 0, tolerance=0))
        self.assertEqual((answer["cash"]["residual"], answer["cash"]["closes"], answer["result"]["difference"]), (0, True, 0))
        off = reconcile(*plain(deposited, withdrawn, cash), balance + 1, 0, tolerance=0)
        self.assertEqual((off["cash"]["residual"], off["cash"]["closes"]), (1, False))

    def test_limits_the_ledger_states_are_given_for_a_gap(self):
        # the wallet_ledger of a silent wallet reads the chain only so far: tokens it sent later stay in the ledger
        flows, built = plain(0, 0, -20 * M, inventory="30", moved=20 * M)
        built["limits"] = ["the chain was read up to block 9"]
        answer = self.check(reconcile(flows, built, 20 * M, 0))
        self.assertEqual(answer["cash"]["residual"], 40 * M)
        self.assertEqual(self.parts(answer), {("cash", "non_funding_collateral_the_ledger_does_not_book"): 40 * M,
                                              ("result", "cash_residual"): 40 * M, ("result", "holdings_difference"): -30 * M})
        self.assertIn("the ledger states: the chain was read up to block 9", answer["explanations"][0]["shown_by"])
        self.assertIn("the ledger states: the chain was read up to block 9", answer["explanations"][2]["shown_by"])

    def test_default_tolerance_is_one_cent(self):
        self.assertTrue(reconcile(*plain(100 * M, 0, 0), 100 * M + 10_000, None)["cash"]["closes"])
        self.assertFalse(reconcile(*plain(100 * M, 0, 0), 100 * M + 10_001, None)["cash"]["closes"])


if __name__ == "__main__":
    unittest.main()
