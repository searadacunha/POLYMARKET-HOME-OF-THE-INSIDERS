"""Write DEV-only copies of the ground-truth tables so that development never reads a TEST row.

usage: prep_10_dev_view.py REPO OUT_DIR   (prints counts only for TEST)
"""
import csv
import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split import split_of

repo, out = Path(sys.argv[1]), Path(sys.argv[2])
results = repo / "investigations" / "data-completion-20261123" / "results"
out.mkdir(parents=True, exist_ok=True)
counts = {}
with open(results / "wallet_summary.csv", newline="") as f, open(out / "wallet_summary.dev.csv", "w", newline="") as g:
    reader = csv.DictReader(f)
    writer = csv.DictWriter(g, fieldnames=reader.fieldnames)
    writer.writeheader()
    for row in reader:
        s = split_of(row["account"])
        counts[s] = counts.get(s, 0) + 1
        if s == "DEV":
            writer.writerow(row)
print("accounts", counts)
rows = {}
with gzip.open(results / "wallet_position_summary.csv.gz", "rt", newline="") as f, gzip.open(out / "wallet_position_summary.dev.csv.gz", "wt", newline="") as g:
    reader = csv.DictReader(f)
    writer = csv.DictWriter(g, fieldnames=reader.fieldnames)
    writer.writeheader()
    key = "account" if "account" in reader.fieldnames else reader.fieldnames[0]
    for row in reader:
        s = split_of(row[key])
        rows[s] = rows.get(s, 0) + 1
        if s == "DEV":
            writer.writerow(row)
print("position rows", rows, "| key column:", key)
print("columns:", reader.fieldnames)
