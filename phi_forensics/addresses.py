"""Whether one address behaves as the deposit address a service gave to one customer, or as a shared wallet.

In funding tracing the two are opposite. A shared collector or hot wallet links nobody: hundreds of unrelated people pay
it or are paid by it. A single-customer deposit address identifies one account at the service: the service gave it to
one customer, and it forwards what it receives to a collector of the service, which collects from many such addresses.

Pure functions over plain transfer rows {tx, log_index, ts, block, token, amount_raw, from, to}; nothing here reads a
network and no label is used. Amounts stay raw integers of each token's own unit.
"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from fractions import Fraction
from statistics import median

from .cluster import MAX_PERSONAL_FANOUT
from .funding import TIGHT_SECONDS, TIGHT_SHARE
from .identity import identity


def _collected(collects, address):
    """Fan-in of `address` in `collects`.

    Keys are compared with `identity` only. An exact key is required: there is
    no case-insensitive fallback. Two Base58 identifiers that differ only by
    case remain distinct. A historical map that lowercased Base58 keys will
    not resolve a mixed-case lookup; that typography loss stays on the archive
    and is not repaired by a join. 0x-hex keys still match across case because
    `identity` lowercases them before the lookup.
    """
    if collects is None:
        return None
    return collects.get(identity(address))


DEPOSIT, SHARED, NOT_SHOWN = "SINGLE_CUSTOMER_DEPOSIT_ADDRESS", "SHARED_COLLECTOR_OR_HOT_WALLET", "NOT_SHOWN"
# Shared from this many distinct senders or recipients: the changenow-outflows plan calls a payout wallet one that pays
# at least 50 recipients, and the most senders the repository saw on a deposit address is 26 (changenow-proof F-012).
MANY = 50
# A deposit address pays few destinations: no more than the fan-out under which cluster.py still calls a key personal.
MAX_DESTINATIONS = MAX_PERSONAL_FANOUT
# Forwarded means paid on within one percent, the tolerance funding.py uses for a tight path.
FORWARD_SHARE = 1 - Fraction(str(TIGHT_SHARE))
# A gas top-up is a receipt followed within a day by a payment in another token (Bybit's distributor, iran-solana N2).
GAS_SECONDS = TIGHT_SECONDS


def protocol_contract_addresses():
    """Lowercase addresses of the pre-existing protocol contract registry (sourced 2026-11-23).

    Loaded from `phi_forensics.registry.protocol_contracts`, itself
    `phi_forensics/data/protocol_contracts.json`, generated from
    `investigations/data-completion-20261123/results/contract_semantics.json`.
    Callers may pass this set as `contracts` to `classify` and `features`. Those
    functions do not apply it by default, so existing answers stay unchanged.
    """
    from .registry import protocol_contracts
    return frozenset(protocol_contracts())


def exclude_contracts(collects, contracts):
    """Copy of `collects` without `contracts`.

    The documented way to tell a deposit address from a wallet that pays an
    exchange or pool contract: a caller who knows which destinations are
    contracts leaves them out of `collects`.
    """
    skip = {identity(c) for c in contracts}
    return {address: n for address, n in collects.items() if identity(address) not in skip}


def fan_in(rows):
    """{receiver: number of distinct senders} over the rows, the measure of how many addresses a destination collects from."""
    senders = defaultdict(set)
    for row in rows:
        senders[identity(row["to"])].add(identity(row["from"]))
    return {address: len(found) for address, found in senders.items()}


def _own(address, rows):
    """Receipts and payments of the address, each log once, self-transfers left out."""
    seen, got, sent = set(), [], []
    for row in rows:
        log_id = (row["tx"], row.get("log_index"))
        sender, receiver = identity(row["from"]), identity(row["to"])
        if log_id in seen or sender == receiver:
            continue
        seen.add(log_id)
        if receiver == address:
            got.append(row)
        elif sender == address:
            sent.append(row)
    return got, sent


def _payment_times(sent):
    """{token: sorted times of the payments in that token}."""
    times = defaultdict(list)
    for row in sent:
        times[row["token"]].append(row["ts"])
    return {token: sorted(found) for token, found in times.items()}


def _gas_payers(got, times):
    """Senders each of whose payments is followed within GAS_SECONDS by a payment of another token."""
    def topped_up(row):
        return any(token != row["token"] and bisect_right(found, row["ts"] + GAS_SECONDS) > bisect_left(found, row["ts"])
                   for token, found in times.items())

    payers = defaultdict(list)
    for row in got:
        payers[identity(row["from"])].append(row)
    return sorted(sender for sender, rows in payers.items() if all(map(topped_up, rows)))


def _delays(got, times):
    """Seconds from each receipt to the first later payment of the same token, and how many receipts no payment follows."""
    waits = []
    for row in got:
        found = times.get(row["token"], [])
        at = bisect_left(found, row["ts"])
        if at < len(found):
            waits.append(found[at] - row["ts"])
    return {"median": median(waits) if waits else None, "max": max(waits) if waits else None,
            "receipts_not_followed": len(got) - len(waits)}


def features(address, rows, collects=None, contracts=None):
    """Measured behaviour of one address from its own rows and, when given, the fan-in of the addresses it pays.

    collects: {destination: distinct senders}, keys in the form `identity` / `fan_in` give over each destination's own history.
    contracts: optional iterable of addresses that must not be treated as collectors, even when they appear in
      `collects` with many senders (an exchange, CTF, adapter or collateral contract). A personal wallet that
      empties itself into such a contract cannot be told apart from a deposit address by rows; the caller who
      knows the destinations are contracts leaves them out of the collector test. Default None: no address is
      excluded, so existing answers stay unchanged.
    """
    address = identity(address)
    excluded = {identity(c) for c in contracts} if contracts is not None else set()
    # 0x-hex keys are folded by identity; Base58 keys stay distinct spellings.
    if collects is not None:
        collects = {identity(k): v for k, v in collects.items()}
    got, sent = _own(address, rows)
    timed = all("ts" in r for r in got + sent)
    times = _payment_times(sent) if timed else None
    gas = _gas_payers(got, times) if timed else None
    tokens = defaultdict(lambda: {"received_raw": 0, "sent_raw": 0, "to_collectors_raw": 0, "gas_only": True})
    for row in got:
        tokens[row["token"]]["received_raw"] += row["amount_raw"]
        tokens[row["token"]]["gas_only"] &= identity(row["from"]) in (gas or ())
    destinations = defaultdict(lambda: {"paid_raw": defaultdict(int)})
    for row in sent:
        to = identity(row["to"])
        destinations[to]["paid_raw"][row["token"]] += row["amount_raw"]
        tokens[row["token"]]["sent_raw"] += row["amount_raw"]
        if collects is not None and (_collected(collects, to) or 0) >= MANY and to not in excluded:
            tokens[row["token"]]["to_collectors_raw"] += row["amount_raw"]
    for token in tokens.values():
        token["kept_raw"] = token["received_raw"] - token["sent_raw"]
        token["forwarded_share"] = float(Fraction(token["sent_raw"], token["received_raw"])) if token["received_raw"] else None
    for to, info in destinations.items():
        info["paid_raw"] = dict(info["paid_raw"])
        info["collects_from"] = None if collects is None else _collected(collects, to)
        if contracts is not None:
            info["known_contract"] = to in excluded
    return {"receipts": len(got), "payments": len(sent), "senders": len({identity(r["from"]) for r in got}),
            "recipients": len(destinations), "gas_payers": gas, "tokens": dict(tokens), "destinations": dict(destinations),
            "delay_seconds": _delays(got, times) if timed else None}


def classify(address, rows, collects=None, contracts=None):
    """{kind, rule, features} for one address: a single-customer deposit address, a shared wallet, or neither shown.

    rows: every transfer of the address in the tokens studied, over a window the caller states. Each row needs `ts`
      (seconds) for the delays and the gas top-ups to be measured; without it they are reported as None.
    collects: {destination: distinct senders} measured on the destinations' own histories (see `fan_in`). Without it
      no address is called a deposit address, because what decides is where the money goes.
    contracts: optional iterable of known contract addresses; payments to them do not count as payments to collectors
      (see `features`). Default None: no exclusion.

    The rules, in order:
      1. At least MANY distinct senders, or MANY distinct recipients: SHARED. An address that unrelated people pay, or
         that pays unrelated people, in such numbers links none of them.
      2. Fewer than one receipt and one payment: NOT_SHOWN. A deposit address needs both to be seen.
      3. More than MAX_DESTINATIONS recipients: NOT_SHOWN.
      4. A token received, other than by gas top-ups only, of which less than FORWARD_SHARE was paid on: NOT_SHOWN.
         A payment of more than the rows show received means the history is incomplete: NOT_SHOWN as well.
      5. Less than FORWARD_SHARE of any such token paid to destinations that collect from MANY senders: NOT_SHOWN.
      6. Otherwise: DEPOSIT.
    The delay between a receipt and its forwarding is reported, never decisive: forwarding within minutes is common
    among personal wallets as well (changenow-proof F-014, 18 of 57 recipients of one hot wallet).

    What the classification does not show:
      - A deposit address identifies an account at a service, not a person. Anyone can pay it, so its senders are not
        its holder, and only the service knows the holder.
      - A service can reuse an address, or give one to a customer who shares it: the reading holds for the rows given.
      - A personal wallet that forwards everything to one exchange deposit address looks the same from its own side.
        The destination tells them apart: a deposit address collects from few senders, so such a wallet fails rule 5.
        A personal wallet that empties itself straight into a wallet or contract that many pay directly (a swap
        service's pay-in wallet, an exchange or pool contract) cannot be told apart from a deposit address by rows.
        A caller who knows which destinations are contracts passes them as `contracts` (or leaves them out of
        `collects`); they are then not treated as collectors. The default does not apply a built-in list.
      - Fees are not rows: on a chain where the forwarded token also pays the fee, the share forwarded is understated
        by the fee, and a deposit address that received little can fail rule 4.
    """
    found = features(address, rows, collects, contracts)
    tested = {token: info for token, info in found["tokens"].items() if not info["gas_only"] or info["sent_raw"]}
    short = [token for token, info in tested.items() if info["kept_raw"] < 0]
    kept = [token for token, info in tested.items() if info["sent_raw"] < FORWARD_SHARE * info["received_raw"]]
    elsewhere = [token for token, info in tested.items() if info["to_collectors_raw"] < FORWARD_SHARE * info["received_raw"]]
    unknown = sorted(to for to, info in found["destinations"].items() if info["collects_from"] is None)
    named_contracts = sorted(to for to, info in found["destinations"].items() if info.get("known_contract"))
    if found["senders"] >= MANY or found["recipients"] >= MANY:
        kind, rule = SHARED, f"{found['senders']} distinct senders and {found['recipients']} distinct recipients, the limit is {MANY}"
    elif not found["receipts"] or not found["payments"]:
        kind, rule = NOT_SHOWN, "too little history: at least one receipt and one payment are needed"
    elif found["recipients"] > MAX_DESTINATIONS:
        kind, rule = NOT_SHOWN, f"pays {found['recipients']} recipients, more than the {MAX_DESTINATIONS} of a deposit address"
    elif short:
        kind, rule = NOT_SHOWN, f"pays more {', '.join(map(str, short))} than the rows show received: history incomplete"
    elif kept:
        kind, rule = NOT_SHOWN, f"keeps more than {float(1 - FORWARD_SHARE):.0%} of {', '.join(map(str, kept))}"
    elif collects is None:
        kind, rule = NOT_SHOWN, "the fan-in of its destinations is not given"
    elif elsewhere:
        extra = ""
        if named_contracts:
            extra += f"; {len(named_contracts)} known contract(s) excluded as collectors: {', '.join(named_contracts)}"
        if unknown:
            extra += f"; fan-in not given for {', '.join(unknown)}"
        kind, rule = NOT_SHOWN, (f"less than {float(FORWARD_SHARE):.0%} of {', '.join(map(str, elsewhere))} goes to destinations that "
                                 f"collect from {MANY} senders or more" + extra)
    else:
        kind, rule = DEPOSIT, (f"forwards at least {float(FORWARD_SHARE):.0%} of what it receives to destinations that collect from "
                               f"{MANY} senders or more, from {found['senders']} senders")
    return {"address": identity(address), "kind": kind, "rule": rule, "features": found,
            "thresholds": {"many": MANY, "max_destinations": MAX_DESTINATIONS, "forward_share": float(FORWARD_SHARE),
                           "gas_seconds": GAS_SECONDS}}
