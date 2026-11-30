"""Cash flows set next to the trading result for the 108 accounts of the ledger benchmark, with reconcile.reconcile.

Reads the published inputs of investigations/ledger-benchmark-20261128 (never writes there) and runs the working-tree
package: funding.cash_flows over the whole collateral window, investigate.wallet_ledger in exact mode, then
reconcile.reconcile. The observed balance is what the archived collateral transfers imply at the end block; the value
held is the account's outcome-token balances from the archived token transfers, at the catalogue prices the ledger
uses. Each account is then set next to the on-chain ledger of investigations/data-completion-20261123, the table the
benchmark's check H6 reads (non-trading cash) and its per-market table (trading cash, cash plus inventory value).

    python3 -B verify.py           recompute offline; exit 1 if an input hash or an output differs
    python3 -B verify.py --write   recompute and write inputs.json, table.csv and summary.json
"""
import collections
import csv
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BENCH = REPO / "investigations" / "ledger-benchmark-20261128"
DATA = BENCH / "sources" / "data"
REDACTED = BENCH / "results" / "redacted_inputs" / "api_rows"   # 17 activity archives, published with the display name emptied
TRUTH = REPO / "investigations" / "data-completion-20261123" / "results"
FOLDERS = ("api_rows", "chain_rows", "catalogue", "collateral_full", "counterparties")
sys.path.insert(0, str(REPO))   # the working-tree package, not the pinned copy of the benchmark
from phi_forensics import funding, investigate, ledger, reconcile  # noqa: E402

COLUMNS = ("account", "activity_rows_source", "deposited", "withdrawn", "pass_through_net", "trading_cash", "other_income",
           "implied_balance", "observed_balance", "cash_residual", "cash_closes", "part_scan", "part_unbooked",
           "value_held", "ledger_inventory_value", "ledger_result", "ledger_complete", "cash_implied_result", "result_difference",
           "result_closes", "part_holdings", "tokens_held_without_price", "truth_collateral_reconciled", "truth_trading_cash",
           "truth_non_trading_net", "truth_implied_balance", "truth_net_position_pnl", "diff_trading_cash", "diff_non_trading_net",
           "diff_balance", "diff_result")


def load(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def activity_path(account):
    path = DATA / "api_rows" / f"{account}.json.gz"
    return path if path.exists() else REDACTED / f"{account}.json.gz"


class Replay:
    """The readers the package calls, answered from the archives of one account; nothing touches the network."""

    def __init__(self, account):
        self.account = account
        self.api, self.chain = load(activity_path(account)), load(DATA / "chain_rows" / f"{account}.json.gz")
        self.catalogue, self.collateral = load(DATA / "catalogue" / f"{account}.json.gz"), load(DATA / "collateral_full" / f"{account}.json.gz")
        if not self.api["account"] == self.chain["account"] == self.catalogue["account"] == self.collateral["account"] == account:
            raise ValueError(f"archives of {account} name another account")

    def clock(self):
        return self.api["cutoff_ts"]

    def head(self):
        return self.chain["to_block"]

    def block_time(self, number):
        if number != self.chain["to_block"]:
            raise ValueError("only the time of the end block is archived")
        return self.api["cutoff_ts"]

    def block_at(self, timestamp):
        """The latest archived block of the account at or before `timestamp`, else the start of the archived token scan."""
        blocks = [r["block"] for name in ("collateral_in", "collateral_out", "tokens_in", "tokens_out") for r in self.chain[name] if r["ts"] <= timestamp]
        return max(blocks) if blocks else self.chain["from_block"] + 10

    def activity(self, wallet, start=None, end=None, kind=None, max_rows=200_000):
        rows = [r for r in self.api["activity"]["rows"] if (end is None or r["timestamp"] <= end) and (kind is None or r.get("type") == kind)]
        return {"rows": rows[:max_rows], "complete": len(rows) <= max_rows, "pages": 0}

    def _rows(self, name, from_block, to_block):
        to_block = self.chain["to_block"] if to_block is None else to_block
        if from_block < self.chain["from_block"] or to_block > self.chain["to_block"]:
            raise ValueError(f"blocks {from_block}-{to_block} were not archived for {self.account}")
        return {"rows": [r for r in self.chain[name] if from_block <= r["block"] <= to_block], "from_block": from_block, "to_block": to_block, "calls": 0}

    def transfers(self, address, direction, from_block=0, to_block=None, tokens=None):
        if from_block < self.chain["from_block"]:   # the whole-window collateral scan
            to_block = self.collateral["to_block"] if to_block is None else to_block
            rows = [r for r in self.collateral[f"collateral_{direction}"] if from_block <= r["block"] <= to_block]
            return {"rows": rows, "from_block": from_block, "to_block": to_block, "calls": 0}
        return self._rows(f"collateral_{direction}", from_block, to_block)

    def position_transfers(self, address, direction, from_block=0, to_block=None):
        return self._rows(f"tokens_{direction}", from_block, to_block)

    def markets(self, conditions):
        return {c.lower(): self.catalogue["markets"][c.lower()] for c in conditions if c.lower() in self.catalogue["markets"]}

    def markets_by_tokens(self, token_ids):
        return {str(t): self.catalogue["tokens"][str(t)] for t in token_ids if str(t) in self.catalogue["tokens"]}

    def positions(self, wallet, max_rows=50_000):
        return {"rows": [], "complete": True, "pages": 0}   # not archived


def held_value(replay):
    """(value of the outcome tokens the token transfers leave held, at the catalogue prices, or None; tokens left without a price)."""
    held = collections.Counter()
    for sign, name in ((1, "tokens_in"), (-1, "tokens_out")):
        for r in replay.chain[name]:
            held[str(r["token_id"])] += sign * r["amount_raw"]
    held = {t: q for t, q in held.items() if q}
    if any(q < 0 for q in held.values()):
        return None, sum(1 for q in held.values() if q < 0)   # more sent than received: the token scan started too late
    home = {str(t): (c, i) for c, m in replay.catalogue["markets"].items() for i, t in enumerate(json.loads(m.get("clobTokenIds") or "[]"))}
    home.update({t: (h["condition_id"], h["outcome_index"]) for t, h in replay.catalogue["tokens"].items()})
    prices, _ = investigate.catalogue_prices(replay, sorted({home[t][0] for t in held if t in home}))
    value, unpriced = 0, 0
    for token, quantity in held.items():
        price = (prices.get(home.get(token, (None,))[0]) or {}).get("prices", {}).get(home.get(token, (None, None))[1])
        if price is None:
            unpriced += 1
        else:
            value += quantity * price
    return (None if unpriced else round(value)), unpriced


def truth():
    """{account: (wallet_summary row, trading cash, cash plus inventory value or None)} of the on-chain ledger, in units."""
    summary = {r["account"]: r for r in csv.DictReader(open(TRUTH / "wallet_summary.csv", newline=""))}
    cash, net, unknown = collections.Counter(), collections.Counter(), collections.Counter()
    with gzip.open(TRUTH / "wallet_position_summary.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            cash[r["account"]] += ledger.units(r["cash_pnl"])
            if r["net_position_pnl"] in ("", "UNKNOWN"):
                unknown[r["account"]] += 1
            else:
                net[r["account"]] += ledger.units(r["net_position_pnl"])
    return {a: (row, cash[a], None if unknown[a] else net[a]) for a, row in summary.items()}


def inputs(accounts):
    """[{path, sha256, bytes}] of every input file read, relative to the repository."""
    paths = [activity_path(a) for a in accounts] + [DATA / f / f"{a}.json.gz" for f in FOLDERS[1:] for a in accounts]
    paths += [TRUTH / "wallet_summary.csv", TRUTH / "wallet_position_summary.csv.gz"]
    return [{"path": str(p.relative_to(REPO)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size} for p in paths]


def one(account, truths):
    """(table row, explanations) of one account."""
    replay = Replay(account)
    states = load(DATA / "counterparties" / f"{account}.json.gz")["states"]

    def reader(address, block):
        state = states.get(address)
        return {k: state[k] for k in ("address", "kind", "nonce") if k in state} if state else {"address": address, "kind": "unknown"}

    rows = replay.api["activity"]["rows"]
    trading = {r["transaction_hash"] for r in rows if r.get("transaction_hash")} | {r["tx"] for n in ("tokens_in", "tokens_out") for r in replay.chain[n]}
    flows = funding.cash_flows(replay, account, trading, replay.collateral["from_block"], replay.collateral["to_block"], kind_reader=reader)
    built = investigate.wallet_ledger(replay, account, exact=True, max_rows=10 ** 9, block_at=replay.block_at, valuation_cap=None)
    balance = sum(r["amount_raw"] for r in replay.collateral["collateral_in"]) - sum(r["amount_raw"] for r in replay.collateral["collateral_out"])
    value, unpriced = held_value(replay)
    got = reconcile.reconcile(flows, built, balance, value)
    c, res = got["cash"], got["result"]
    t, t_cash, t_net = truths[account]
    t_non_trading = ledger.units(t["non_trading_cash_in"]) + ledger.units(t["non_trading_cash_out"])
    mine_non_trading = c["net_funding"] + c["pass_through_net"] + c["other_income"]
    amount = ledger.amount
    line = {"account": account, "activity_rows_source": "redacted copy" if activity_path(account).parent == REDACTED else "frozen",
            **{k: amount(c[k]) for k in ("deposited", "withdrawn", "pass_through_net", "trading_cash", "other_income", "implied_balance", "observed_balance")},
            "cash_residual": amount(c["residual"]), "cash_closes": c["closes"],
            "part_scan": amount(c["parts"]["collateral_the_scanned_transfers_do_not_explain"]),
            "part_unbooked": amount(c["parts"]["non_funding_collateral_the_ledger_does_not_book"]),
            "value_held": "" if value is None else amount(value), "ledger_inventory_value": amount(res["ledger_inventory_value"]),
            "ledger_result": amount(res["ledger_result"]), "ledger_complete": res["ledger_complete"],
            "cash_implied_result": "" if res["cash_implied"] is None else amount(res["cash_implied"]),
            "result_difference": "" if res["difference"] is None else amount(res["difference"]),
            "result_closes": "" if res["closes"] is None else res["closes"],
            "part_holdings": "" if res["parts"] is None else amount(res["parts"]["holdings_difference"]),
            "tokens_held_without_price": unpriced, "truth_collateral_reconciled": t["collateral_reconciled"],
            "truth_trading_cash": amount(t_cash), "truth_non_trading_net": amount(t_non_trading),
            "truth_implied_balance": amount(t_cash + t_non_trading), "truth_net_position_pnl": "" if t_net is None else amount(t_net),
            "diff_trading_cash": amount(c["trading_cash"] - t_cash), "diff_non_trading_net": amount(mine_non_trading - t_non_trading),
            "diff_balance": amount(balance - t_cash - t_non_trading),
            "diff_result": "" if t_net is None or not res["ledger_complete"] else amount(res["ledger_result"] - t_net)}
    return line, got["explanations"]


def compute():
    """(table rows, summary) recomputed from the inputs."""
    accounts = sorted(p.name[:-8] for p in (DATA / "collateral_full").glob("0x*.json.gz"))
    truths, rows, explained, failures = truth(), [], {}, {}
    for account in accounts:
        try:
            line, why = one(account, truths)
        except Exception as error:   # reported, and the run goes on
            failures[account] = repr(error)[:300]
            continue
        rows.append(line)
        if why:
            explained[account] = why
    units = ledger.units

    def spread(column, among):
        values = sorted(abs(units(r[column])) for r in among if r[column] != "")
        if not values:
            return None
        pick = lambda q: ledger.amount(values[min(len(values) - 1, int(q * len(values)))])   # noqa: E731
        return {"accounts": len(values), "median_abs": pick(0.5), "p90_abs": pick(0.9), "max_abs": ledger.amount(values[-1]),
                "largest": max((r for r in among if r[column] != ""), key=lambda r: abs(units(r[column])))["account"]}

    def agree(column):
        compared = [r for r in rows if r[column] != ""]
        return {"compared": len(compared), "within_one_cent": sum(abs(units(r[column])) <= reconcile.CENT for r in compared),
                "differ": spread(column, [r for r in compared if abs(units(r[column])) > reconcile.CENT])}

    cash_open = [r for r in rows if not r["cash_closes"]]
    result_open = [r for r in rows if r["result_closes"] is False]
    summary = {"accounts": len(accounts), "accounts_reconciled": len(rows), "failures": failures, "tolerance": ledger.amount(reconcile.CENT),
               "cash_identity": {"closes": len(rows) - len(cash_open), "does_not_close": len(cash_open),
                                 "residual_of_those_that_do_not": spread("cash_residual", cash_open),
                                 "accounts_that_do_not": [r["account"] for r in cash_open]},
               "result_identity": {"evaluated": sum(r["result_closes"] != "" for r in rows), "closes": sum(r["result_closes"] is True for r in rows),
                                   "does_not_close": len(result_open),
                                   "not_evaluated_value_held_unknown": sum(r["result_closes"] == "" for r in rows),
                                   "difference_of_those_that_do_not": spread("result_difference", result_open),
                                   "of_which_other_income_and_pass_through_net_only": sum(
                                       abs(units(r["cash_residual"]) + units(r["part_holdings"])) <= reconcile.CENT for r in result_open),
                                   "accounts_that_do_not": [r["account"] for r in result_open]},
               "ledger_incomplete": sum(not r["ledger_complete"] for r in rows),
               "against_the_on_chain_ledger": {"trading_cash": agree("diff_trading_cash"), "non_trading_net": agree("diff_non_trading_net"),
                                               "observed_balance_vs_its_implied_balance": agree("diff_balance"),
                                               "ledger_result_vs_cash_plus_inventory_value": agree("diff_result"),
                                               "truth_collateral_reconciled": dict(collections.Counter(r["truth_collateral_reconciled"] for r in rows))},
               "explanations": explained}
    return rows, summary


def render(rows, summary, listed):
    """{file name: text} of the outputs."""
    table = io.StringIO()
    writer = csv.DictWriter(table, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return {"inputs.json": _json({"root": "repository", "files": listed}), "table.csv": table.getvalue(), "summary.json": _json(summary)}


def _json(value):
    return json.dumps(value, indent=1, sort_keys=True) + "\n"


def main(argv):
    listed = inputs(sorted(p.name[:-8] for p in (DATA / "collateral_full").glob("0x*.json.gz")))
    if "--write" not in argv:
        frozen = json.loads((HERE / "inputs.json").read_text())["files"]
        if listed != frozen:
            print("inputs differ from inputs.json:", sorted({f["path"] for f in listed} ^ {f["path"] for f in frozen}
                                                         | {a["path"] for a, b in zip(listed, frozen) if a != b})[:10])
            return 1
    outputs = render(*compute(), listed)
    if "--write" in argv:
        for name, text in outputs.items():
            (HERE / name).write_text(text)
        print("written:", ", ".join(outputs))
        return 0
    differing = [name for name, text in outputs.items() if (HERE / name).read_text() != text]
    print("differ:" if differing else "identical:", ", ".join(differing or outputs))
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
