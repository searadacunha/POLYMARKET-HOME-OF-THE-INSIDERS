#!/usr/bin/env python3
"""Generate datasets/wallet_index.csv.gz and datasets/WALLET_INDEX.md: one row per address that a published table of
this repository lists, with where it appears and the figures the repository already holds about it.

The index adds no observation. It joins what is published: the tables of datasets/catalog.json that have an address
column, the on-chain ledger of the data-completion investigation, the activity table of the edge study, the findings
that cite an address, and the registry of protocol contracts and labelled services. An address is here because an
investigation looked at it or at a market it traded: the index is not a census of Polymarket and grades nobody.

--check rebuilds both files in memory and fails when the committed ones differ.

usage: python3 scripts/build_wallet_index.py [--check]
Standard library only.
"""
import csv
import gzip
import io
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX, DOC = Path("datasets") / "wallet_index.csv.gz", Path("datasets") / "WALLET_INDEX.md"
ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
COLUMN = re.compile(r"(^|_)(wallet|proxy|account|address|trader|user|owner|funder|maker|taker|sender|recipient|from|to|payer|payee|wid)(_|$)", re.I)
ACTIVITY = "investigations/edge-polymarket/sources/funding/derived/p8_wallets.csv"
LEDGER = "investigations/data-completion-20261123/results/wallet_summary.csv"
LEVELS = ("CONFIRMED", "SUPPORTED", "HYPOTHESIS", "REFUTED", "UNRESOLVED")
FIELDS = ["address", "tables", "investigations", "appears_in", "columns", "registry_label",
          "activity_trades", "activity_buys", "activity_usd", "activity_first_utc", "activity_last_utc", "activity_markets",
          "ledger_account_type", "ledger_markets", "ledger_fills", "ledger_trading_pnl", "ledger_pnl_status", "ledger_cash_in", "ledger_cash_out",
          *(f"findings_{level.lower()}" for level in LEVELS)]
csv.field_size_limit(10 ** 9)


def utc(seconds):
    return datetime.fromtimestamp(int(float(seconds)), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if seconds not in ("", None) else ""


def rows_of(path, fmt):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(ROOT / path, "rt", newline="", errors="replace") as handle:
        if fmt.startswith("csv"):
            yield from csv.DictReader(handle)
        else:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    yield row


def build():
    catalog = json.loads((ROOT / "datasets" / "catalog.json").read_text(encoding="utf-8"))["entries"]
    seen = defaultdict(lambda: {"tables": set(), "owners": set(), "columns": set()})
    read, unread = 0, Counter()
    for entry in catalog:
        path, fmt = entry["path"], entry["format"]
        columns = [c for c in (entry.get("columns") or []) if COLUMN.search(c)]
        if not columns or path.startswith("datasets/wallet_index"):
            continue
        if not fmt.startswith(("csv", "jsonl")):
            unread[fmt] += 1   # parquet: the standard library cannot read it; the same rows exist as CSV in those folders
            continue
        read += 1
        for row in rows_of(path, fmt):
            for column in columns:
                value = row.get(column)
                if isinstance(value, str) and ADDRESS.fullmatch(value):
                    record = seen[value.lower()]
                    record["tables"].add(path)
                    record["owners"].add(entry["owner"])
                    record["columns"].add(column)
    activity = {r["wallet"].lower(): r for r in rows_of(ACTIVITY, "csv")}
    ledger = {r["account"].lower(): r for r in rows_of(LEDGER, "csv")}
    findings = defaultdict(Counter)
    for path in sorted(ROOT.glob("investigations/*/FINDINGS.md")):
        for section in re.split(r"(?m)^## ", path.read_text(encoding="utf-8"))[1:]:
            level = section.split("|")[1].strip() if section.count("|") >= 2 else ""
            if level in LEVELS:
                for address in {a.lower() for a in ADDRESS.findall(section)}:
                    findings[address][level] += 1
    registry = {}
    for name, key, label in (("protocol_contracts.json", "contracts", "name"), ("service_labels.json", "labels", "label")):
        for item in json.loads((ROOT / "phi_forensics" / "data" / name).read_text(encoding="utf-8"))[key]:
            registry[item["address"].lower()] = item[label]
    lines = []
    for address in sorted(seen):
        record, a, l = seen[address], activity.get(address, {}), ledger.get(address, {})
        lines.append({"address": address, "tables": len(record["tables"]), "investigations": len(record["owners"]),
                      "appears_in": ";".join(sorted(o.split("/")[-1] for o in record["owners"])), "columns": ";".join(sorted(record["columns"])),
                      "registry_label": registry.get(address, ""),
                      "activity_trades": a.get("n_trades", ""), "activity_buys": a.get("n_buy", ""), "activity_usd": a.get("usd", ""),
                      "activity_first_utc": utc(a.get("first_ts", "")), "activity_last_utc": utc(a.get("last_ts", "")),
                      "activity_markets": a.get("n_marches", ""),
                      "ledger_account_type": l.get("account_type", ""), "ledger_markets": l.get("markets", ""), "ledger_fills": l.get("fills", ""),
                      "ledger_trading_pnl": l.get("trading_pnl_known", ""), "ledger_pnl_status": l.get("trading_pnl_status", ""),
                      "ledger_cash_in": l.get("non_trading_cash_in", ""), "ledger_cash_out": l.get("non_trading_cash_out", ""),
                      **{f"findings_{level.lower()}": findings[address].get(level, "") for level in LEVELS}})
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(lines)
    packed = io.BytesIO()
    with gzip.GzipFile(fileobj=packed, mode="wb", mtime=0) as handle:   # mtime 0: the same rows give the same bytes
        handle.write(text.getvalue().encode("utf-8"))
    counts = {"addresses": len(lines), "tables_read": read, "tables_not_read": dict(unread),
              "in_two_investigations_or_more": sum(1 for r in lines if r["investigations"] >= 2),
              "with_activity": sum(1 for r in lines if r["activity_trades"] != ""), "with_ledger": sum(1 for r in lines if r["ledger_markets"] != ""),
              "cited_by_a_finding": sum(1 for r in lines if any(r[f"findings_{lv.lower()}"] != "" for lv in LEVELS)),
              "with_registry_label": sum(1 for r in lines if r["registry_label"])}
    return packed.getvalue(), document(counts)


def document(c):
    return f"""# Wallet index

Generated by `scripts/build_wallet_index.py`. Do not edit: run the script.

`datasets/wallet_index.csv.gz` has one row per address that a published table of this repository lists:
**{c['addresses']:,} addresses** from {c['tables_read']} tables. It joins figures the repository already holds. It adds no
observation and no judgement.

| Count | Addresses |
|---|---:|
| Listed by two investigations or more | {c['in_two_investigations_or_more']:,} |
| With trading activity in the markets of the edge study (`activity_*`) | {c['with_activity']:,} |
| With a trading result rebuilt from chain logs and reconciled (`ledger_*`) | {c['with_ledger']:,} |
| Cited by at least one published finding (`findings_*`) | {c['cited_by_a_finding']:,} |
| Named by the registry of protocol contracts and labelled services | {c['with_registry_label']:,} |

## Columns

| Column | Meaning | Source |
|---|---|---|
| `address` | Lower-case address. A trading wallet, a funder, a recipient, a contract or a service: see `columns`. | every table |
| `tables`, `investigations`, `appears_in` | Number of tables and of investigations or notes that list it, and their names. | `datasets/catalog.json` |
| `columns` | Names of the columns in which it appears (`wallet`, `funder`, `recipient`, ...). They say in which role a table lists it. | the tables |
| `registry_label` | Name of a protocol contract or of a labelled service. Empty means not in the short registry, not "a person". | `phi_forensics/data/` |
| `activity_trades`, `activity_buys`, `activity_usd`, `activity_first_utc`, `activity_last_utc`, `activity_markets` | Fills, buys, traded value, first and last fill and number of markets, inside the market universe of the edge study only. Not a lifetime figure. | `{ACTIVITY}` |
| `ledger_*` | Account type, markets, fills, trading result, its status, non-trading cash in and out, rebuilt from Polygon logs up to 2026-11-23 and reconciled against balances. | `{LEDGER}` |
| `findings_confirmed` ... `findings_unresolved` | Number of published findings of each evidence level whose text cites the address. A refuted finding is counted as refuted. | `investigations/*/FINDINGS.md` |

Query it without loading it: `python3 -m phi_forensics query_dataset --path datasets/wallet_index.csv.gz --where '{{"address": "0x..."}}'`.

## What it is not

- Not a census. An address is listed because an investigation studied it, or studied a market it traded in. Wallets
  that no investigation touched are absent, and the investigations chose their markets for a reason (large bets,
  contested events, one funding route). Rates computed on this index describe the index.
- Not a ranking and not a list of suspects. No column grades a wallet. A large result, a new wallet or a mention in a
  finding is not evidence of inside information; read the finding and its limits.
- Not complete histories. `activity_*` covers one study's markets. `ledger_*` exists for the {c['with_ledger']} accounts of one cohort.
  An empty cell means "not measured here", never zero.
- Not identities. An address is not a person, and two addresses in the same table are not thereby related.
- Tables not read: {c['tables_not_read'] or 'none'} (parquet copies of tables that are also published as CSV).
"""


if __name__ == "__main__":
    data, doc = build()
    if "--check" in sys.argv:
        def same(path, fresh):   # compressed bytes depend on the zlib build: what they hold is compared
            if not (ROOT / path).is_file():
                return False
            old = (ROOT / path).read_bytes()
            return gzip.decompress(old) == gzip.decompress(fresh) if path.suffix == ".gz" else old == fresh

        stale = [str(p) for p, new in ((INDEX, data), (DOC, doc.encode("utf-8"))) if not same(p, new)]
        print("wallet index up to date" if not stale else f"stale: {', '.join(stale)}; run scripts/build_wallet_index.py")
        sys.exit(1 if stale else 0)
    (ROOT / INDEX).write_bytes(data)
    (ROOT / DOC).write_text(doc, encoding="utf-8")
    print(f"{INDEX}: {len(data):,} bytes; {DOC} written")
