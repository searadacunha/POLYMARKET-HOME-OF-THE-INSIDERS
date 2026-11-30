#!/usr/bin/env python3
"""Offline check of phi_forensics.addresses against address kinds established by earlier case work of this repository.

Reads only published files of the repository, verifies their SHA-256 against inputs.sha256, rebuilds the transfer rows,
classifies every address and compares the result with comparison.csv and results.json. Exit code 0 only when every
input hash and every output line match. No network.

    python3 -B research_notes/toolkit-validation-20261129/deposit_addresses/verify.py           # check
    python3 -B research_notes/toolkit-validation-20261129/deposit_addresses/verify.py --write   # regenerate the outputs
"""
import csv, gzip, hashlib, io, json, sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from phi_forensics.addresses import DEPOSIT, NOT_SHOWN, SHARED, classify, fan_in, identity  # noqa: E402

IRAN = "research_notes/iran-solana-beneficiary-2026-11-05"
PROOF = "investigations/changenow-proof/sources"
OUTFLOWS = "investigations/changenow-outflows/sources/state"
BENCH = "investigations/ledger-benchmark-20261128/sources/data/collateral_full"
SYSTEM = "11111111111111111111111111111111"
MINTS = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT"}
HW4, PAYIN, RELAY_7E67 = ("0xeba88149813bec1cccccfdb0dacefaaa5de94cb1", "0x3f3ee0a9cac2d01db44001eca3e8382fbe40207b",
                          "0x7e67df45e0a0bab092cbb2ff045f8aa8dfab6e23")
# Kinds established by the case work, with where; "expected" is the answer the function should give (None: not scored).
SOLANA = {
    "Agnhk1VsurW1ic3YNDtp3NeLTGYCiaaUwpRSKag9PdpV": ("exchange deposit address (Bybit)", "REPORT.md N2, N4; verify.py check bybit_deposit_sweeps_and_gas", DEPOSIT),
    "CCQQKc4vw527ehZZhQidZZT9LEzKr4Ca7bZNwJv6BmBR": ("exchange deposit address (Crypto.com)", "REPORT.md N5", DEPOSIT),
    "CfbJH31xEo3nWD31YfG6eSCs3Ddqga7h8hDnFmNB6AGW": ("Polymarket bridge deposit address of one account", "labels.csv", DEPOSIT),
    "GwK2P6e9LRN8F6nkHLSL8maXtcrZbdCJSKh7ymRVt2fd": ("Polymarket bridge deposit address of one account", "labels.csv", DEPOSIT),
    "iGdFcQoyR2MwbXMHQskhmNsqddZ6rinsipHc4TNSdwu": ("exchange hot wallet (Bybit Hot Wallet 10)", "REPORT.md N2; check bybit_wallets_behave_as_service", SHARED),
    "5tzFkiKscXHK5ZXCGbXZxdw7gTjjD1mBwuoFbhUvuAi9": ("exchange hot wallet (Binance Hot Wallet 2)", "labels.csv", SHARED),
    "6LY1JzAFVZsP2a2xKrtU6znQMQ5h4i7tocWdgrkZzkzF": ("exchange hot wallet (Kraken Hot Wallet 1)", "labels.csv", SHARED),
    "BmFdpraQhkiDQE6SnfG5omcA1VwzqfXrwtNYBwWTymy6": ("exchange hot wallet (KuCoin Hot Wallet 2)", "labels.csv", SHARED),
    "BhwuB5KYbEgDLHYwCGdet3TcUipjxExDQK3hDqtd78Qv": ("exchange gas distributor (Bybit)", "REPORT.md N2; check bybit_wallets_behave_as_service", SHARED),
    "4dLZQynk9SZJf6PCAV73828TZHGJaf9kWgpKVUzV4Fwy": ("personal pass-through wallet, not a shared deposit address", "REPORT.md N1, N2", NOT_SHOWN),
    "98jocp4jVAkpnD9uuhFYrwPksirqg3dDTnMMSd7bm5PG": ("unlabelled wallet", "labels.csv", NOT_SHOWN),
    "GJrHw6wSnrMUN9hqgui6cjy9ZR7gbXjA8md8Bd8rHLrK": ("personal memecoin trading wallet", "REPORT.md N4", NOT_SHOWN),
    "CN5kywyqAzQD7bN6SPTB5r8r6UL6GKfpDvujYBdqv5j9": ("unlabelled high-traffic relay, role undetermined", "REPORT.md N3", None),
}
FIELDS = ["group", "address", "chain", "established_kind", "established_by", "expected", "kind", "agree", "rule", "receipts",
          "payments", "senders", "recipients", "gas_payers", "tokens", "destinations", "median_delay_seconds"]
read = {}


def data(path):
    """Bytes of a repository file, remembered for the input list."""
    raw = (ROOT / path).read_bytes()
    read[path] = hashlib.sha256(raw).hexdigest()
    return raw


def epoch(ts):
    """Seconds from an integer, a numeric string or an ISO time."""
    text = str(ts)
    return int(text) if text.isdigit() else int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


def solana_rows(address):
    """SOL system transfers and USDC/USDT token transfers of the successful transactions archived for an address."""
    txs = {}
    for page in sorted((ROOT / IRAN / "evidence/sol" / address).glob("gtfa_*_p*.json")):
        if not page.name.endswith(".meta.json"):
            for tx in json.loads(data(str(page.relative_to(ROOT))))["result"]["data"]:
                txs[tx["transaction"]["signatures"][0]] = tx
    rows, unresolved = [], 0
    for sig, tx in txs.items():
        if tx["meta"]["err"] is not None:
            continue
        keys = [k["pubkey"] if isinstance(k, dict) else k for k in tx["transaction"]["message"]["accountKeys"]]
        loaded = tx["meta"].get("loadedAddresses") or {}
        keys += loaded.get("writable", []) + loaded.get("readonly", [])
        owners = {keys[b["accountIndex"]]: (b.get("owner"), b["mint"])
                  for b in (tx["meta"].get("preTokenBalances") or []) + (tx["meta"].get("postTokenBalances") or [])}
        steps = list(tx["transaction"]["message"]["instructions"])
        for group in tx["meta"].get("innerInstructions") or []:
            steps += group["instructions"]
        for index, step in enumerate(steps):
            parsed = step.get("parsed")
            if not isinstance(parsed, dict) or parsed.get("type") not in ("transfer", "transferChecked"):
                continue
            info = parsed["info"]
            if step.get("programId") == SYSTEM:
                frm, to, token, amount = info["source"], info["destination"], "SOL", int(info["lamports"])
            elif step.get("program") == "spl-token":
                # a source account created and closed inside the transaction has no balance entry: its signer owns it
                signer = info.get("authority") or info.get("multisigAuthority")
                (frm, mint), (to, _) = owners.get(info["source"], (signer, None)), owners.get(info["destination"], (None, None))
                token = MINTS.get(info.get("mint") or mint)
                if token is None:
                    continue
                if frm is None or to is None:
                    unresolved += 1
                    continue
                amount = int(info["tokenAmount"]["amount"] if "tokenAmount" in info else info["amount"])
            else:
                continue
            rows.append({"tx": sig, "log_index": index, "block": tx["slot"], "ts": tx["blockTime"], "token": token,
                         "amount_raw": amount, "from": frm, "to": to})
    return rows, unresolved


def solana_cases(tokens):
    """Every archived Solana address, classified on the rows of `tokens`, with fan-in from the archived destinations."""
    rows = {a: solana_rows(a) for a in SOLANA}
    kept = {a: [r for r in found if r["token"] in tokens] for a, (found, _) in rows.items()}
    # Keys follow identity(): Base58 case is preserved so two addresses that
    # differ only by case do not collapse. Senders are counted the same way.
    collects = {}
    for address, found in kept.items():
        senders = {identity(r["from"]) for r in found if identity(r["to"]) == identity(address)}
        collects[identity(address)] = len(senders)
    out = []
    for address, (kind, by, expected) in SOLANA.items():
        got = classify(address, kept[address], collects)
        out.append(("solana " + "+".join(tokens), address, "solana", kind, f"{IRAN}/{by}", expected, got,
                    f"{rows[address][1]} token transfers without a resolvable owner left out"))
    return out


def changenow_cases():
    """The tagged ChangeNOW deposit addresses whose two-transaction history p14 records, and the relay of F-004."""
    behave = {(r["address"], r["action"]): r for r in csv.DictReader(io.StringIO(data(f"{OUTFLOWS}/behave_cached.csv").decode()))}
    collects = {address: int(behave[(address, "txlist")]["uniq_sndr"]) for address in (HW4, PAYIN)}
    raw_out = {}
    for name in ("1_0x0fdf2b1b99835069d10b1d079cb7dae22ebf54af_txlist.csv.gz", "1_0x2a62ede37877c3a239448303cad86e8fad3b32e7_txlist.csv.gz"):
        for line in csv.reader(io.StringIO(gzip.decompress(data(f"{OUTFLOWS}/old_runs/out_full_outgoing_only_partial/{name}")).decode())):
            raw_out[line[2]] = {"ts": int(line[1]), "from": line[3], "to": line[4], "value": line[5]}
    out, mismatches = [], []
    for sib in json.loads(data(f"{PROOF}/state/p14.json"))["sib"]:
        address = sib["address"]
        if "sender" not in sib:
            out.append(("changenow p14", address, "ethereum", "ChangeNOW tagged deposit address", f"{PROOF}/state/p14.json", None, None,
                        f"{sib['tx']} transactions, rows not published"))
            continue
        sent = {"tx": sib["hash_out"], "log_index": None, "ts": sib["t_in"] + sib["delay"], "token": "ETH", "amount_raw": int(sib["value"]),
                "from": address, "to": sib["to"]}
        if sib["hash_out"] in raw_out:
            check = raw_out[sib["hash_out"]]
            if (check["ts"], check["from"], check["to"], int(check["value"])) != (sent["ts"], address, sent["to"], sent["amount_raw"]):
                mismatches.append(address)
        rows = [{"tx": f"p14-receipt-{address}", "log_index": None, "ts": sib["t_in"], "token": "ETH",
                 "amount_raw": int(sib["value"]) + sib["diff"], "from": sib["sender"], "to": address}, sent]
        out.append(("changenow p14", address, "ethereum", "ChangeNOW tagged deposit address",
                    f"{PROOF}/state/p14.json; reports/ATTRIBUTION_EVIDENCE.md section F", DEPOSIT, classify(address, rows, collects),
                    "rows rebuilt from p14 fields (sender, t_in, value, diff, delay, to); the receipt hash is not recorded"))
    relay = []
    for line in gzip.decompress(data(f"{PROOF}/state/study_rows.jsonl.gz")).decode().splitlines():
        r = json.loads(line)
        if RELAY_7E67 in (r["src"], r["dst"]) and r["chain"] == 1:
            relay.append({"tx": r["tx"], "log_index": None, "ts": epoch(r["ts"]), "token": "ETH", "amount_raw": int(r["raw"]),
                          "from": r["src"], "to": r["dst"]})
    out.append(("changenow relay", RELAY_7E67, "ethereum", "single-use relay, ChangeNOW deposit only a hypothesis",
                "investigations/changenow-proof/FINDINGS.md F-004", None, classify(RELAY_7E67, relay, collects),
                f"{len(relay)} rows archived in study_rows.jsonl.gz"))
    return out, mismatches


def benchmark_cases():
    """The benchmark's trading accounts on their full collateral history, fan-in counted among all of them."""
    accounts = {}
    for path in sorted((ROOT / BENCH).glob("*.json.gz")):
        found = json.loads(gzip.decompress(data(str(path.relative_to(ROOT)))))
        accounts[found["account"]] = found["collateral_in"] + found["collateral_out"]
    collects = fan_in([r for rows in accounts.values() for r in rows])
    return [("benchmark trading accounts", account, "polygon", "Polymarket trading account", f"{BENCH}/{account}.json.gz", NOT_SHOWN,
             classify(account, rows, collects), "fan-in counted among the benchmark accounts only, a lower bound") for account, rows in accounts.items()]


def table_addr(address):
    """Spelling used in the frozen comparison table: every address is lowercased.

    This is typography of the published archive only. Live identity joins in
    `classify` / `fan_in` use `identity` and require exact Base58 keys; this
    helper is not a join and is not a case-insensitive fallback. The frozen
    `comparison.csv` is not rewritten: kinds and counts stay a byte-identical
    rebuild. A reader of the table cannot recover original Base58 case.
    """
    return address.lower() if address else address


def line(case):
    """One row of comparison.csv."""
    group, address, chain, established, by, expected, got, note = case
    if got is None:
        return {"group": group, "address": address, "chain": chain, "established_kind": established, "established_by": by,
                "expected": "", "kind": "", "agree": "not run", "rule": note, **{k: "" for k in FIELDS[9:]}}
    f = got["features"]
    tokens = ";".join(f"{t}:{info['forwarded_share']:.4f}" if info["forwarded_share"] is not None else f"{t}:sent_only"
                      for t, info in sorted(f["tokens"].items()))
    largest = sorted(f["destinations"].items(), key=lambda d: -sum(d[1]["paid_raw"].values()))[:3]
    rule = got["rule"]
    for named in list(f.get("destinations") or {}) + list(f.get("gas_payers") or []) + [got.get("address") or ""]:
        if named and named != table_addr(named):
            rule = rule.replace(named, table_addr(named))
    return {"group": group, "address": address, "chain": chain, "established_kind": established, "established_by": by,
            "expected": expected or "", "kind": got["kind"],
            "agree": "not scored" if expected is None else ("yes" if got["kind"] == expected else "no"),
            "rule": rule + (f" [{note}]" if note else ""), "receipts": f["receipts"], "payments": f["payments"],
            "senders": f["senders"], "recipients": f["recipients"],
            "gas_payers": ";".join(sorted(table_addr(a) for a in (f["gas_payers"] or []))), "tokens": tokens,
            "destinations": ";".join(f"{table_addr(to)}:{info['collects_from']}" for to, info in largest),
            "median_delay_seconds": "" if not f["delay_seconds"] or f["delay_seconds"]["median"] is None else f["delay_seconds"]["median"]}


def build():
    """comparison.csv text, results.json object, and the consistency problems found while reading."""
    changenow, mismatches = changenow_cases()
    cases = solana_cases(("SOL", "USDC", "USDT")) + solana_cases(("SOL",)) + changenow + benchmark_cases()
    lines = [line(c) for c in cases]
    text = io.StringIO()
    writer = csv.DictWriter(text, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(lines)
    summary = {}
    for group in dict.fromkeys(l["group"] for l in lines):
        mine = [l for l in lines if l["group"] == group]
        summary[group] = {"addresses": len(mine), "agree": dict(Counter(l["agree"] for l in mine)),
                          "by_expected_and_kind": dict(sorted(Counter(f"{l['expected'] or '-'} -> {l['kind'] or '-'}" for l in mine).items()))}
    return text.getvalue(), {"summary": summary, "p14_rows_disagreeing_with_raw_outflow_rows": mismatches}, mismatches


def main():
    text, results, mismatches = build()
    inputs = "".join(f"{digest}  {path}\n" for path, digest in sorted(read.items()))
    outputs = {"comparison.csv": text, "results.json": json.dumps(results, indent=1, sort_keys=True) + "\n", "inputs.sha256": inputs}
    if "--write" in sys.argv:
        for name, content in outputs.items():
            (HERE / name).write_text(content)
        print(json.dumps(results["summary"], indent=1))
        return 0
    failures = [name for name, content in outputs.items() if (HERE / name).read_text() != content] + (["p14 rows"] if mismatches else [])
    print("FAIL: " + ", ".join(failures) if failures else f"PASS: {len(read)} inputs, {text.count(chr(10)) - 1} comparison rows")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
