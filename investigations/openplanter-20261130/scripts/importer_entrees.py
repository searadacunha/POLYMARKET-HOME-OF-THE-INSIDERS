"""Copie en lecture seule des fichiers publiés d'un dépôt d'enquête vers entrees/<nom>/, sans checkout ni modification.

Lit `git show <ref>:<chemin>` dans le clone existant, écrit la copie en 0444 et ajoute une ligne au manifeste
entrees/MANIFEST.csv (dépôt, commit, chemin, octets, sha256, date). Un fichier déjà importé à l'identique est ignoré ;
un fichier différent au même chemin n'est jamais écrasé (erreur).

Usage : python3 scripts/importer_entrees.py <nom> <clone> <ref> <chemin> [<chemin> ...]
"""
from __future__ import annotations

import csv
import hashlib
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "entrees" / "MANIFEST.csv"


def main(name: str, clone: str, ref: str, paths: list[str]) -> None:
    commit = subprocess.run(["git", "-C", clone, "rev-parse", ref], capture_output=True, text=True, check=True).stdout.strip()
    new = not MANIFEST.exists()
    with open(MANIFEST, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["depot", "commit", "chemin", "octets", "sha256", "importe_le"])
        for p in paths:
            body = subprocess.run(["git", "-C", clone, "show", f"{commit}:{p}"], capture_output=True, check=True).stdout
            sha = hashlib.sha256(body).hexdigest()
            dest = ROOT / "entrees" / name / p
            if dest.exists():
                if hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
                    raise SystemExit(f"refus : {dest} existe avec un autre contenu (jamais écrasé)")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
            dest.chmod(0o444)
            w.writerow([name, commit, p, len(body), sha, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())])
            print(f"{len(body):>9}  {name}/{p}")


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
