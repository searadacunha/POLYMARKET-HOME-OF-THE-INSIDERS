"""Cash flows of one wallet set next to its trading result: does the money add up?

Every amount is an integer of 1e-6 collateral units, every collateral token at par. Two identities are checked:

    cash:    observed balance == deposited - withdrawn + pass-through net + trading cash + other income
    result:  withdrawn + observed balance + value held - deposited == trading cash + inventory value

Deposits, withdrawals and the pass-through net (transactions that pay and receive outside addresses at once) are those
of `funding.cash_flows`. Trading cash, other income (rewards, rebates, yield) and the inventory value are those of
`ledger.build`. The observed balance is the collateral the wallet holds at the end of the window. The value held is
what the wallet's own outcome-token balances at the end are worth, read apart from the ledger by the caller, at the
prices the ledger used; the left side of the result identity is the economic result implied by cash alone, the right
side the result the ledger reports.

Each residual is split into parts the inputs measure exactly:
  cash residual = (observed balance - net collateral of the scanned transfers)
                + (collateral of the transactions that are not funding - what the ledger books as trading cash and income)
  result difference = cash residual + other income + pass-through net + (value held - ledger inventory value)
and every part that is not zero comes with what the inputs show that can make it. Nothing is forced to close.

A closure shows that two reconstructions agree within the tolerance: the split of the collateral transfers into funding
and trading, and the ledger's books. It does not show where the deposits came from or who controls the wallet, that
the prices are right (both sides use the same), or that no two errors offset. A gift of outcome tokens booked by the
ledger as a transfer at no cost moves both sides alike and is not seen.
"""
from collections import Counter
from fractions import Fraction

from .ledger import GROSS, UNCONFIRMED, UNIT

CENT = 10_000


def _raw(text):
    """A six-decimal string of the package as exact units."""
    return int(Fraction(text) * UNIT)


def _counted(pairs):
    """The texts whose count is not zero, each led by its count."""
    return [f"{count} {text}" for count, text in pairs if count]


def _signs(flows, built):
    """{part: [what the inputs show that can make it]}."""
    flags = Counter(f for m in built["markets"] for f in m["flags"])
    chain = built.get("chain") or {}
    booking = _counted((
        (flows["trading_contract_transactions_without_activity_row"], "transactions moved collateral with trading contracts without an "
         "activity row: kept out of funding, booked by the ledger only when they move outcome tokens"),
        (chain.get("chain_only_transactions_not_placed", 0), "transactions without an activity row moved outcome tokens and were placed in no market"),
        (chain.get("rows_without_chain_record", 0), "activity rows have no transfer in the chain read and keep their API amounts"),
        (flags[UNCONFIRMED], "markets keep API amounts the chain does not confirm"),
        (flags[GROSS], "markets carry API amounts, which can differ from the transfers by a fee"),
        (sum(built["unknown_row_types"].values()), "activity rows of a type the ledger does not book")))
    short = sum(1 for m in built["markets"] if any(_raw(s["held_with_sets"]) < 0 for s in m["shares"]))
    holding = _counted((
        (short, "markets where the ledger holds fewer than zero shares of an outcome: shares left that the rows never showed "
                "arriving (received outside a trade, or a fee taken in shares)"),
        (built["totals"]["markets_not_valued"], "markets with inventory the ledger does not value: they count zero in its result")))
    holding += [f"{count} markets flagged {flag}" for flag, count in sorted(flags.items())]
    stated = [f"the ledger states: {limit}" for limit in built.get("limits", [])]   # investigate.wallet_ledger adds them, ledger.build does not
    booking, holding = booking + stated, holding + stated
    return {"collateral_the_scanned_transfers_do_not_explain": ["a balance held before the scan began, or a transfer the scan missed"],
            "non_funding_collateral_the_ledger_does_not_book": booking,
            "other_income": [f"{kind}: {value}" for kind, value in built["totals"]["other_income"].items()],
            "pass_through_net": [f"{flows['collateral_swap_legs_excluded']} collateral legs of transactions that received from and paid "
                                 "outside addresses at once"],
            "holdings_difference": holding}


def reconcile(flows, built, balance, held_value, tolerance=CENT):
    """Both identities with their terms, residuals, closures and the parts that make each residual.

    flows: the answer of `funding.cash_flows` over the window; built: `ledger.build` over the same window; balance: the
    collateral held at its end; held_value: the value of the outcome tokens held then, or None when it is not known (the
    result identity is then not evaluated). The ledger result counts markets it does not value at zero, and says so.
    An explanation whose `shown_by` is empty is a part that nothing in the inputs accounts for.
    """
    deposited, withdrawn = _raw(flows["totals"]["net_deposited"]), _raw(flows["totals"]["net_withdrawn"])
    passed, moved = _raw(flows["totals"]["net_of_pass_through_transactions"]), flows["net_collateral_moved_raw"]
    totals = built["totals"]
    cash, income, inventory = _raw(totals["trading_cash"]), sum(map(_raw, totals["other_income"].values())), _raw(totals["inventory_value_known"])
    implied = deposited - withdrawn + passed + cash + income
    residual = balance - implied
    cash_parts = {"collateral_the_scanned_transfers_do_not_explain": balance - moved,
                  "non_funding_collateral_the_ledger_does_not_book": moved - (deposited - withdrawn + passed) - (cash + income)}
    out = {"tolerance": tolerance,
           "cash": {"deposited": deposited, "withdrawn": withdrawn, "net_funding": deposited - withdrawn, "pass_through_net": passed,
                    "trading_cash": cash, "other_income": income, "implied_balance": implied, "observed_balance": balance,
                    "residual": residual, "closes": abs(residual) <= tolerance, "parts": cash_parts},
           "result": {"cash_implied": None, "value_held": held_value, "ledger_result": cash + inventory, "ledger_inventory_value": inventory,
                      "ledger_complete": totals["net_is_complete"], "difference": None, "closes": None, "parts": None}}
    result_parts = {}
    if held_value is not None:
        implied_result = withdrawn + balance + held_value - deposited
        result_parts = {"cash_residual": residual, "other_income": income, "pass_through_net": passed, "holdings_difference": held_value - inventory}
        difference = implied_result - (cash + inventory)
        out["result"].update(cash_implied=implied_result, difference=difference, closes=abs(difference) <= tolerance, parts=result_parts)
    signs, explained = _signs(flows, built), []
    for identity, parts in (("cash", cash_parts), ("result", result_parts)):
        if out[identity]["closes"] is False:
            explained += [{"identity": identity, "part": part, "amount": value, "shown_by": signs.get(part, ["the cash residual above"])}
                          for part, value in parts.items() if value]
    out["explanations"] = explained
    return out
