"""PM-L13, contrôle par reçus : Blockscout n'indexe pas tous les transferts USDC.e du proxy (vu : le retrait de 572 523,74 du
28/02/2026 et 5 des 7 livraisons Relay venues de Solana manquent à sa liste).

Méthode : pour chaque requête Relay lue dans resultats/pm_iran_l13/{proxy_relay_requests,aval_relay_financeur}.csv, reçu du
tx Polygon (entrée ou sortie, RPC public, archivé), extraction des journaux Transfer du jeton USDC.e dont une extrémité est le proxy.
Le jeton est celui du journal du retrait de référence (le contrat le plus représenté dans proxy_polygon_erc20.csv), jamais retapé.
Usage : PYTHONDONTWRITEBYTECODE=1 ~/.local/lib/openplanter/venv/bin/python scripts/pm_iran_l13_recus.py 0x1caa6a7ad0c6916aef7b67946de2e57ad24846a0
Sortie : resultats/pm_iran_l13/ledger_recus_polygon.csv
"""
import csv
import sys
from collections import Counter

from onchain import ROOT, evm

OUT = ROOT / "resultats/pm_iran_l13"
proxy = sys.argv[1].lower()
erc = list(csv.DictReader(open(OUT / "proxy_polygon_erc20.csv")))
token = Counter(r["token"] for r in erc).most_common(1)[0][0]
rel = list(csv.DictReader(open(OUT / "proxy_relay_requests.csv"))) + list(csv.DictReader(open(OUT / "aval_relay_financeur.csv")))
seen, rows = set(), []
for r in rel:
    for side, ch, tx in (("entree", r["out_chain"], r["out_tx"]), ("sortie", r["in_chain"], r["in_tx"])):
        if ch != "137" or not tx or tx in seen:
            continue
        seen.add(tx)
        rc, ref = evm("pm_iran_l13", "polygon", "eth_getTransactionReceipt", [tx])
        blk, _ = evm("pm_iran_l13", "polygon", "eth_getBlockByNumber", [rc["blockNumber"], False])
        ts = int(blk["timestamp"], 16)
        for lg in rc["logs"]:
            if lg["address"] == token and lg["topics"][0].startswith("0xddf252ad") and len(lg["topics"]) == 3:
                f, t = "0x" + lg["topics"][1][-40:], "0x" + lg["topics"][2][-40:]
                if proxy in (f, t):
                    rows.append({"relay_id": r["id"], "side": side, "utc": __import__("datetime").datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S"),
                                 "tx": tx, "from": f, "to": t, "usdc_e": int(lg["data"], 16) / 1e6, "status": rc["status"],
                                 "in_blockscout": any(e["tx"] == tx for e in erc)})
rows.sort(key=lambda x: x["utc"])
with open(OUT / "ledger_recus_polygon.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for x in rows:
    print(x["utc"], x["side"], x["from"][:10], x["to"][:10], x["usdc_e"], x["in_blockscout"])
print("entrées", sum(x["usdc_e"] for x in rows if x["side"] == "entree"), "sorties", sum(x["usdc_e"] for x in rows if x["side"] == "sortie"))
