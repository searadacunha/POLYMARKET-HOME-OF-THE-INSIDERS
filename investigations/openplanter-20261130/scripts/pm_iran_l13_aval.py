"""PM-L13, deuxième étape : nature des contreparties de sortie de 0xb89726bc… (Base) et requêtes Relay du financeur Base.

Question : où part l'argent retiré du proxy (via le destinataire Relay) et la boucle destinataire -> financeur Base -> proxy
est-elle fermée ? Lit resultats/pm_iran_l13/extremites_evm_token_transfers.csv (produit par pm_iran_l13_collect.py) ; aucune adresse
n'est retapée. Pour chaque contrepartie recevant >= 5 000 USDC du destinataire : fiche Blockscout (contrat ? étiquettes ?) et première
page (50) de ses transferts, pour voir si c'est un service (échange, pont) ou un portefeuille. Une requête Relay (user = financeur
Base) pour savoir où est passé le dépôt Relay du 20/03 qui n'est pas dans les requêtes du proxy.

Usage : PYTHONDONTWRITEBYTECODE=1 ~/.local/lib/openplanter/venv/bin/python scripts/pm_iran_l13_aval.py
Sorties : resultats/pm_iran_l13/aval_contreparties.csv, aval_relay_financeur.csv, aval_resume.json
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict

from onchain import ROOT, http_json

CASE = "pm_iran_l13"
OUT = ROOT / "resultats" / CASE
rows = list(csv.DictReader(open(OUT / "extremites_evm_token_transfers.csv")))
relay = list(csv.DictReader(open(OUT / "proxy_relay_requests.csv")))
dest = next(r["recipient"].lower() for r in relay if r["recipient"].lower().startswith("0x") and r["out_chain"] == "8453")
fund = next(r["user"].lower() for r in relay if r["user"].startswith("0x"))
tot = defaultdict(float)
for r in rows:
    if r["chain"] == "8453" and r["symbol"] == "USDC" and r["from"] == dest and float(r["amount"]) >= 5000:
        tot[r["to"]] += float(r["amount"])
out = []
for a, v in sorted(tot.items(), key=lambda x: -x[1]):
    info, _ = http_json(CASE, f"https://base.blockscout.com/api/v2/addresses/{a}", pause=0.3)
    tt, _ = http_json(CASE, f"https://base.blockscout.com/api/v2/addresses/{a}/token-transfers", pause=0.3)
    cps = defaultdict(int)
    for it in tt.get("items", []):
        cps[it["from"]["hash"].lower()] += 1
        cps[it["to"]["hash"].lower()] += 1
    cps.pop(a, None)
    out.append({"address": a, "usdc_recu_du_destinataire": round(v, 2), "is_contract": info.get("is_contract"), "name": info.get("name"),
                "ens": info.get("ens_domain_name"), "tags": ";".join(t.get("name", "") for t in info.get("public_tags") or []),
                "first_page_transfers": len(tt.get("items", [])), "more_pages": bool(tt.get("next_page_params")),
                "distinct_counterparties_p1": len(cps)})
with open(OUT / "aval_contreparties.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
rel, ref = http_json(CASE, f"https://api.relay.link/requests/v2?user={fund}&limit=50", pause=0.3)
rr = []
for r in rel.get("requests", []):
    d = r.get("data", {})
    ins, outs = d.get("inTxs", []), d.get("outTxs", [])
    rr.append({"id": r["id"], "status": r.get("status"), "utc": r["createdAt"][:19], "user": r.get("user"), "recipient": d.get("recipient"),
               "in_chain": ins[0]["chainId"] if ins else None, "in_tx": ins[0]["hash"] if ins else None,
               "out_chain": outs[0]["chainId"] if outs else None, "out_tx": outs[0]["hash"] if outs else None,
               "amount_in": d.get("metadata", {}).get("currencyIn", {}).get("amountFormatted"),
               "amount_out": d.get("metadata", {}).get("currencyOut", {}).get("amountFormatted")})
if rr:
    with open(OUT / "aval_relay_financeur.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rr[0]))
        w.writeheader()
        w.writerows(rr)
json.dump({"destinataire": dest, "financeur_base": fund, "relay_requetes_financeur": len(rr), "archive_relay": ref["file"],
           "continuation": rel.get("continuation")}, open(OUT / "aval_resume.json", "w"), indent=1)
print(dest, fund, len(out), "contreparties,", len(rr), "requêtes Relay du financeur")
