"""Which pairs (account, market) of the cohort already have a per-market result published by the repository, outside the truth?

Reads investigations/changenow-polymarket/sources/nonupdown_positions.json (commit 0c8af4f of 2026-11-02: API-based cost and
P&L per wallet and market, written by earlier work of the same author) and keeps the keys only: no cost, no result is read
into the study. Writes data/published_pairs.json, used by one declared variant of the verdict. Prints counts by split.

usage: prep_20_published_pairs.py REPO
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(HERE))
from split import split_of  # noqa: E402

SOURCE = "investigations/changenow-polymarket/sources/nonupdown_positions.json"
body = (Path(sys.argv[1]) / SOURCE).read_bytes()
cohort = {p.name[:-8] for p in (STUDY / "data" / "api_rows").glob("0x*.json.gz")}
pairs = sorted({(r["wallet"].lower(), r["cid"].lower()) for r in json.loads(body) if r["wallet"].lower() in cohort})
(STUDY / "data" / "published_pairs.json").write_text(json.dumps({"source": SOURCE, "source_sha256": hashlib.sha256(body).hexdigest(), "pairs": pairs},
                                                                indent=0) + "\n")
by = collections.Counter(split_of(a) for a, _ in pairs)
print(json.dumps({"pairs": len(pairs), "by_split": dict(by), "accounts": len({a for a, _ in pairs}),
                  "accounts_by_split": dict(collections.Counter(split_of(a) for a in {a for a, _ in pairs}))}))
