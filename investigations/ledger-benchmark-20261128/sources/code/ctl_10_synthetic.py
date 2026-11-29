"""Positive controls of the benchmark, on synthetic data only: the scoring rules, the per-account interval and why the
pooled range is not one, and the whole pipeline (archives, replay, every method, scoring) on hand-computed accounts.

usage: ctl_10_synthetic.py          (prints one line per control; exit code 1 if one fails)
"""
import gzip
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "pkg")]
import methods  # noqa: E402
import score  # noqa: E402
from phi_forensics import ledger  # noqa: E402

checks = []


def check(label, ok):
    checks.append((label, bool(ok)))


def result(net, flags=(), inventory=None, sets=0):
    return {"net": None if net is None else Fraction(net), "flags": list(flags), "inventory": inventory or {}, "sets": sets}


def truth_row(net="1.000000", left="", status="RESOLVED"):
    return {"status": status, "net_position_pnl": net, "remaining_inventory": left, "flags": "", "neg_risk": "False"}


# 1. One pair
check("a difference of exactly one cent is EXACT", score.classify("1.000000", result("1.01"))[0] == "EXACT")
check("a difference of 0.010001 is OFF", score.classify("1.000000", result("1.010001"))[0] == "OFF")
check("a negative difference is judged on its absolute value", score.classify("-1.000000", result("-1.02"))[0] == "OFF")
check("a result without a figure is NOT_VALUED, never EXACT", score.classify("0.000000", result(None))[0] == "NOT_VALUED")
check("an absent market is MISSING even when the truth is zero", score.classify("0.000000", None)[0] == "MISSING")
check("a wrong figure with a warning flag is warned", score.classify("1", result("3", ["API_AMOUNTS_MAY_BE_GROSS_OF_FEES"]))[1] is True)
check("a wrong figure whose only flags say what was done (a conversion placed, a transaction booked from the chain) is silent",
      score.classify("1", result("3", ["CONVERSION", "CHAIN_TRANSACTION_WITHOUT_API_ROW"]))[1] is False and score.classify("1", result("3"))[1] is False)
check("every warning flag is a flag the package can set",
      score.WARNINGS <= {ledger.GROSS, "CONVERSION_INVENTORY_NOT_RECONSTRUCTED", "IN_A_CONVERTED_NEG_RISK_EVENT", "MERGE_OF_SHARES_NOT_SEEN_IN_ROWS",
                         "CONVERTED_MORE_THAN_HELD", "OUTCOME_NOT_IN_CATALOGUE", "TRADE_ROW_WITHOUT_SIDE_OR_TOKEN"})

# 2. Inventory
check("equal holdings match", score.same_inventory({"yes": 1_500_000}, result(0, inventory={"Yes": 1_500_000})))
check("one unit of 1e-6 apart does not match", not score.same_inventory({"yes": 1_500_000}, result(0, inventory={"Yes": 1_500_001})))
check("a complete set counts on the outcome the method does not list",
      score.same_inventory({"yes": 2_000_000, "no": 5_000_000}, result(0, inventory={"No": 5_000_000}, sets=2_000_000)))
check("a holding the truth does not have does not match", not score.same_inventory({}, result(0, inventory={"Yes": 1})))
check("complete sets never match a truth that names fewer than two outcomes: the other half of the set would go unseen",
      not score.same_inventory({}, result(0, sets=1_000_000)) and not score.same_inventory({"yes": 1_000_000}, result(0, sets=1_000_000)))
check("an absent market matches only an empty truth", score.same_inventory({}, None) and not score.same_inventory({"yes": 1}, None))
check("the truth text is parsed by its last colon", score.inventory_of("A: b:1.000001;No:0.500000") == {"ab": 1_000_001, "no": 500_000})
check("an apostrophe written by one source and not the other does not make two outcomes",
      score.same_inventory(score.inventory_of("Anyone's Legend:2.000000"), result(0, inventory={"Anyones Legend": 2_000_000})))

# 3. One account
counts, _ = score.account_counts({"token:x": truth_row("", "1:1.000000", "UNKNOWN_MARKET")}, {})
check("a token the truth could not attach to a market is counted apart, not as a mismatch", counts.get("unknown_market") == 1 and "pairs" not in counts)
counts, _ = score.account_counts({"m": truth_row("", "Yes:1.000000", "OPEN_OR_UNRESOLVED")}, {"m": result(None, inventory={"Yes": 1_000_000})})
check("a pair that is not resolved is in the holdings denominator and not in the P&L one", counts.get("resolved", 0) == 0 and counts["pairs"] == 1)
counts, _ = score.account_counts({"m": truth_row("UNKNOWN")}, {"m": result("1")})
check("a resolved pair for which the truth states no figure is counted apart and does not stop the run",
      counts.get("resolved", 0) == 0 and counts["resolved_without_a_truth_figure"] == 1)
counts, _ = score.account_counts({"m": {**truth_row(), "net_position_pnl": None}}, {"m": result("1")})
check("a resolved row whose figure is absent altogether (a short line of the table) is counted apart too", counts["resolved_without_a_truth_figure"] == 1)
try:
    score.inventory_of("Yes;1.000000")
    unreadable = False
except ValueError:
    unreadable = True
check("a holdings text that cannot be read raises instead of giving a holding: run_10 reads every truth row this way before it scores one", unreadable)
counts, _ = score.account_counts({"a": truth_row(), "b": truth_row()}, {})
check("a method that returned nothing for an account has every pair MISSING and none silent",
      (counts["MISSING"], counts.get("silent_error", 0), counts.get("EXACT", 0)) == (2, 0, 0))
empty = {"a": truth_row(), "b": truth_row(left="Yes:1.000000")}
check("a method that lists nothing matches the holdings of the pairs the truth holds nothing in; a method that raised matches none",
      (score.account_counts(empty, {})[0]["inventory_match"], score.account_counts(empty, {}, failed=True)[0]["inventory_match"]) == (1, 0))
counts, _ = score.account_counts({}, {"x": result("5"), "y": result("0"), "z": result(None)})
check("markets a method lists and the truth does not have are counted, and those with a result apart",
      (counts["extra_markets"], counts["extra_markets_with_a_result"]) == (3, 1))
check("they are kept in the total of an account that has no pair at all", score.block([counts])["extra_markets"] == 3)


# 4. Pooled shares, per-account figures, and what the resampled range is not
def cohort(rng, sizes, defect_share, wrong_rate, warned_share=0.5):
    """Accounts of the given sizes; each is defective with probability `defect_share`, and a defective account has each
    pair wrong with probability `wrong_rate`."""
    rows = []
    for size in sizes:
        defective = rng.random() < defect_share
        truth = {f"m{j}": truth_row() for j in range(size)}
        results = {}
        for market in truth:
            bad = defective and rng.random() < wrong_rate
            results[market] = result("3" if bad else "1", ["API_AMOUNTS_MAY_BE_GROSS_OF_FEES"] if bad and rng.random() < warned_share else [])
        rows.append(score.account_counts(truth, results)[0])
    return rows


block = score.block(cohort(random.Random(1), [200] * 60, 0.0, 0.0))
check("a perfect method scores 1, and its resampled range is a single point, which is why it is not called an interval",
      block["EXACT_share"] == 1.0 and block["EXACT_share_resampled_range"] == [1.0, 1.0] and block["silent_error"] == 0)
check("with no account in error out of 60, the exact interval of the share of accounts in error is [0, 0.0596]",
      block["not_exact_by_account"]["share_of_accounts_exact_interval_95"] == [0.0, round(1 - 0.025 ** (1 / 60), 6)])
block = score.block(cohort(random.Random(2), [200] * 60, 1.0, 0.10))
check("an error rate of 10 % in every account is measured near 10 %", abs(block["OFF_share"] - 0.10) < 0.01)
check("silent and warned errors add up to the wrong figures", block["silent_error"] + block["warned_error"] == block["OFF"])
check("the effective number of accounts is 60 when the 60 accounts have the same size", block["kish_accounts_resolved"] == 60.0)
check("the exact interval of 5 of 100 is [0.0164, 0.1128]", score.binomial_interval(5, 100) == [0.016432, 0.112835])
check("the exact interval of 100 of 100 ends at 1 and of 0 of 0 is not given", score.binomial_interval(100, 100)[1] == 1.0 and score.binomial_interval(0, 0) is None)
hand = [{"pairs": 100, "resolved": 100, "EXACT": 100}, {"pairs": 100, "resolved": 100, "EXACT": 90}, {"pairs": 800, "resolved": 800, "EXACT": 800}]
by = score.block(hand)["not_exact_by_account"]
check("by hand: 1 account of 3 in error, it holds all 10 errors, and the share is 1 without it and 0.95 without the largest account",
      (by["accounts_with_at_least_one"], by["largest_holder_share_of_them"], by["correct_share_leaving_each_account_out"]) == (1, 1.0, [0.95, 1.0]))
check("by hand: three accounts of 100, 100 and 800 pairs weigh as 1000^2 / 660000 = 1.5 accounts", score.block(hand)["kish_accounts_resolved"] == 1.5)
check("an account with pairs and no resolved pair is not counted as an account without error",
      score.block(hand + [{"pairs": 4}])["not_exact_by_account"]["accounts_with_resolved_pairs"] == 3)
check("a stratum without any resolved pair has no range and no interval, and does not stop the run",
      score.block([{"pairs": 4}])["EXACT_share_resampled_range"] is None and score.block([{"pairs": 4}])["EXACT_share"] is None)

# Sizes as unequal as the cohort's: five accounts hold most pairs. A defect carried by one account in ten.
SIZES = [1600, 900, 600, 500, 400] + [1 + (7 * i) % 30 for i in range(92)]
rate, per_account, pooled_range, naive = 0.10, 0, 0, 0
for seed in range(300):
    rows = cohort(random.Random(5000 + seed), SIZES, rate, 1.0)
    low, high = score.per_account(rows, lambda r: r["resolved"] - r.get("EXACT", 0))["share_of_accounts_exact_interval_95"]
    per_account += low <= rate <= high
    low, high = score.resampled_range(rows, "OFF", draws=300, seed=seed)
    pooled_range += low <= rate <= high
    wrong, total = sum(r.get("OFF", 0) for r in rows), sum(r["resolved"] for r in rows)
    centre, half = (wrong + 1.92) / (total + 3.84), 1.96 * math.sqrt(wrong * (total - wrong) / total + 0.96) / (total + 3.84)   # Wilson, pairs taken as independent
    naive += centre - half <= rate <= centre + half
check(f"these sizes weigh as {score.kish([{'resolved': n} for n in SIZES])} accounts, not 97", 5 < score.kish([{"resolved": n} for n in SIZES]) < 9)
check(f"the exact interval of the share of accounts in error covers the true 10 % in {per_account}/300 cohorts (needs 280 or more)", per_account >= 280)
check(f"the resampled range of the pooled share covers it in {pooled_range}/300 only (it is under 270): a range, not a 95 % interval", pooled_range < 270)
check(f"an interval that takes pairs as independent covers it in {naive}/300 only (it is under 100)", naive < 100)

# 5. The whole pipeline on hand-computed accounts
NOW = ledger.FIRST_GENERATION_UNTIL + 1_000_000
C = ["0x" + f"{n:064x}" for n in range(1, 6)]
TX = ["0x" + f"{n:064x}" for n in range(100, 120)]
T = {name: str(1000 + i) for i, name in enumerate(["y1", "n1", "y2", "n2", "y3", "n3", "y4", "n4", "y5", "n5"])}
E, USD = "0x" + "e1" * 20, "0x2791bca1f2de4661ed88a30c99a7a9449aa84174"


def trade(ts, side, token, index, size, price, condition, tx, cash=None):
    return {"type": "TRADE", "side": side, "token_id": T[token], "outcome_index": index, "outcome": ("Yes", "No")[index], "size": size,
            "price": price, "usdc_size": round(size * price, 6) if cash is None else cash, "condition_id": condition, "timestamp": ts,
            "transaction_hash": tx, "title": "synthetic"}


def other(ts, kind, size, cash, condition, tx):
    return {"type": kind, "side": "", "token_id": "", "outcome_index": None, "outcome": None, "size": size, "usdc_size": cash,
            "condition_id": condition, "timestamp": ts, "transaction_hash": tx, "title": "synthetic"}


def log(tx, n, block, ts, sender, receiver, amount, token=None):
    row = {"tx": tx, "log_index": n, "block": block, "ts": ts, "from": sender, "to": receiver, "amount_raw": amount}
    return {**row, "token": USD} if token is None else {**row, "position": 0, "contract": "c", "token_id": T[token]}


def record(condition, yes, no, prices):
    return {"conditionId": condition, "closed": True, "umaResolutionStatus": "resolved", "outcomePrices": json.dumps(prices),
            "outcomes": '["Yes", "No"]', "clobTokenIds": json.dumps([T[yes], T[no]]), "negRiskMarketID": None, "question": "synthetic"}


def run_account(account, activity, taker, chain, catalogue, cutoff):
    with tempfile.TemporaryDirectory() as folder:
        data = Path(folder) / "data"
        every = [r for r in activity if r["type"] == "TRADE"]
        for name, body in (("api_rows", {"account": account, "split": "DEV", "cutoff_ts": cutoff, "activity": {"rows": activity},
                                         "trades_all": {"rows": every}, "trades_taker": {"rows": taker}}),
                           ("chain_rows", {"account": account, "split": "DEV", "calls": 0, **chain}),
                           ("catalogue", {"account": account, "split": "DEV", "tokens": {}, "markets": catalogue})):
            (data / name).mkdir(parents=True)
            with gzip.open(data / name / f"{account}.json.gz", "wt") as f:
                json.dump(body, f)
        return {name: method(folder, account)[0] for name, method in methods.METHODS.items()}


W = "0x" + "ab" * 20
early = ledger.FIRST_GENERATION_UNTIL - 100
activity = [
    trade(NOW + 1, "BUY", "y1", 0, 100, 0.40, C[0], TX[0]), other(NOW + 9, "REDEEM", 100, 100, C[0], TX[1]),          # market 1: +60
    trade(early, "BUY", "y2", 0, 8.7, 0.23, C[1], TX[2], cash=2.001),                                                 # market 2: fee in shares
    trade(NOW + 2, "BUY", "y3", 0, 50, 0.50, C[2], TX[3]), trade(NOW + 3, "SELL", "y3", 0, 50, 0.70, C[2], TX[4]),    # market 3: +10
    other(NOW + 4, "SPLIT", 10, 10, C[3], TX[5]), trade(NOW + 5, "SELL", "y4", 0, 10, 0.30, C[3], TX[6]),             # market 4: -7
]
taker = [r for r in activity if r["type"] == "TRADE" and r["transaction_hash"] != TX[3]]    # the buy of market 3 was a maker fill
chain = {"from_block": 1000, "to_block": 9000,
         "collateral_in": [log(TX[1], 1, 5009, NOW + 9, E, W, 100_000_000), log(TX[4], 1, 5003, NOW + 3, E, W, 35_000_000), log(TX[6], 1, 5005, NOW + 5, E, W, 3_000_000)],
         "collateral_out": [log(TX[0], 1, 5001, NOW + 1, W, E, 40_000_000), log(TX[2], 1, 2000, early, W, E, 2_001_000),
                            log(TX[3], 1, 5002, NOW + 2, W, E, 25_000_000), log(TX[5], 1, 5004, NOW + 4, W, E, 10_000_000)],
         "tokens_in": [log(TX[0], 2, 5001, NOW + 1, E, W, 100_000_000, "y1"), log(TX[2], 2, 2000, early, E, W, 7_735_360, "y2"),
                       log(TX[3], 2, 5002, NOW + 2, E, W, 50_000_000, "y3"), log(TX[5], 2, 5004, NOW + 4, E, W, 10_000_000, "y4"),
                       {**log(TX[5], 2, 5004, NOW + 4, E, W, 10_000_000, "n4"), "position": 1}],
         "tokens_out": [log(TX[1], 2, 5009, NOW + 9, W, E, 100_000_000, "y1"), log(TX[4], 2, 5003, NOW + 3, W, E, 50_000_000, "y3"),
                        log(TX[6], 2, 5005, NOW + 5, W, E, 10_000_000, "y4")]}
catalogue = {C[0]: record(C[0], "y1", "n1", ["1", "0"]), C[1]: record(C[1], "y2", "n2", ["1", "0"]),
             C[2]: record(C[2], "y3", "n3", ["0", "1"]), C[3]: record(C[3], "y4", "n4", ["1", "0"])}
# Truth as the chain gives it: market 2 holds 7.735360 winning shares paid 2.001000; market 4 holds 10 losing shares.
truth = {C[0]: truth_row("60.000000"), C[1]: truth_row("5.734360", "Yes:7.735360"), C[2]: truth_row("10.000000"), C[3]: truth_row("-7.000000", "No:10.000000")}
got = run_account(W, activity, taker, chain, catalogue, NOW + 100)
nets = {name: {C.index(c) + 1: (None if r["net"] is None else float(r["net"])) for c, r in results.items()} for name, results in got.items()}
check("exact amounts give the four hand-computed results", nets["phi_exact"] == {1: 60.0, 2: 5.73436, 3: 10.0, 4: -7.0})
check("API amounts miss only the market with a fee in shares (6.699 instead of 5.73436)", nets["phi_api"] == {1: 60.0, 2: 6.699, 3: 10.0, 4: -7.0})
check("that market carries the gross-amount flag in API mode and no flag in exact mode",
      got["phi_api"][C[1]]["flags"] == [ledger.GROSS] and got["phi_exact"][C[1]]["flags"] == [] and got["phi_api"][C[0]]["flags"] == [])
check("taker fills alone turn the maker buy of market 3 into a short sale (35 instead of 10)", nets["ref_taker"][3] == 35.0 and nets["ref_taker"][1] == 60.0)
check("all fills give market 3 and state market 4 as 3 - 10 = -7", nets["ref_fills"][3] == 10.0 and nets["ref_fills"][4] == -7.0)
check("cash alone gives 60, -2.001, 10 and -7", nets["ref_cash"] == {1: 60.0, 2: -2.001, 3: 10.0, 4: -7.0})
check("cash plus what the rows leave at payout gives 60, 6.699, 10 and -7: right on the split, wrong by the fee in shares, like the API mode",
      nets["ref_cash_payout"] == {1: 60.0, 2: 6.699, 3: 10.0, 4: -7.0} and got["ref_cash_payout"][C[3]]["inventory"] == {"No": 10_000_000})
scored = {name: score.account_counts(truth, results)[0] for name, results in got.items()}
check("scoring: exact mode 4/4 with matching holdings", scored["phi_exact"]["EXACT"] == 4 and scored["phi_exact"]["inventory_match"] == 4)
check("scoring: API mode 3/4, the wrong figure is warned, not silent",
      (scored["phi_api"]["EXACT"], scored["phi_api"].get("warned_error", 0), scored["phi_api"].get("silent_error", 0)) == (3, 1, 0))
check("scoring: the cash-only method is silently wrong on the market still held", scored["ref_cash"].get("silent_error", 0) == 1)
check("scoring: the reference that values what is left is silently wrong on the fee in shares only, and matches the holdings the chain keeps after the split",
      (scored["ref_cash_payout"]["EXACT"], scored["ref_cash_payout"].get("silent_error", 0), scored["ref_cash_payout"]["inventory_match"]) == (3, 1, 3))

# An account with ONE row, silent for more than a month, whose log is far from the start of the archived scan: the window of the
# live call is one block before its row to 400,000 blocks after it, and it must contain the row's own log.
V = "0x" + "cd" * 20
one = [trade(early, "BUY", "y5", 0, 8.7, 0.23, C[4], TX[8], cash=2.001)]
far = {"from_block": 1000, "to_block": 5_000_000,
       "collateral_in": [], "collateral_out": [log(TX[8], 1, 900_000, early, V, E, 2_001_000)],
       "tokens_in": [log(TX[8], 2, 900_000, early, E, V, 7_735_360, "y5"), log(TX[9], 1, 1_400_000, early + 9_000_000, E, V, 1_000_000, "y5")],
       "tokens_out": []}
got = run_account(V, one, one, far, {C[4]: record(C[4], "y5", "n5", ["1", "0"])}, early + 90 * 86400)
check("a single-row account silent for months: exact mode reads its log and gives 7.73536 - 2.001, not the API's 8.7 - 2.001",
      float(got["phi_exact"][C[4]]["net"]) == 5.73436 and got["phi_exact"][C[4]]["inventory"] == {"Yes": 7_735_360})
check("the transaction 500,000 blocks after its last row is outside the window of the live call and is not read, as for a real call",
      got["phi_exact"][C[4]]["flags"] == [])

# 6. The guards of the held-out accounts, in a copy of the scripts that has no freeze, no data and no truth
with tempfile.TemporaryDirectory() as folder:
    study = Path(folder) / "study"
    (study / "code").mkdir(parents=True)
    for name in ("run_10_pnl_positions.py", "run_20_flows_links.py", "ana_90_verdict.py", "split.py", "methods.py", "score.py", "replay.py",
                 "registre.py", "exposed_accounts.json"):
        shutil.copy(HERE / name, study / "code" / name)
    os.symlink(HERE / "pkg", study / "code" / "pkg")
    for script in ("run_10_pnl_positions.py", "run_20_flows_links.py"):
        ran = subprocess.run([sys.executable, "-B", "-I", str(study / "code" / script), folder, "TEST", "FINAL"], capture_output=True, text=True)
        check(f"without a freeze {script} refuses TEST FINAL before it opens anything",
              ran.returncode != 0 and "the protocol is not frozen with this script in it: the held-out accounts are not read" in ran.stderr
              and not (study / "derived").exists())
    half = Path(folder) / "test"
    half.mkdir()
    (half / "summary.json").write_text(json.dumps({"split": "TEST"}))
    ran = subprocess.run([sys.executable, "-B", "-I", str(study / "code" / "ana_90_verdict.py"), str(half)], capture_output=True, text=True)
    check("the verdict of the held-out accounts is refused while run_20 has not written its file, and nothing is written",
          ran.returncode != 0 and "run_20 has not written flows_links.json" in ran.stderr and not (half / "verdict.json").exists())

for label, ok in checks:
    print(f"{'ok  ' if ok else 'FAIL'} {label}")
print(f"{sum(ok for _, ok in checks)}/{len(checks)} controls pass")
sys.exit(0 if all(ok for _, ok in checks) else 1)
