"""P&L and positions of every method against the on-chain truth, for one split of the cohort.

The package evaluated is the copy in code/pkg (commit in code/pkg/COMMIT). REPO only locates the truth table.

Writes derived/<split>/pairs.jsonl.gz (one line per account, market and method), accounts.json, reports.json,
summary.json and, apart because it changes from run to run, timing.json.
DEV reads the DEV-only copies of the truth. TEST reads the truth table of the repository and is refused unless the
protocol is frozen with this very file in it, no frozen file has changed, the word FINAL is given and no earlier
TEST output exists: the held-out accounts are scored once.

usage: run_10_pnl_positions.py REPO DEV
       run_10_pnl_positions.py REPO TEST FINAL
"""
import collections
import csv
import gzip
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
REPO = Path(sys.argv[1]).resolve()
SPLIT = sys.argv[2]
sys.path[:0] = [str(HERE), str(HERE / "pkg")]   # the package under test is the pinned copy, never the working tree
os.environ.pop("PHI_REPO_ROOT", None)           # and it reads the data files of that copy, never those of a repository
from split import split_of  # noqa: E402
import methods  # noqa: E402
import score  # noqa: E402

EXPOSED = json.loads((HERE / "exposed_accounts.json").read_text())["accounts"]
TRUTH_SHA256 = "d01b011e4bd373bb41a82c7d07304ee8fe24622ec024bffd5604dabcd7b9f6ea"   # the table named in the plan
INPUTS = ("api_rows", "chain_rows", "catalogue", "collateral_full")   # every archive code/replay.py opens
out = STUDY / "derived" / SPLIT.lower()

if SPLIT == "DEV":
    truth_path = STUDY / "data" / "dev" / "wallet_position_summary.dev.csv.gz"
elif SPLIT == "TEST" and sys.argv[3:] == ["FINAL"]:
    from registre import _etat_gel   # raises when a frozen file has changed since the freeze
    phase, _, lock = _etat_gel(str(STUDY))
    if phase != "apres_gel" or "code/run_10_pnl_positions.py" not in lock["fichiers"]:
        sys.exit("the protocol is not frozen with this script in it: the held-out accounts are not read")
    if (out / "pairs.jsonl.gz").exists() or (out / "summary.json").exists():   # the pair lines exist from the first scored account on
        sys.exit("the held-out accounts were already scored: they are scored once")
    truth_path = REPO / "investigations" / "data-completion-20261123" / "results" / "wallet_position_summary.csv.gz"
    if hashlib.sha256(truth_path.read_bytes()).hexdigest() != TRUTH_SHA256:
        sys.exit("the truth table is not the one named in the plan")
else:
    sys.exit(__doc__)

accounts = sorted(p.name[:-8] for p in (STUDY / "data" / "api_rows").glob("0x*.json.gz") if split_of(p.name[:-8]) == SPLIT)
manifest = json.loads((STUDY / "data" / "MANIFEST.json").read_text())
for account in accounts:   # every input read below must be the file whose hash was frozen
    for folder in INPUTS:
        name = f"{folder}/{account}.json.gz"
        if hashlib.sha256((STUDY / "data" / name).read_bytes()).hexdigest() != manifest[name]["sha256"]:
            sys.exit(f"{name} is not the file of data/MANIFEST.json")

truth, duplicates = collections.defaultdict(dict), 0
with gzip.open(truth_path, "rt", newline="") as f:
    for row in csv.DictReader(f):
        if split_of(row["account"]) == SPLIT:
            duplicates += row["market"] in truth[row["account"]]   # counted and reported; the last row of a pair is the one scored
            truth[row["account"]][row["market"]] = row
missing_truth = [a for a in accounts if a not in truth]
missing_inputs = sorted(set(truth) - set(accounts))   # accounts of the truth that no method can be run on: reported, never scored
for rows in truth.values():   # a truth row that cannot be read stops the run here, before the first pair is scored and written
    for row in rows.values():
        score.inventory_of(row["remaining_inventory"] if row["status"] != "UNKNOWN_MARKET" else "")


def stratum(account):
    if SPLIT == "DEV":
        return "dev"
    return "exposed" if any(account.startswith(prefix) for prefix in EXPOSED) else "primary"


out.mkdir(parents=True, exist_ok=True)
per_account = collections.defaultdict(dict)
reports, seconds = {}, collections.defaultdict(dict)
with open(out / "pairs.jsonl.gz", "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as packed:   # mtime 0: same rows, same bytes
    for account in accounts:
        for name, method in methods.METHODS.items():
            started = time.perf_counter()
            try:
                results, report = method(STUDY, account)
                failed = 0
            except Exception as error:   # no figure for this account: every pair of it is MISSING, the run goes on and says so
                results, report, failed = {}, {"exception": repr(error)[:300]}, 1
            seconds[name][account] = round(time.perf_counter() - started, 4)
            if report:
                reports.setdefault(name, {})[account] = report
            counts, lines = score.account_counts(truth.get(account, {}), results, failed=bool(failed))
            for line in lines:
                packed.write((json.dumps({"account": account, "method": name, **line}, sort_keys=True) + "\n").encode())
            per_account[name][account] = {**counts, "exceptions": failed, "stratum": stratum(account)}

summary = {"split": SPLIT, "package_commit": (HERE / "pkg" / "COMMIT").read_text().strip(), "accounts": len(accounts),
           "accounts_without_truth_rows": missing_truth, "truth_accounts_without_inputs": missing_inputs, "duplicate_truth_rows": duplicates,
           "draws": score.DRAWS, "seed": score.SEED, "methods": {}}
for name in methods.METHODS:
    summary["methods"][name] = {}
    for label in sorted({v["stratum"] for v in per_account[name].values()}):
        summary["methods"][name][label] = score.block([v for v in per_account[name].values() if v["stratum"] == label])
(out / "accounts.json").write_text(json.dumps(per_account, indent=1, sort_keys=True) + "\n")
(out / "timing.json").write_text(json.dumps(seconds, indent=1, sort_keys=True) + "\n")
(out / "reports.json").write_text(json.dumps(reports, indent=1, sort_keys=True, default=str) + "\n")
(out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
for name, strata in summary["methods"].items():
    for label, b in strata.items():
        print(f"{name:10} {label:8} accounts {b['accounts_with_resolved_pairs']:3} resolved {b['resolved']:6} exact {b['EXACT']:6} ({b['EXACT_share']}) "
              f"silent {b['silent_error']} warned {b['warned_error']} not_valued {b['NOT_VALUED']} missing {b['MISSING']} "
              f"accounts_not_all_exact {b['not_exact_by_account']['accounts_with_at_least_one']} inventory {b['inventory_match_share']} "
              f"exceptions {b['exceptions']}")
