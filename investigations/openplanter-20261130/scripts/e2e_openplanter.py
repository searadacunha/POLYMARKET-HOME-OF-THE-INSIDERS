"""Test de bout en bout : ingestion -> analyse par OpenPlanter (IA locale, bac à sable) -> contrôle -> rapport.

Tâche à réponse connue (Polymarket, Ballon d'Or 2026) : trouver les transferts entre deux dossiers différents dans les
arêtes publiées (walk_edges.csv, Ethereum/Polygon/Arbitrum/Solana) et celles de la piste L02 (Base/Arbitrum/Optimism).
La vérité de terrain est calculée ici et rangée hors de l'espace de l'agent (le bac à sable l'empêche de la lire).

Usage : python3 scripts/e2e_openplanter.py [--steps 14] [--timeout 1500]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "entrees/polymarket/investigations/ballon-dor-flow-trace/sources"
L2 = ROOT / "resultats/pm_ballon_l2/edges.csv"
WS = ROOT / "agent" / "e2e_ballon"
OUT = ROOT / "resultats" / "e2e"
TASK = (
    "Files in e2e_ballon/: walk_edges.csv (transfers; columns include case,chain,src,dst,tx,token,amount,utc), "
    "edges_l2.csv (transfers on base/arbitrum/optimism; columns chain,from,to,tx,asset,amount,timestamp), "
    "dossiers.json (dossier name -> list of its addresses). Task: find every transfer whose sender and recipient are "
    "addresses of two DIFFERENT dossiers (compare addresses case-insensitively). Write e2e_ballon/sortie/direct.csv with "
    "header chain,tx,from,to,from_dossier,to_dossier,asset,amount and one row per such transfer, then write "
    "e2e_ballon/sortie/rapport.md (5 lines max) saying how many you found and on which chains. Write and run a Python "
    "script to do it; never guess an address or hash; if there are none, write the header only."
)


def truth(nodes: dict) -> list[dict]:
    owner = {a.lower(): c for c, addrs in nodes.items() for a in addrs}
    rows = []
    for r in csv.DictReader((WS / "walk_edges.csv").open()):
        s, d = r["src"].lower(), r["dst"].lower()
        if s in owner and d in owner and owner[s] != owner[d]:
            rows.append({"chain": r["chain"], "tx": r["tx"].lower(), "from": s, "to": d})
    for r in csv.DictReader((WS / "edges_l2.csv").open()):
        s, d = r["from"].lower(), r["to"].lower()
        if s in owner and d in owner and owner[s] != owner[d]:
            rows.append({"chain": r["chain"], "tx": r["tx"].lower(), "from": s, "to": d})
    return rows


def prepare() -> dict:
    nodes = json.loads((SRC / "state/pairs.json").read_text())["nodes"]
    if WS.exists():
        shutil.rmtree(WS)  # espace de l'agent recréé à chaque test (copies, jamais les originaux)
    (WS / "sortie").mkdir(parents=True)
    shutil.copy(SRC / "data/walk_edges.csv", WS / "walk_edges.csv")
    shutil.copy(L2, WS / "edges_l2.csv")
    (WS / "dossiers.json").write_text(json.dumps(nodes, indent=1))
    for f in ("walk_edges.csv", "edges_l2.csv", "dossiers.json"):
        (WS / f).chmod(0o444)
    OUT.mkdir(parents=True, exist_ok=True)
    t = truth(nodes)
    (OUT / "verite_terrain.json").write_text(json.dumps(t, indent=1))
    return {"truth": t, "inputs": {f: (WS / f).read_text() for f in ("walk_edges.csv", "edges_l2.csv", "dossiers.json")}}


def check(ctx: dict) -> dict:
    corpus = "\n".join(ctx["inputs"].values()).lower()
    out_csv, out_md = WS / "sortie/direct.csv", WS / "sortie/rapport.md"
    res = {"direct_csv": out_csv.exists(), "rapport_md": out_md.exists()}
    claimed = []
    if out_csv.exists():
        try:
            claimed = [{k: (v or "").strip().lower() for k, v in r.items()} for r in csv.DictReader(out_csv.open())]
        except Exception as exc:
            res["csv_error"] = str(exc)
    truth_tx = {(t["tx"], t["from"], t["to"]) for t in ctx["truth"]}
    got = {(c.get("tx", ""), c.get("from", ""), c.get("to", "")) for c in claimed}
    res.update({"verite": len(truth_tx), "affirme": len(got), "justes": len(truth_tx & got),
                "faux_positifs": sorted(got - truth_tx), "oublis": sorted(truth_tx - got)})
    text = (out_md.read_text() if out_md.exists() else "") + (out_csv.read_text() if out_csv.exists() else "")
    hexes = set(re.findall(r"0x[0-9a-fA-F]{40,64}", text))
    res["identifiants_inventes"] = sorted(h for h in hexes if h.lower() not in corpus)
    res["identifiants_cites"] = len(hexes)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=14)
    ap.add_argument("--timeout", type=int, default=1500)
    a = ap.parse_args()
    ctx = prepare()
    print(f"vérité de terrain : {len(ctx['truth'])} transfert(s) entre dossiers différents")
    t0 = time.time()
    try:
        p = subprocess.run([str(ROOT / "outils/openplanter"), "--steps", str(a.steps), "--task", TASK],
                           capture_output=True, text=True, timeout=a.timeout)
        rc, log = p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as exc:
        rc, log = "timeout", (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
    dur = round(time.time() - t0)
    (OUT / "agent_sortie.txt").write_text(log)
    res = {"rc": rc, "duree_s": dur, "steps_max": a.steps, **check(ctx),
           "appels_modele": len(re.findall(r"calling model", log)), "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (OUT / "resultat.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
