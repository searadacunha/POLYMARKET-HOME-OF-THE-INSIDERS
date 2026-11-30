"""Piste PM-L13 (Polymarket, Iran) : le compte « +500k » 0x1caa6a7a… (IR-G39-EXTRA, UNRESOLVED au dépôt).

Question : où va et d'où vient l'argent du proxy 0x1caa6a7a… (sorties 575 023,74 le 28/02/2026 vers 0xb89726bc…,
financements depuis Solana et 0xd0b9d7cc…), et existe-t-il un lien DIRECT (même adresse, transfert entre eux) avec les 38
comptes et leurs destinataires, le bénéficiaire du cluster E (4dLZQynk…), les 8 comptes Maduro/Iran ou le financeur F Nobel ?

Méthode : toutes les adresses sont lues dans les fichiers (jamais retapées) : proxy = argument ; contreparties = données.
 1. Polygon (Blockscout v2) : tous les transferts ERC-20 du proxy ; Relay : une page de requêtes du proxy (1 appel).
 2. Les requêtes Relay donnent les extrémités : financeur Solana, financeur Base, destinataire des sorties (adresses lues dans la
    réponse Relay, pas retapées). Historiques complets : Base (Blockscout) pour financeur et destinataire, Solana (getTransaction
    jsonParsed) pour le financeur Solana.
 3. Jeu de référence = toutes les adresses des fichiers publiés importés (entrees/polymarket/…) et de resultats/pm_nobel_financeur ;
    intersection exacte (casse EVM normalisée) avec toutes les contreparties collectées.
Un service partagé (pont, solveur Relay, échange, routeur) est une frontière, jamais un lien.

Usage : PYTHONDONTWRITEBYTECODE=1 ~/.local/lib/openplanter/venv/bin/python scripts/pm_iran_l13_collect.py 0x1caa6a7ad0c6916aef7b67946de2e57ad24846a0
Sorties : resultats/pm_iran_l13/*.csv|json ; archives dans sources/pm_iran_l13/.
"""
from __future__ import annotations

import csv
import json
import re
import sys
import urllib.parse
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from onchain import ROOT, SOLANA_PUBLIC, http_json, rpc

CASE = "pm_iran_l13"
OUT = ROOT / "resultats" / CASE
OUT.mkdir(parents=True, exist_ok=True)
ENT = ROOT / "entrees" / "polymarket"
EVM = re.compile(r"0x[0-9a-fA-F]{40}")
SOL = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
HOSTS = {137: "polygon.blockscout.com", 8453: "base.blockscout.com", 1: "eth.blockscout.com",
         42161: "arbitrum.blockscout.com", 10: "optimism.blockscout.com"}
MAX_PAGES = 40
SOL_TX_CAP = 30  # le nœud public limite fortement le débit : les 30 plus anciennes transactions (reste = WORK_LEFT, déclaré dans la fiche)


def sol(method: str, params: list):
    """RPC Solana public seul, pas de 3 s : les clés Helius du pool renvoient 429 (constaté le 13/11), le nœud public répond si on
    l'espace. Relances espacées de http_json ; un échec définitif lève (jamais de valeur vide)."""
    return rpc(CASE, SOLANA_PUBLIC, method, params, retries=7, pause=3.0)


def utc(ts) -> str:
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def pages(host: str, addr: str, ep: str, extra: dict | None = None) -> tuple[list, bool]:
    items, params, trunc = [], dict(extra or {}), False
    for i in range(MAX_PAGES):
        q = "?" + urllib.parse.urlencode(params) if params else ""
        d, _ = http_json(CASE, f"https://{host}/api/v2/addresses/{addr}/{ep}{q}", pause=0.3)
        items += d.get("items") or []
        nxt = d.get("next_page_params")
        if not nxt:
            return items, False
        params = {**(extra or {}), **nxt}
    return items, True


def tt_rows(chain: int, items: list) -> list[dict]:
    rows = []
    for it in items:
        tok = it.get("token") or {}
        dec = it.get("total", {}).get("decimals") or tok.get("decimals")
        val = it.get("total", {}).get("value")
        amt = int(val) / 10 ** int(dec) if val is not None and dec not in (None, "") else None
        rows.append({"chain": chain, "utc": (it.get("timestamp") or "")[:19].replace("T", " "),
                     "from": it["from"]["hash"].lower(), "to": it["to"]["hash"].lower(),
                     "token": (tok.get("address_hash") or tok.get("address") or "").lower(), "symbol": tok.get("symbol"),
                     "type": tok.get("type"), "holders": tok.get("holders_count"), "amount": amt,
                     "tx": it.get("transaction_hash") or it.get("tx_hash"),
                     "from_label": it["from"].get("name") or "", "to_label": it["to"].get("name") or "",
                     "from_contract": it["from"].get("is_contract"), "to_contract": it["to"].get("is_contract")})
    return rows


def write_csv(name: str, rows: list[dict]) -> None:
    if not rows:
        return
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def reference_set() -> dict[str, set[str]]:
    """adresse (EVM minuscule ou Solana exacte) -> ensemble des sources de référence où elle apparaît."""
    ref: dict[str, set[str]] = defaultdict(set)
    files = {
        "g38_deposit_origins": ENT / "research_notes/financial-links-replay-2026-11-07/data/g38_deposit_origins.csv",
        "VERIFIED_FINANCIAL_FINDINGS": ENT / "VERIFIED_FINANCIAL_FINDINGS.md",
        "g38_accounts": ENT / "research_notes/x-history-2026-11-06/verification/data/g38_accounts.csv",
        "maduro_TABLE2": ENT / "investigations/maduro-iran/sources/phase2/TABLE2_polymarket_accounts.csv",
        "clusterE_transactions": ENT / "research_notes/iran-cluster-e-network-2026-11-05/transactions.csv",
        "clusterE_accounts": ENT / "research_notes/iran-cluster-e-network-2026-11-05/accounts.csv",
        "solana_beneficiary_tx": ENT / "research_notes/iran-solana-beneficiary-2026-11-05/transactions.csv",
        "nobel_F_flux": ROOT / "resultats/pm_nobel_financeur/flux.csv",
        "nobel_F_resume": ROOT / "resultats/pm_nobel_financeur/resume.json",
    }
    for tag, p in files.items():
        txt = p.read_text(errors="replace")
        for a in EVM.findall(txt):
            ref[a.lower()].add(tag)
        for a in SOL.findall(txt):
            if not a.startswith("0x") and not a.isdigit() and len(a) >= 40:
                ref[a].add(tag)
    return ref


def main() -> None:
    proxy = sys.argv[1].lower()
    # 1. Polygon : transferts ERC-20 du proxy
    items, trunc = pages(HOSTS[137], proxy, "token-transfers", {"type": "ERC-20"})
    poly = tt_rows(137, items)
    write_csv("proxy_polygon_erc20.csv", poly)
    print("polygon erc20 :", len(poly), "tronqué" if trunc else "complet")
    # 2. Relay : une page (limite 50), extrémités lues dans la réponse
    rel, rref = http_json(CASE, f"https://api.relay.link/requests/v2?user={proxy}&limit=50", pause=0.3)
    reqs = rel.get("requests", [])
    rrows, ends = [], defaultdict(set)
    for r in reqs:
        d = r.get("data", {})
        ins, outs = d.get("inTxs", []), d.get("outTxs", [])
        rrows.append({"id": r["id"], "status": r.get("status"), "utc": r["createdAt"][:19], "user": r.get("user"),
                      "recipient": d.get("recipient") or r.get("recipient"),
                      "in_chain": ins[0]["chainId"] if ins else None, "in_tx": ins[0]["hash"] if ins else None,
                      "out_chain": outs[0]["chainId"] if outs else None, "out_tx": outs[0]["hash"] if outs else None,
                      "amount_in": d.get("metadata", {}).get("currencyIn", {}).get("amountFormatted"),
                      "sym_in": d.get("metadata", {}).get("currencyIn", {}).get("currency", {}).get("symbol"),
                      "amount_out": d.get("metadata", {}).get("currencyOut", {}).get("amountFormatted"),
                      "sym_out": d.get("metadata", {}).get("currencyOut", {}).get("currency", {}).get("symbol")})
    write_csv("proxy_relay_requests.csv", rrows)
    print("relay requêtes :", len(rrows), "archive", rref["file"], "continuation" if rel.get("continuation") else "complet")
    users = {r["user"] for r in rrows if r["user"] and r["user"].lower() != proxy}
    recips = {r["recipient"] for r in rrows if r["recipient"] and r["recipient"].lower() != proxy}
    print("autres utilisateurs Relay (financeurs) :", users, "| destinataires de sortie :", recips)
    # 3. Historiques des extrémités
    ext_rows, counter = [], defaultdict(lambda: defaultdict(float))
    evm_ends = sorted({a.lower() for a in users | recips if a.startswith("0x")})
    for a in evm_ends:
        for ch in (8453, 137):
            its, tr = pages(HOSTS[ch], a, "token-transfers")
            rows = tt_rows(ch, its)
            print("  ", HOSTS[ch], a[:10], len(rows), "tronqué" if tr else "complet")
            for r in rows:
                r["endpoint"] = a
            ext_rows += rows
    write_csv("extremites_evm_token_transfers.csv", ext_rows)
    sol_ends = sorted({a for a in users if not a.startswith("0x")})
    sol_rows = []
    for a in sol_ends:
        sigs, before = [], None
        for _ in range(3):  # plafond 3 000 signatures
            prm = {"limit": 1000, **({"before": before} if before else {})}
            s, _ = sol("getSignaturesForAddress", [a, prm])
            sigs += s
            if len(s) < 1000:
                break
            before = s[-1]["signature"]
        print("  solana", a[:8], len(sigs), "signatures")
        sigs.sort(key=lambda x: x["blockTime"])  # plus anciennes d'abord : les financements précèdent les sorties
        for s in sigs[:SOL_TX_CAP]:
            if s.get("err"):
                continue
            tx, _ = sol("getTransaction", [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}])
            if not tx:
                continue
            keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
            pre, post = tx["meta"]["preBalances"], tx["meta"]["postBalances"]
            for i, k in enumerate(keys):
                dlt = (post[i] - pre[i]) / 1e9
                if abs(dlt) >= 0.01:
                    sol_rows.append({"endpoint": a, "sig": s["signature"], "utc": utc(s["blockTime"]), "account": k, "sol_delta": dlt,
                                     "signer": tx["transaction"]["message"]["accountKeys"][i].get("signer")})
            tb = defaultdict(float)
            for side, sg in (("preTokenBalances", -1), ("postTokenBalances", 1)):
                for b in tx["meta"].get(side) or []:
                    tb[(b.get("owner"), b["mint"])] += sg * float(b["uiTokenAmount"]["uiAmount"] or 0)
            for (o, m), v in tb.items():
                if abs(v) >= 1:
                    sol_rows.append({"endpoint": a, "sig": s["signature"], "utc": utc(s["blockTime"]), "account": o, "token_mint": m,
                                     "token_delta": v})
    if sol_rows:
        keys = sorted({k for r in sol_rows for k in r})
        with open(OUT / "extremites_solana_deltas.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(sol_rows)
    # 4. Intersection avec la référence
    ref = reference_set()
    seen: dict[str, set[str]] = defaultdict(set)
    for r in poly:
        seen[r["from"]].add("proxy_polygon"); seen[r["to"]].add("proxy_polygon")
    for r in ext_rows:
        seen[r["from"]].add("ext:" + r["endpoint"][:10]); seen[r["to"]].add("ext:" + r["endpoint"][:10])
    for r in sol_rows:
        if r.get("account"):
            seen[r["account"]].add("sol:" + r["endpoint"][:8])
    for a in list(users | recips):
        seen[a.lower() if a.startswith("0x") else a].add("relay_endpoint")
    hits = [{"address": a, "seen_in": ";".join(sorted(s)), "reference": ";".join(sorted(ref[a]))} for a, s in seen.items() if a in ref]
    write_csv("intersection_reference.csv", hits)
    print("intersection avec la référence :", len(hits))
    for h in hits:
        print("  ", h)
    json.dump({"proxy": proxy, "polygon_rows": len(poly), "polygon_truncated": trunc, "relay_requests": len(rrows),
               "relay_users": sorted(users), "relay_recipients": sorted(recips), "reference_size": len(ref),
               "intersection": hits}, open(OUT / "resume.json", "w"), indent=1)


if __name__ == "__main__":
    main()
