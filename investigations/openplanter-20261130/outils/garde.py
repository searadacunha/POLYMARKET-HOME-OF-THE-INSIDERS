#!/usr/bin/env python3
"""Chien de garde d'une session OpenPlanter.

Arrête l'agent (tous les descendants du lanceur) et le serveur Ollama privé si le disque passe sous le plancher
commun ou si la pression mémoire devient critique : sur ce Mac, la mémoire déborde en swap sur le disque partagé
avec PolySentinel (voir la note piege-memoire-devient-swap-disque).
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import time

FLOOR = 13_500_000_000  # plancher commun du garde-fou disque (diskguard floor_bytes)


def pressure() -> int:
    out = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout
    return int(out.strip() or 0)  # 1 normal, 2 avertissement, 4 critique


def swap_free_mb() -> float:
    # « total = 3072.00M  used = 2236.00M  free = 836.00M » : macOS ajoute un fichier de swap de 1 Go sur le disque
    # quand « free » s'épuise ; on coupe avant.
    out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.split()
    return float(out[out.index("free") + 2].rstrip("M"))


def descendants(pid: int) -> list[int]:
    out = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
    kids = [int(k) for k in out]
    return kids + [d for k in kids for d in descendants(k)]


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def log(path: str, **row) -> None:
    row["t"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(path, "a") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parent", type=int, required=True, help="PID du lanceur ; on surveille ses descendants")
    ap.add_argument("--ollama-pid", type=int, default=0)
    ap.add_argument("--log", required=True)
    ap.add_argument("--interval", type=float, default=3.0)
    a = ap.parse_args()
    me = os.getpid()
    while alive(a.parent):
        free = shutil.disk_usage("/").free
        level = pressure()
        swap_free = swap_free_mb()
        reason = (f"disque {free / 1e9:.2f} Go < plancher {FLOOR / 1e9:.2f} Go" if free < FLOOR
                  else "pression mémoire critique" if level >= 4
                  else f"swap libre {swap_free:.0f} Mo < 300 Mo (un nouveau fichier de swap de 1 Go prendrait le disque)"
                  if swap_free < 300 else None)
        if reason:
            victims = [p for p in descendants(a.parent) if p != me]
            log(a.log, event="garde_arret", reason=reason, free=free, pressure=level, swap_free_mb=swap_free,
                victims=len(victims))  # avant d'arrêter : le lanceur peut tuer le chien de garde pendant l'arrêt
            for sig in (signal.SIGTERM, signal.SIGKILL):
                for p in victims + ([a.ollama_pid] if a.ollama_pid else []):
                    try:
                        os.kill(p, sig)
                    except ProcessLookupError:
                        pass
                time.sleep(5)
            return 2
        time.sleep(a.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
