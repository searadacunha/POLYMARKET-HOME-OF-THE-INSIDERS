"""Pistes L14 et L16 Polymarket : tronçons Solana non tracés, test d'intersection directe avec les ensembles cibles.

Question : les portefeuilles Solana laissés en WORK_LEFT par les dépôts (98jocp4j…, CN5kywyq…, J4t48znS… hors des mois
déjà lus, HfGp55mp…, ERgKoqmG…) ont-ils des transferts DIRECTS (SOL ou jeton, instruction de transfert analysée) avec
le bénéficiaire du cluster E (4dLZQynk…), le dépôt Bybit (Agnhk1Vs…), la cohorte Iran de 38 comptes, le réseau Maduro/Iran
de 8 comptes ou les portefeuilles de sortie de ricosuave666 ?

Méthode :
 1. Ensemble cible = toute adresse (Solana base58 ou EVM 0x) lue dans les fichiers de données importés sous
    entrees/polymarket/, étiquetée par la famille du fichier (aucune adresse saisie à la main, sauf les adresses
    des tronçons à lire, relues dans les mêmes fichiers par préfixe).
 2. Historique d'un tronçon : getTransactionsForAddress (Helius, transactions complètes jsonParsed, 100 par page), plafond
    de 3 000 transactions (les plus récentes d'abord si le tronçon dépasse le plafond), toutes archivées par onchain.py.
 3. Arêtes directes : instructions parsées (system transfer, spl-token transfer/transferChecked, externes et internes),
    jetons rapportés aux propriétaires via les soldes de jetons. Une arête est « directe » si, dans la transaction, le
    tronçon n'a qu'une contrepartie de valeur (pas de routage multi-parties).
 4. Contreparties à haut degré (>= SEUIL_SERVICE transactions avec le tronçon) ou étiquetées service : frontière, pas lien.

Deux modes de collecte : « gtfa » (Helius, 100 transactions complètes par appel ; clés du pool épuisées le 13/11,
"max usage reached") et « pub » (RPC public : signatures puis getTransaction groupés par 6, reprise sur 429, checkpoint,
limite de temps par exécution ; les mois déjà lus par les dépôts peuvent être exclus). Chaque requête getTransaction
compte comme un appel API.

Usage (depuis scripts/) :
  PYTHONDONTWRITEBYTECODE=1 ~/.local/lib/openplanter/venv/bin/python pm_legs_sol.py <cas> <préfixe_adresse> [gtfa|pub] [max_tx] [mois_exclus] [limite_s]
  ex. : pm_legs_sol.py pm_iran_l14 98jocp4j gtfa
        pm_legs_sol.py pm_inca_l16 HfGp55mp pub 900 2025-06,2025-08 500
Sorties : resultats/<cas>/<préfixe>_edges.csv, resultats/<cas>/<préfixe>_summary.json ; checkpoint <préfixe>_ckpt.json.
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import onchain

ROOT = Path(__file__).resolve().parent.parent
ENT = ROOT / "entrees" / "polymarket"
SEUIL_SERVICE = 15
B58 = re.compile(r"(?<![1-9A-HJ-NP-Za-km-z])[1-9A-HJ-NP-Za-km-z]{32,44}(?![1-9A-HJ-NP-Za-km-z])")
EVM = re.compile(r"0x[0-9a-fA-F]{40}")
SYSTEM = "11111111111111111111111111111111"


def famille(path: Path) -> str:
    s = str(path)
    if "iran-solana-beneficiary" in s:
        return "E_beneficiaire_bybit"
    if "iran-cluster-e" in s:
        return "E_reseau"
    if "g38" in s or "feb22_25" in s:
        return "cohorte38"
    if "maduro-iran" in s:
        return "reseau8_maduro"
    if "inca" in s:
        return "inca_ricosuave"
    return "autre"


def cibles() -> dict[str, set[str]]:
    """adresse (Solana telle quelle, EVM en minuscules) -> familles ; seulement des fichiers de données (csv/json/txt)."""
    out: dict[str, set[str]] = defaultdict(set)
    for p in ENT.rglob("*"):
        if p.suffix not in (".csv", ".json", ".txt") or not p.is_file():
            continue
        fam = famille(p)
        txt = p.read_text(errors="replace")
        if fam == "cohorte38" and "feb22_25" in str(p):  # seulement les 38 de la cohorte
            lines = [ln for ln in txt.splitlines() if ln.endswith(",True")]
            txt = "\n".join(lines)
        for a in EVM.findall(txt):
            out[a.lower()].add(fam)
        for a in B58.findall(txt):
            if len(a) >= 32 and not re.fullmatch(r"[0-9a-fA-F]+", a):
                out[a].add(fam)
    return out


def resolve(prefix: str) -> str:
    """Résout un préfixe en adresse complète par grep des fichiers importés ; échoue si ambigu."""
    found = set()
    for p in ENT.rglob("*"):
        if p.suffix in (".csv", ".json", ".txt", ".md") and p.is_file():
            for a in B58.findall(p.read_text(errors="replace")):
                if a.startswith(prefix):
                    found.add(a)
    if len(found) != 1:
        raise SystemExit(f"préfixe {prefix} : {len(found)} adresses trouvées {found}")
    return found.pop()


def utc(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)) if t else ""


def edges_of(tx: dict) -> tuple[list[dict], set[str]]:
    """Arêtes de valeur (from, to, asset, amount) d'une transaction jsonParsed ; ensemble des comptes présents."""
    meta, msg = tx["meta"], tx["transaction"]["message"]
    keys = [k["pubkey"] if isinstance(k, dict) else k for k in msg["accountKeys"]]
    tok_owner: dict[str, tuple[str, str, int]] = {}
    for b in (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or []):
        tok_owner[keys[b["accountIndex"]]] = (b.get("owner", ""), b["mint"], b["uiTokenAmount"]["decimals"])
    ins = list(msg["instructions"])
    for inner in meta.get("innerInstructions") or []:
        ins += inner["instructions"]
    out = []
    for i in ins:
        pr = i.get("program")
        p = i.get("parsed")
        if not isinstance(p, dict):
            continue
        t, info = p.get("type"), p.get("info", {})
        if pr == "system" and t in ("transfer", "transferWithSeed"):
            out.append({"from": info["source"], "to": info["destination"], "asset": "SOL", "amount": int(info["lamports"]) / 1e9})
        elif pr in ("spl-token", "spl-token-2022") and t in ("transfer", "transferChecked"):
            src, dst = info.get("source"), info.get("destination")
            so, mint, dec = tok_owner.get(src, (src, info.get("mint", "?"), 0))
            do = tok_owner.get(dst, (dst, "", 0))[0]
            amt = float(info["tokenAmount"]["uiAmount"]) if "tokenAmount" in info else int(info["amount"]) / 10 ** dec
            out.append({"from": so or src, "to": do or dst, "asset": mint, "amount": amt})
    return out, set(keys)


def collect(case: str, addr: str, cap: int, ckpt: Path, rows: Path):
    state = json.loads(ckpt.read_text()) if ckpt.exists() else {"token": None, "n": 0, "done": False}
    if state["done"]:
        return state
    new = not rows.exists()
    with open(rows, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["sig", "utc", "slot", "from", "to", "asset", "amount", "n_parties", "direct", "signers", "accounts_in_tx"])
        while state["n"] < cap:
            opt = {"transactionDetails": "full", "encoding": "jsonParsed", "maxSupportedTransactionVersion": 0,
                   "limit": min(100, cap - state["n"]), "sortOrder": "desc", "filters": {"status": "succeeded"}}
            if state["token"]:
                opt["paginationToken"] = state["token"]
            res, _ = onchain.solana(case, "getTransactionsForAddress", [addr, opt], pause=0.3)
            for item in res["data"]:
                sig = item["transaction"]["signatures"][0]
                es, accs = edges_of(item)
                signers = [k["pubkey"] for k in item["transaction"]["message"]["accountKeys"] if isinstance(k, dict) and k.get("signer")]
                mine = [e for e in es if addr in (e["from"], e["to"])]
                parties = {x for e in es for x in (e["from"], e["to"])} - {addr, SYSTEM}
                if not mine:
                    w.writerow([sig, utc(item.get("blockTime")), item.get("slot"), "", "", "", "", len(parties), "", "|".join(signers), len(accs)])
                for e in mine:
                    cp = {e["from"], e["to"]} - {addr}
                    direct = len(parties) == 1 and len(cp) == 1
                    w.writerow([sig, utc(item.get("blockTime")), item.get("slot"), e["from"], e["to"], e["asset"], f"{e['amount']:.9f}",
                                len(parties), int(direct), "|".join(signers), len(accs)])
            state["n"] += len(res["data"])
            state["token"] = res.get("paginationToken")
            ckpt.write_text(json.dumps(state))
            fh.flush()
            if not state["token"] or not res["data"]:
                state["done"] = True
                ckpt.write_text(json.dumps(state))
                break
    return state


def sig_list(case: str, addr: str, path: Path, cap: int = 3000) -> list:
    """Signatures [sig, blockTime, échec] les plus récentes d'abord, jusqu'au plafond ; mises en cache."""
    if path.exists():
        return json.loads(path.read_text())
    out, before = [], None
    while len(out) < cap:
        o = {"limit": min(1000, cap - len(out))}
        if before:
            o["before"] = before
        res, _ = onchain.solana(case, "getSignaturesForAddress", [addr, o], pause=1.0)
        out += [[r["signature"], r.get("blockTime"), r.get("err") is not None] for r in res]
        if len(res) < o["limit"]:
            break
        before = res[-1]["signature"]
    path.write_text(json.dumps(out))
    return out


def collect_pub(case: str, addr: str, sigs: list, max_tx: int, excl: set, ckpt: Path, rows: Path, tlimit: float):
    st = json.loads(ckpt.read_text()) if ckpt.exists() else {"done": [], "calls": 0, "failed": []}
    done = set(st["done"])
    todo = [s for s in sigs if not s[2] and s[0] not in done and utc(s[1])[:7] not in excl][: max(0, max_tx - len(done))]
    new = not rows.exists()
    t0 = time.time()
    with open(rows, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["sig", "utc", "slot", "from", "to", "asset", "amount", "n_parties", "direct", "signers", "accounts_in_tx"])
        for i in range(0, len(todo), 6):
            if time.time() - t0 > tlimit:
                break
            pend = list(todo[i:i + 6])
            for attempt in range(6):
                if not pend:
                    break
                req = [{"jsonrpc": "2.0", "id": k, "method": "getTransaction",
                        "params": [s[0], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}]} for k, s in enumerate(pend)]
                try:
                    out, _ = onchain.http_json(case, onchain.SOLANA_PUBLIC, req, retries=1, pause=0.8)
                except onchain.DiskFloor:
                    raise
                except Exception:
                    time.sleep(4)
                    continue
                st["calls"] += len(pend)
                nxt = []
                for o in out:
                    s = pend[o["id"]]
                    item = o.get("result")
                    if o.get("error") and o["error"].get("code") == 429:
                        nxt.append(s)
                        continue
                    done.add(s[0])
                    if not item:
                        st["failed"].append(s[0])
                        continue
                    es, accs = edges_of(item)
                    signers = [k["pubkey"] for k in item["transaction"]["message"]["accountKeys"] if k.get("signer")]
                    mine = [e for e in es if addr in (e["from"], e["to"])]
                    parties = {x for e in es for x in (e["from"], e["to"])} - {addr, SYSTEM}
                    if not mine:
                        w.writerow([s[0], utc(item.get("blockTime")), item.get("slot"), "", "", "", "", len(parties), "", "|".join(signers), len(accs)])
                    for e in mine:
                        direct = len(parties) == 1 and len({e["from"], e["to"]} - {addr}) == 1
                        w.writerow([s[0], utc(item.get("blockTime")), item.get("slot"), e["from"], e["to"], e["asset"], f"{e['amount']:.9f}",
                                    len(parties), int(direct), "|".join(signers), len(accs)])
                pend = nxt
                if pend:
                    time.sleep(3)
            fh.flush()
            st["done"] = sorted(done)
            ckpt.write_text(json.dumps(st))
    st["done"] = sorted(done)
    st["remaining"] = len([s for s in sigs if not s[2] and s[0] not in done and utc(s[1])[:7] not in excl])
    ckpt.write_text(json.dumps(st))
    return st


def analyse(addr: str, rows: Path, tg: dict[str, set[str]], out: Path):
    deg: Counter = Counter()
    edges = []
    ntx = set()
    with open(rows) as fh:
        for r in csv.DictReader(fh):
            ntx.add(r["sig"])
            if not r["from"]:
                continue
            cp = r["to"] if r["from"] == addr else r["from"]
            deg[cp] += 1
            edges.append((cp, r))
    hits = []
    for cp, r in edges:
        key = cp.lower() if cp.startswith("0x") else cp
        if key in tg and key != addr:
            hits.append({"cp": cp, "familles": sorted(tg[key]), "degre": deg[cp], "service": deg[cp] >= SEUIL_SERVICE, **r})
    summ = {"adresse": addr, "transactions_lues": len(ntx), "contreparties": len(deg),
            "top_contreparties": deg.most_common(15), "intersections_cibles": hits[:200], "n_intersections": len(hits),
            "n_cibles": len(tg)}
    out.write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    return summ


if __name__ == "__main__":
    case, prefix = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "gtfa"
    max_tx = int(sys.argv[4]) if len(sys.argv) > 4 else 3000
    excl = set(sys.argv[5].split(",")) if len(sys.argv) > 5 and sys.argv[5] else set()
    tlimit = float(sys.argv[6]) if len(sys.argv) > 6 else 500
    cap = max_tx
    addr = resolve(prefix)
    d = ROOT / "resultats" / case
    d.mkdir(parents=True, exist_ok=True)
    rows, ckpt = d / f"{prefix}_edges.csv", d / f"{prefix}_ckpt.json"
    try:
        if mode == "pub":
            sigs = sig_list(case, addr, d / f"{prefix}_sigs.json")
            print("signatures", len(sigs), "dont échecs", sum(1 for x in sigs if x[2]), "du", utc(sigs[-1][1]), "au", utc(sigs[0][1]))
            ckpt = d / f"{prefix}_pubckpt.json"
            st = collect_pub(case, addr, sigs, max_tx, excl, ckpt, rows, tlimit)
            st = {k: v for k, v in st.items() if k != "done"}
        else:
            st = collect(case, addr, cap, ckpt, rows)
    except onchain.DiskFloor as e:
        print("BLOCKED_BY_DATA (disque)", e)
        raise SystemExit(2)
    print(addr, st)
    s = analyse(addr, rows, cibles(), d / f"{prefix}_summary.json")
    print(json.dumps({k: s[k] for k in ("transactions_lues", "contreparties", "n_intersections", "n_cibles")}), s["top_contreparties"][:8])
