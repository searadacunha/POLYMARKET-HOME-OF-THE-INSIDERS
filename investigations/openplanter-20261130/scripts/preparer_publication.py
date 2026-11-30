"""Construit le dossier d'origine publiable pour le dépôt Polymarket (enquête followup-20261113).

Seulement des données dérivées et vérifiées, en anglais : aucune réponse HTTP brute, aucun pseudonyme généré,
aucune clé (le dépôt refuse les caches HTTP et les champs de profil). La provenance des réponses brutes est gardée
par un index (URL expurgée, sha256, date). Les adresses et hashes sont tous relus dans resultats/.

Usage : python3 scripts/preparer_publication.py
"""
from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "resultats"
OUT = ROOT / "publication" / "followup-20261113"
USDC_POLY = "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359"


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    data = OUT / "data"
    fund = json.loads((R / "pm_nobel_financeur/resume.json").read_text())["adresse"]
    comptes = {c["proxy"]: c for c in csv.DictReader((R / "pm_nobel_comptes/comptes.csv").open())}
    owners = {o["proxy"]: o["owners"][0] for o in json.loads((R / "pm_nobel_comptes/proprietaires.json").read_text())}
    paris = [r for r in csv.DictReader((R / "pm_nobel_comptes/paris.csv").open()) if r["avant_annonce"] == "True"]
    first_buy = {}
    for r in sorted(paris, key=lambda r: r["utc"]):
        if r["side"] == "BUY" and "Machado" in (r["title"] or ""):
            first_buy.setdefault(r["proxy"], r)
    accounts = []
    for p, c in sorted(comptes.items(), key=lambda x: x[1]["premier_financement"]):
        fb = first_buy.get(p, {})
        accounts.append({"handle": c["nom"], "proxy": p, "safe_owner": owners[p], "owner_is_funder": owners[p] == fund,
                         "in_c7_public_roster": bool(c["connu_dossier_C7"]) or c["nom"] == "aenews0",
                         "profile_created_utc": c["profil_cree"], "first_funding_utc": c["premier_financement"],
                         "funded_usdc": c["finance_usdc"], "nobel_buy_cost_before_0900_utc": c["cout_nobel_avant"],
                         "redeemed_usdc": c["redeem_usdc"], "first_machado_buy_utc": fb.get("utc", ""),
                         "first_machado_buy_price": fb.get("price", ""), "first_machado_buy_tx": fb.get("tx", "")})
    write_csv(data / "nobel_accounts.csv", accounts)
    funding = [{"utc": r["timestamp"], "block": r["block"], "tx": r["tx"], "from": r["from"], "to": r["to"],
                "handle": comptes[r["to"]]["nom"], "usdc": r["amount"]}
               for r in csv.DictReader((R / "pm_nobel_financeur/flux.csv").open())
               if r["from"] == fund and r["asset_contract"] == USDC_POLY and r["to"] in comptes]
    write_csv(data / "nobel_funding_transfers.csv", funding)
    relay = [{"created_utc": r["createdAt"], "handle": r["nom"], "proxy": r["proxy"], "recipient": r["recipient"],
              "recipient_is_funder": r["vers_financeur"], "recipient_is_group_account": r["vers_compte_finance"],
              "usdc": r["montant_sortie"], "relay_request_id": r["request_id"], "in_tx": r["in_tx"]}
             for r in csv.DictReader((R / "pm_nobel_comptes/relay.csv").open())]
    write_csv(data / "nobel_relay_withdrawals.csv", relay)
    flows = [{"chain": "polygon", "utc": r["timestamp"], "block": r["block"], "tx": r["tx"], "from": r["from"], "to": r["to"],
              "asset": "USDC" if r["asset_contract"] == USDC_POLY else "POL", "amount": r["amount"],
              "counterparty_tag": (r["from_tags"] if r["to"] == fund else r["to_tags"])}
             for r in csv.DictReader((R / "pm_nobel_financeur/flux.csv").open())
             if r["asset_contract"] in (USDC_POLY, "") and float(r["amount"]) > 0]
    write_csv(data / "funder_polygon_flows.csv", flows)
    aa = json.loads((R / "pm_nobel_amont_aval/resume.json").read_text())
    (data / "funder_upstream_downstream.json").write_text(json.dumps(
        {"funder": fund, "capital_polygon_receipt": aa["capital"],
         "exits": [{k: s[k] for k in ("timestamp", "to", "to_tags", "amount", "tx")} | (
             {"across": {k: s["across"].get(k) for k in ("status", "originChainId", "destinationChainId", "depositId", "fillTx")}}
             if "across" in s else {}) for s in aa["aval"]]}, indent=1))
    prices = json.loads((R / "pm_nobel_comptes/prix_machado.json").read_text())
    (data / "machado_yes_price_history.json").write_text(json.dumps(
        {"token_id": prices["token_id"], "source": prices["url"],
         "history": [{"utc": datetime.fromtimestamp(p["t"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "price": p["p"]}
                     for p in prices["history"]]}, indent=0))
    own = json.loads((R / "pm_nobel_comptes/proprietaires_activite.json").read_text())
    write_csv(data / "owner_keys_activity.csv", [{"handle": o["compte"], "owner_key": o["proprietaire"],
                                                 "polygon_items": o["polygon"]["elements"], "ethereum_items": o["eth"]["elements"],
                                                 "touches_funder": o["polygon"]["touche_financeur"] or o["eth"]["touche_financeur"]}
                                                for o in own])
    # Ethereum : flux du financeur et de sa source (réponses Blockscout archivées), jetons officiels et ETH seulement
    def archived(case: str, url: str) -> dict:
        hit = None
        for line in (ROOT / "sources" / case / "INDEX.jsonl").open():
            r = json.loads(line)
            if r["url"].lower() == url.lower() and r["status"] == 200:
                hit = r
        body = hit["inline"] if hit.get("inline") is not None else __import__("gzip").decompress((ROOT / hit["file"]).read_bytes())
        return json.loads(body)
    off_eth = {"0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": ("USDC", 6), "0xae7ab96520de3a18e5e111b5eaab095312d7fe84": ("stETH", 18),
               "0x2260fac5e5542a773aa44fbcfedf7c193bc2c599": ("WBTC", 8)}
    eth_rows = []
    for addr, role in ((fund, "funder"),):
        for ep in ("transactions", "internal-transactions"):
            for it in archived("pm_nobel_c7", f"https://eth.blockscout.com/api/v2/addresses/{addr}/{ep}").get("items") or []:
                v = int(it.get("value") or 0) / 1e18
                if v >= 0.0005:
                    eth_rows.append({"chain": "ethereum", "utc": it["timestamp"], "tx": it.get("hash") or it.get("transaction_hash"),
                                     "from": it["from"]["hash"].lower(), "to": (it.get("to") or {}).get("hash", "").lower(),
                                     "asset": "ETH", "amount": v, "record": ep})
        for it in archived("pm_nobel_c7", f"https://eth.blockscout.com/api/v2/addresses/{addr}/token-transfers?type=ERC-20").get("items") or []:
            tok = ((it.get("token") or {}).get("address_hash") or "").lower()
            if tok in off_eth and int(it["total"]["value"]) > 0:
                sym, dec = off_eth[tok]
                eth_rows.append({"chain": "ethereum", "utc": it["timestamp"], "tx": it["transaction_hash"],
                                 "from": it["from"]["hash"].lower(), "to": it["to"]["hash"].lower(), "asset": sym,
                                 "amount": int(it["total"]["value"]) / 10 ** dec, "record": "token-transfers"})
    s_addr = next(r["from"] for r in eth_rows if r["asset"] == "ETH" and r["to"] == fund and r["amount"] > 10)
    s_items = archived("pm_nobel_c7", f"https://eth.blockscout.com/api/v2/addresses/{s_addr}/token-transfers?type=ERC-20").get("items") or []
    for it in s_items:
        tok = ((it.get("token") or {}).get("address_hash") or "").lower()
        if tok in off_eth and it["timestamp"].startswith("2025-10-09") and int(it["total"]["value"]) > 0:
            sym, dec = off_eth[tok]
            eth_rows.append({"chain": "ethereum", "utc": it["timestamp"], "tx": it["transaction_hash"], "from": it["from"]["hash"].lower(),
                             "to": it["to"]["hash"].lower(), "asset": sym, "amount": int(it["total"]["value"]) / 10 ** dec,
                             "record": "source token-transfers"})
    for it in archived("pm_nobel_c7", f"https://eth.blockscout.com/api/v2/addresses/{s_addr}/internal-transactions").get("items") or []:
        if it["timestamp"].startswith("2025-10-09") and int(it.get("value") or 0) > 0:
            eth_rows.append({"chain": "ethereum", "utc": it["timestamp"], "tx": it["transaction_hash"], "from": it["from"]["hash"].lower(),
                             "to": it["to"]["hash"].lower(), "asset": "ETH", "amount": int(it["value"]) / 1e18,
                             "record": "source internal-transactions"})
    write_csv(data / "funder_and_source_ethereum_flows.csv", sorted(eth_rows, key=lambda r: r["utc"]))
    # Ballon d'Or : aller-retour ChangeNOW de 0x3eaef6d5 (Base, puis la sortie Ethereum publiée dans walk_edges.csv)
    rt = [r for r in csv.DictReader((R / "pm_ballon_l2/edges.csv").open()) if r["chain"] == "base" and "0x3eaef6d5" in r["from"] + r["to"]]
    leg = [{"chain": "base", "utc": r["timestamp"], "tx": r["tx"], "from": r["from"], "to": r["to"], "asset": r["asset"],
            "amount": r["amount"], "source": "Blockscout Base, address 0x3eaef6d5"} for r in rt]
    dep = next(r["to"] for r in rt if r["from"].startswith("0x3eaef6d5"))
    for it in archived("pm_ballon_l2", f"https://base.blockscout.com/api/v2/addresses/{dep}/transactions").get("items") or []:
        if it["from"]["hash"].lower() == dep:
            leg.append({"chain": "base", "utc": it["timestamp"], "tx": it["hash"], "from": dep, "to": it["to"]["hash"].lower(),
                        "asset": "ETH", "amount": int(it["value"]) / 1e18, "source": "Blockscout Base, single-use address"})
    we = ROOT / "entrees/polymarket/investigations/ballon-dor-flow-trace/sources/data/walk_edges.csv"
    for w in csv.DictReader(we.open()):
        if w["src"].lower().startswith("0xeba88149") and w["dst"].lower().startswith("0x3eaef6d5") and w["utc"].startswith("2024-12-17"):
            leg.append({"chain": "ethereum", "utc": w["utc"].replace(" ", "T") + "Z", "tx": w["tx"], "from": w["src"], "to": w["dst"], "asset": "ETH",
                        "amount": w["amount"], "source": "investigations/ballon-dor-flow-trace/sources/data/walk_edges.csv"})
    write_csv(data / "ballon_changenow_roundtrip.csv", sorted(leg, key=lambda r: r["utc"]))
    # Ballon d'Or : couverture et arêtes sur Base, Arbitrum, Optimism
    shutil.copy(R / "pm_ballon_l2/coverage.csv", data / "ballon_l2_coverage.csv")
    shutil.copy(R / "pm_ballon_l2/edges.csv", data / "ballon_l2_edges.csv")
    (data / "ballon_l2_summary.json").write_text((R / "pm_ballon_l2/summary.json").read_text())
    # Provenance des réponses brutes (sans les corps)
    prov = []
    for case in ("pm_nobel_c7", "pm_ballon_l2"):
        for line in (ROOT / "sources" / case / "INDEX.jsonl").open():
            r = json.loads(line)
            if r["status"] == 200:
                prov.append({"case": case, "fetched_at": r["fetched_at"], "url": r["url"], "sha256": r["sha256"]})
    write_csv(data / "raw_response_index.csv", prov)
    tools = OUT / "tools"
    tools.mkdir(parents=True)
    for s in ("onchain.py", "pm_nobel_c7.py", "pm_nobel_financeur.py", "pm_nobel_comptes.py", "pm_nobel_amont_aval.py",
              "pm_ballon_l2.py", "verifier_fiches.py"):
        shutil.copy(ROOT / "scripts" / s, tools / s)
    print("publication prête :", sorted(str(p.relative_to(OUT)) for p in OUT.rglob("*") if p.is_file()))


if __name__ == "__main__":
    main()
