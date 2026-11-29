"""Integrity of the benchmark inputs. Counts and hashes only: no truth table is read, nothing is compared with it.

For every cohort account: the three archives exist, name the same account and the same split, no API read is marked
incomplete, no row is later than the cutoff, and the per-transaction net amounts recomputed from the raw transfer
logs (col_30) are identical to those of the first collection (col_20), made hours earlier through the same reader.
Compares the size and SHA-256 of every input file with data/MANIFEST.json and prints the accounting. With --write it
writes the manifest instead: done once, before the freeze.

usage: chk_10_inputs.py [--write]
"""
import collections
import gzip
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path[:0] = [str(HERE), str(HERE / "pkg")]
from split import split_of  # noqa: E402
from phi_forensics import ledger  # noqa: E402

data = STUDY / "data"
problems, tally, manifest = [], collections.Counter(), {}
names = {folder: {p.name[:-8] for p in (data / folder).glob("0x*.json.gz")} for folder in ("api_rows", "chain_deltas", "chain_rows", "catalogue")}
accounts = sorted(names["api_rows"])
for folder, found in names.items():
    if found != set(accounts):
        problems.append(f"{folder}: {len(found ^ set(accounts))} accounts differ from api_rows")
for account in accounts:
    api = json.load(gzip.open(data / "api_rows" / f"{account}.json.gz"))
    rows = json.load(gzip.open(data / "chain_rows" / f"{account}.json.gz"))
    first = json.load(gzip.open(data / "chain_deltas" / f"{account}.json.gz"))
    catalogue = json.load(gzip.open(data / "catalogue" / f"{account}.json.gz"))
    split = split_of(account)
    tally[f"accounts_{split}"] += 1
    if not (api["account"] == rows["account"] == first["account"] == catalogue["account"] == account and api["split"] == rows["split"] == split):
        problems.append(f"{account}: account or split mismatch between archives")
    for part in ("activity", "trades_all", "trades_taker"):
        tally[f"{split}_{part}_rows"] += len(api[part]["rows"])
        if not api[part]["complete"] or any(r["timestamp"] > api["cutoff_ts"] for r in api[part]["rows"]):
            problems.append(f"{account}: {part} incomplete or later than the cutoff")
    if (rows["from_block"], rows["to_block"]) != (first["from_block"], first["to_block"]):
        problems.append(f"{account}: the two chain collections scanned different blocks")
    for part in ("collateral_in", "collateral_out", "tokens_in", "tokens_out"):
        tally[f"{split}_{part}_logs"] += len(rows[part])
        if any(not rows["from_block"] <= r["block"] <= rows["to_block"] or r["ts"] is None for r in rows[part]):
            problems.append(f"{account}: {part} has a row outside the scanned blocks or without a time")
    again = ledger.chain_deltas(rows["collateral_in"], rows["collateral_out"], rows["tokens_in"], rows["tokens_out"])
    again = {tx: [d["cash"], {t: q for t, q in d["tokens"].items()}] for tx, d in again.items()}
    if again != {tx: [cash, tokens] for tx, (cash, tokens) in first["deltas"].items()}:
        problems.append(f"{account}: net amounts recomputed from the logs differ from the first collection")
    tally[f"{split}_transactions"] += len(again)
    tally[f"{split}_catalogue_markets"] += len(catalogue["markets"])
    tally[f"{split}_conditions_not_in_catalogue"] += catalogue["conditions_asked"] - len(catalogue["markets"])
    tally[f"{split}_tokens_not_in_catalogue"] += catalogue["tokens_asked"] - len(catalogue["tokens"])
for folder in ("api_rows", "chain_deltas", "chain_rows", "catalogue", "collateral_full", "counterparties"):
    found = sorted((data / folder).glob("0x*.json.gz"))
    if {p.name[:-8] for p in found} != set(accounts):
        problems.append(f"{folder}: its accounts are not those of api_rows")
    for path in found:
        body = path.read_bytes()
        manifest[f"{folder}/{path.name}"] = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
for folder in ("collateral_full", "counterparties"):
    if (data / folder / "errors.jsonl").exists():
        problems.append(f"{folder}: the collection recorded errors")
if "--write" in sys.argv:
    (data / "MANIFEST.json").write_text(json.dumps(manifest, indent=0, sort_keys=True) + "\n")
elif manifest != json.loads((data / "MANIFEST.json").read_text()):
    problems.append("the input files are not those of data/MANIFEST.json")
print(json.dumps({"accounts": len(accounts), **dict(sorted(tally.items())), "files_in_manifest": len(manifest), "problems": len(problems)}, indent=1))
for p in problems[:20]:
    print("PROBLEM", p)
sys.exit(1 if problems else 0)
