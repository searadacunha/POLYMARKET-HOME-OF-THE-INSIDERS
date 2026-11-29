"""The P&L methods compared, each a function from the archived inputs of one account to {market: result}.

A result is {"net": Fraction or None, "flags": [..], "inventory": {outcome name: units}} where net is the trading
result of the market (cash plus the value of what is still held), None when the method does not state one.

  phi_api, phi_exact   the shipped investigate.wallet_ledger of phi_forensics, through the replay sources.
  ref_taker            cash flow of the fills the trades endpoint returns by default (taker fills only), inventory at payout.
  ref_fills            the same with maker fills included.
  ref_cash             signed cash of every activity row (buys and splits out, sells, merges and redemptions in), nothing for
                       what is still held.
  ref_cash_payout      ref_cash plus the shares the activity rows leave, at the catalogue payout: a careful simple tracker.

The four reference methods are written here from their one-line definition. They stand for what a simple tracker
computes and are not the code of any project.
"""
import json
from collections import defaultdict
from fractions import Fraction

from phi_forensics import investigate, ledger

from replay import Replay


def _phi(study, account, exact):
    replay = Replay(study, account)
    built = investigate.wallet_ledger(replay, account, exact=exact, max_rows=10 ** 9, block_at=replay.block_at, valuation_cap=None)
    out = {}
    for m in built["markets"]:
        inventory = {s["outcome"]: ledger.units(s["held_with_sets"]) for s in m["shares"]}
        out[m["condition_id"]] = {"net": None if m["net"] is None else Fraction(m["net"]), "flags": m["flags"], "inventory": inventory,
                                  "sets": ledger.units(m["complete_sets"])}
    return out, {"chain": built["chain"], "unknown_row_types": built["unknown_row_types"], "limits": built["limits"]}


def phi_api(study, account):
    return _phi(study, account, False)


def phi_exact(study, account):
    return _phi(study, account, True)


def _payouts(replay, conditions):
    quotes, _ = investigate.catalogue_prices(replay, sorted(conditions))
    return {c: q["prices"] for c, q in quotes.items() if q["source"].startswith("RESOLUTION")}


def _fills(study, account, table):
    replay = Replay(study, account)
    cash, held, names = defaultdict(Fraction), defaultdict(lambda: defaultdict(int)), {}
    for r in replay.api[table]["rows"]:
        size, sign = ledger.units(r["size"]), 1 if r["side"] == "BUY" else -1
        cash[r["condition_id"]] -= sign * size * Fraction(str(r["price"]))
        held[r["condition_id"]][r["outcome_index"]] += sign * size
        names[(r["condition_id"], r["outcome_index"])] = r.get("outcome")
    payouts = _payouts(replay, cash)
    out = {}
    for market in cash:
        left = {i: q for i, q in held[market].items() if q}
        if left and market not in payouts:
            net = None
        else:
            net = (cash[market] + sum(q * payouts[market].get(i, 0) for i, q in left.items())) / ledger.UNIT
        out[market] = {"net": net, "flags": [], "inventory": {names[(market, i)]: q for i, q in left.items()}, "sets": 0}
    return out, {}


def ref_taker(study, account):
    return _fills(study, account, "trades_taker")


def ref_fills(study, account):
    return _fills(study, account, "trades_all")


def ref_cash(study, account):
    replay = Replay(study, account)
    cash = defaultdict(int)
    for r in replay.api["activity"]["rows"]:
        kind, amount = r.get("type"), ledger.units(r.get("usdc_size") or 0)
        if kind == "TRADE":
            cash[r["condition_id"]] += amount if r.get("side") == "SELL" else -amount
        elif kind == "SPLIT":
            cash[r["condition_id"]] -= amount
        elif kind in ("MERGE", "REDEEM"):
            cash[r["condition_id"]] += amount
    return {market: {"net": Fraction(value, ledger.UNIT), "flags": [], "inventory": {}, "sets": 0} for market, value in cash.items()}, {}


def ref_cash_payout(study, account):
    replay = Replay(study, account)
    cash, held = defaultdict(int), defaultdict(lambda: defaultdict(int))
    for r in replay.api["activity"]["rows"]:
        kind, market = r.get("type"), r.get("condition_id")
        amount, size = ledger.units(r.get("usdc_size") or 0), ledger.units(r.get("size") or 0)
        if not market:
            continue
        if kind == "TRADE":
            sign = 1 if r.get("side") == "BUY" else -1
            cash[market] -= sign * amount
            held[market][r.get("outcome_index")] += sign * size
        elif kind in ("SPLIT", "MERGE"):   # one share of each of the two outcomes for one unit, or back
            sign = 1 if kind == "SPLIT" else -1
            cash[market] -= sign * amount
            for index in (0, 1):
                held[market][index] += sign * size
        elif kind == "REDEEM":             # a redemption closes the position
            cash[market] += amount
            held[market].clear()
    payouts = _payouts(replay, cash)
    out = {}
    for market, value in cash.items():
        left = {i: q for i, q in held[market].items() if q}
        names = json.loads((replay.catalogue["markets"].get(market.lower()) or {}).get("outcomes") or "[]")
        net = None if left and market not in payouts else (value + sum(q * payouts[market].get(i, 0) for i, q in left.items())) / ledger.UNIT
        out[market] = {"net": net, "flags": [], "sets": 0,
                       "inventory": {(names[i] if isinstance(i, int) and i < len(names) else f"outcome {i}"): q for i, q in left.items()}}
    return out, {}


METHODS = {"phi_api": phi_api, "phi_exact": phi_exact, "ref_taker": ref_taker, "ref_fills": ref_fills, "ref_cash": ref_cash,
           "ref_cash_payout": ref_cash_payout}
