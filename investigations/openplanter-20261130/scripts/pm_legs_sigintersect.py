"""Pistes L14 et L16 Polymarket : intersection des listes de signatures entre tronçons non tracés et cibles Solana.

Question : une transaction Solana contient-elle à la fois un tronçon non tracé (98jocp4j…, CN5kywyq…, J4t48znS…,
HfGp55mp…, ERgKoqmG…) et une adresse cible tirée des fichiers de données des dépôts (bénéficiaire du cluster E, dépôt
Bybit, cohorte Iran de 38 comptes, réseau Maduro/Iran de 8 comptes, portefeuilles de ricosuave666) ?

Méthode : getSignaturesForAddress des cibles Solana (plafond 3 000 signatures chacune) ; une signature commune à un
tronçon et à une cible est une transaction qui les implique tous deux. Test complet sur toute la période lue, sans
lire chaque transaction du tronçon (le RPC public est limité). Les services (hôtes d'échange, ponts, pools, programmes,
jetons) sont exclus des cibles : les atteindre est une frontière. La nature de chaque transaction commune est ensuite
lue par getTransaction (arêtes parsées de pm_legs_sol.edges_of).

Les listes de signatures des tronçons viennent de pm_legs_sol.py (fichiers <préfixe>_sigs.json) ; 98jocp4j… a été lu en
entier par getTransactionsForAddress (<préfixe>_edges.csv).

Usage : PYTHONDONTWRITEBYTECODE=1 ~/.local/lib/openplanter/venv/bin/python pm_legs_sigintersect.py
Sorties : resultats/pm_sig_intersect/{targets.json, intersections.json}
"""
from __future__ import annotations

import csv
import json
import re
import time
from pathlib import Path

import onchain
import pm_legs_sol as m

ROOT = m.ROOT
OUT = ROOT / "resultats" / "pm_sig_intersect"
B = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
LEGS = {"98jocp4j": "pm_iran_l14", "CN5kywyq": "pm_iran_l14", "J4t48znS": "pm_inca_l16", "HfGp55mp": "pm_inca_l16",
        "ERgKoqmG": "pm_inca_l16"}
SERVICE_KINDS = {"exchange_hot_wallet", "bridge", "privacy_pool", "exchange_deposit", "dex", "unlabeled_service_like"}


def b58len(s: str) -> int:
    n = 0
    for c in s:
        n = n * 58 + B.index(c)
    return len(n.to_bytes((n.bit_length() + 7) // 8, "big")) + len(s) - len(s.lstrip("1"))


def sol_targets() -> dict[str, set[str]]:
    tg = m.cibles()
    lab = {r["address"]: r["kind"] for r in csv.DictReader(open(ROOT / "entrees/polymarket/research_notes/iran-solana-beneficiary-2026-11-05/labels.csv"))
           if r["network"] == "solana"}
    out = {}
    for a, fam in tg.items():
        if a.startswith("0x") or len(a) < 32 or re.match(r"x[0-9a-f]{40,}$", a):
            continue
        try:
            if b58len(a) != 32:
                continue
        except ValueError:
            continue
        if fam == {"autre"} or lab.get(a) in SERVICE_KINDS or a.endswith("1111111111111111111111111"):
            continue  # jetons, programmes, services : frontières
        out[a] = fam
    return out


def sigs_of(case: str, addr: str, cap: int = 3000) -> list[str]:
    out, before = [], None
    while len(out) < cap:
        o = {"limit": min(1000, cap - len(out))}
        if before:
            o["before"] = before
        res, _ = onchain.solana(case, "getSignaturesForAddress", [addr, o], pause=1.0)
        out += [r["signature"] for r in res]
        if len(res) < o["limit"]:
            return out
        before = res[-1]["signature"]
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tg = sol_targets()
    legs = {m.resolve(p): p for p in LEGS}
    tg = {a: f for a, f in tg.items() if a not in legs}
    (OUT / "targets.json").write_text(json.dumps({a: sorted(f) for a, f in tg.items()}, indent=1))
    leg_sigs: dict[str, set[str]] = {}
    for addr, pre in legs.items():
        if pre == "98jocp4j":  # lu en entier par gTFA
            leg_sigs[addr] = {r["sig"] for r in csv.DictReader(open(ROOT / f"resultats/pm_iran_l14/{pre}_edges.csv"))}
        else:
            leg_sigs[addr] = {x[0] for x in json.loads((ROOT / f"resultats/{LEGS[pre]}/{pre}_sigs.json").read_text())}
    res_path = OUT / "intersections.json"
    res = json.loads(res_path.read_text()) if res_path.exists() else {"done": {}, "hits": []}
    t0 = time.time()
    for a, fam in tg.items():
        if a in res["done"]:
            continue
        if time.time() - t0 > 520:
            break
        try:
            s = sigs_of("pm_sig_intersect", a)
        except onchain.DiskFloor:
            raise
        except Exception as e:
            res["done"][a] = {"erreur": str(e)[:120]}
            continue
        res["done"][a] = {"familles": sorted(fam), "n_sigs": len(s)}
        for la, ls in leg_sigs.items():
            for sig in set(s) & ls:
                res["hits"].append({"cible": a, "familles": sorted(fam), "troncon": la, "sig": sig})
        res_path.write_text(json.dumps(res, indent=1))
    res_path.write_text(json.dumps(res, indent=1))
    left = [a for a in tg if a not in res["done"]]
    print(f"cibles {len(tg)}, lues {len(res['done'])}, restantes {len(left)}, communes {len(res['hits'])}")


if __name__ == "__main__":
    main()
