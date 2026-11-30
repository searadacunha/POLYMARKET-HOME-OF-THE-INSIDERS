"""Graphe des relations vérifiées (nouvelles découvertes de cet espace), exportable.

Chaque arête vient d'un fichier de résultats ou d'une réponse archivée, avec sa transaction (ou son identifiant
d'ordre), sa chaîne, son montant, son horodatage, son statut et sa source. Aucune adresse n'est retapée.
Sorties : graphe/{nodes.csv,edges.csv,graph.graphml,graph.json} (JSON au format éléments Cytoscape).

Usage : python3 scripts/construire_graphe.py   (networkx requis : ~/.local/lib/openplanter/venv/bin/python)
"""
from __future__ import annotations

import csv
import gzip
import json

import networkx as nx

from onchain import ROOT

R = ROOT / "resultats"
OUT = ROOT / "graphe"
USDC_POLY = "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359"
OFF_ETH = {"0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": "USDC"}


def archived(case: str, url_prefix: str) -> dict:
    """Dernière réponse archivée dont l'URL commence par url_prefix."""
    hit = None
    for line in (ROOT / "sources" / case / "INDEX.jsonl").open():
        r = json.loads(line)
        if r["url"].lower().startswith(url_prefix.lower()) and r["status"] == 200:
            hit = r
    if not hit:
        raise SystemExit(f"réponse archivée introuvable : {url_prefix}")
    return json.loads(hit["inline"] if hit.get("inline") is not None else gzip.decompress((ROOT / hit["file"]).read_bytes()))


def main() -> None:
    G = nx.MultiDiGraph()
    node = lambda a, **kw: G.add_node(a.lower(), **{**G.nodes.get(a.lower(), {}), **kw})

    def edge(a, b, **kw):
        node(a)
        node(b)
        G.add_edge(a.lower(), b.lower(), **{k: ("" if v is None else v) for k, v in kw.items()})

    # --- Nobel 2025 : comptes, propriétaires, financeur, relais
    comptes = list(csv.DictReader((R / "pm_nobel_comptes/comptes.csv").open()))
    fund = json.loads((R / "pm_nobel_financeur/resume.json").read_text())["adresse"]
    node(fund, label="Financeur commun Nobel 2025 (propriétaire du Safe de 6741)", role="financeur", dossier="nobel-2025")
    for c in comptes:
        node(c["proxy"], label=f"Polymarket {c['nom']}", role="proxy_polymarket", dossier="nobel-2025",
             profil_cree=c["profil_cree"], connu_dossier_C7=c["connu_dossier_C7"])
    for o in json.loads((R / "pm_nobel_comptes/proprietaires.json").read_text()):
        for k in o["owners"]:
            if k.startswith("0x"):
                if k.lower() != fund:
                    node(k, label=f"clé propriétaire de {o['nom']}", role="cle_proprietaire", dossier="nobel-2025")
                edge(k, o["proxy"], type="proprietaire_safe", chaine="polygon", statut="CONFIRME",
                     preuve="eth_call getOwners() (0xa0e67e2b) sur le proxy", source="resultats/pm_nobel_comptes/proprietaires.json")
    for r in csv.DictReader((R / "pm_nobel_financeur/flux.csv").open()):
        if r["asset_contract"] not in (USDC_POLY, "") or float(r["amount"]) <= 0:
            continue
        tags = r["from_tags"] if r["to"] == fund else r["to_tags"]
        other = r["from"] if r["to"] == fund else r["to"]
        if other not in G:
            node(other, label=tags or "", role="contrepartie", dossier="nobel-2025")
        edge(r["from"], r["to"], type="transfert", chaine="polygon", actif=r["asset"], montant=float(r["amount"]),
             utc=r["timestamp"], tx=r["tx"], statut="CONFIRME", source="resultats/pm_nobel_financeur/flux.csv")
    for r in csv.DictReader((R / "pm_nobel_comptes/relay.csv").open()):
        if r["status"] == "success":
            edge(r["proxy"], r["recipient"], type="ordre_relay", chaine=f"polygon->{r['chaine_sortie']}", actif="USDC",
                 montant=float(r["montant_sortie"]), utc=r["createdAt"], tx=r["in_tx"], ordre=r["request_id"],
                 statut="CONFIRME", source="resultats/pm_nobel_comptes/relay.csv (api.relay.link requests/v2)")
    # Ethereum : capital (S -> F), conversion, pont Across, sorties vers la trésorerie.
    txs = archived("pm_nobel_c7", f"https://eth.blockscout.com/api/v2/addresses/{fund}/transactions")
    tts = archived("pm_nobel_c7", f"https://eth.blockscout.com/api/v2/addresses/{fund}/token-transfers")
    for it in txs.get("items") or []:
        v = int(it.get("value") or 0) / 1e18
        if v >= 0.005:
            edge(it["from"]["hash"], it["to"]["hash"], type="transfert", chaine="ethereum", actif="ETH", montant=v,
                 utc=it["timestamp"], tx=it["hash"], statut="CONFIRME", source="sources/pm_nobel_c7 (eth.blockscout)")
    for it in tts.get("items") or []:
        tok = ((it.get("token") or {}).get("address_hash") or "").lower()
        if tok in OFF_ETH and int(it["total"]["value"]) > 0:
            edge(it["from"]["hash"], it["to"]["hash"], type="transfert", chaine="ethereum", actif=OFF_ETH[tok],
                 montant=int(it["total"]["value"]) / 1e6, utc=it["timestamp"], tx=it["transaction_hash"], statut="CONFIRME",
                 source="sources/pm_nobel_c7 (eth.blockscout)")
    aa = json.loads((R / "pm_nobel_amont_aval/resume.json").read_text())
    for s in aa["aval"]:
        if s.get("profil"):
            node(s["to"], label="Trésorerie (sorties après l'annonce)", role="tresorerie", dossier="nobel-2025")
    # --- Ballon d'Or : aller-retour ChangeNOW de 0x3eaef6d5 sur Base (L02)
    for r in csv.DictReader((R / "pm_ballon_l2/edges.csv").open()):
        if r["chain"] == "base" and "0x3eaef6d5" in r["from"] + r["to"]:
            edge(r["from"], r["to"], type="transfert", chaine="base", actif=r["asset"], montant=float(r["amount"]),
                 utc=r["timestamp"], tx=r["tx"], statut="CONFIRME", source="resultats/pm_ballon_l2/edges.csv",
                 etiquette_contrepartie=r["from_tags"] or r["to_tags"])
    dep = archived("pm_ballon_l2", "https://base.blockscout.com/api/v2/addresses/0x4450ff76f8bea943aca0e61208be7328da6f1d8f/transactions")
    for it in dep.get("items") or []:
        edge(it["from"]["hash"], it["to"]["hash"], type="transfert", chaine="base", actif="ETH",
             montant=int(it.get("value") or 0) / 1e18, utc=it["timestamp"], tx=it["hash"], statut="CONFIRME",
             source="sources/pm_ballon_l2 (base.blockscout)")
    # --- Dark-MAGA : livraisons deBridge vérifiées sur BSC (OL07)
    for r in csv.DictReader((R / "dm_debridge_ol07/ordres.csv").open()):
        edge("8YSi5yNRN2KMbGU7Q3i5w9W6fTRxnk1qatQ5YmzS5da7", r["destinataire"], type="ordre_debridge", chaine="solana->bsc",
             actif=r["recoit"], utc=r["livraison_utc"], tx=r["tx_livraison"], ordre=r["order_id"],
             statut="CONFIRME" if r.get("order_id_dans_logs") == "True" else "SOUTENU", source="resultats/dm_debridge_ol07/ordres.csv")
    OUT.mkdir(exist_ok=True)
    nodes = [{"id": n, **d} for n, d in G.nodes(data=True)]
    edges = [{"source": a, "target": b, **d} for a, b, d in G.edges(data=True)]
    for name, rows in (("nodes.csv", nodes), ("edges.csv", edges)):
        with (OUT / name).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            w.writeheader()
            w.writerows(rows)
    H = nx.MultiDiGraph()
    H.add_nodes_from((n, {k: str(v) for k, v in d.items()}) for n, d in G.nodes(data=True))
    H.add_edges_from((a, b, {k: str(v) for k, v in d.items()}) for a, b, d in G.edges(data=True))
    nx.write_graphml(H, OUT / "graph.graphml")
    (OUT / "graph.json").write_text(json.dumps({"elements": [{"data": n} for n in nodes] +
                                                [{"data": {"id": f"e{i}", **e}} for i, e in enumerate(edges)]}, ensure_ascii=False, indent=1))
    print(f"{G.number_of_nodes()} nœuds, {G.number_of_edges()} arêtes -> {OUT}")


if __name__ == "__main__":
    main()
