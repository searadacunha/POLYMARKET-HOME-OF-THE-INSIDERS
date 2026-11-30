#!/usr/bin/env python3
"""Publication copies of the held-out accounts' API rows that carry a public display name.

The benchmark's frozen inputs are published byte for byte, except the API-row archives in which a row field `name`
holds the display name an account chose on the platform. This repository keeps profile fields out, so those archives
are published with that one field emptied. Nothing else changes: same keys, same order, same serialisation as the
frozen collector (compact separators, sorted keys), gzip written with a zero timestamp so the copy is reproducible.

The ledger never reads `name`; `recheck.py` shows it by reproducing the published outputs from these copies.

Run by the maintainer, who holds the frozen originals:
    python3 redact_inputs.py <frozen study folder>
writes results/redacted_inputs/api_rows/<account>.json.gz and results/REDACTIONS.json, and prints the paths to keep
local.
"""
import gzip
import hashlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}(-\d+)?$")   # the platform's default name is the wallet address: not a profile field
TABLES = ("activity", "trades_taker", "trades_all")


def redacted_bytes(frozen):
    """(bytes of the publication copy, rows changed) for the bytes of one frozen archive."""
    record = json.loads(gzip.decompress(frozen))
    changed = 0
    for table in TABLES:
        for row in (record.get(table) or {}).get("rows", []):
            if row.get("name") and not ADDRESS.match(row["name"]):
                row["name"] = ""
                changed += 1
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as packed:
        packed.write(json.dumps(record, separators=(",", ":"), sort_keys=True).encode())
    return raw.getvalue(), changed


def main(study):
    study = Path(study)
    sys.path.insert(0, str(study / "code"))
    from split import split_of
    table, keep_local = {}, []
    for path in sorted((study / "data" / "api_rows").glob("0x*.json.gz")):
        account = path.name[:-8]
        frozen = path.read_bytes()
        copy, changed = redacted_bytes(frozen)
        if not changed:
            continue
        keep_local.append(f"data/api_rows/{path.name}")
        if split_of(account) != "TEST":   # development inputs are not published at all
            continue
        target = RESULTS / "redacted_inputs" / "api_rows" / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(copy)
        table[f"data/api_rows/{path.name}"] = {"frozen_sha256": hashlib.sha256(frozen).hexdigest(), "redacted_sha256": hashlib.sha256(copy).hexdigest(),
                                               "rows_with_the_name_emptied": changed, "field": "name"}
    (RESULTS / "REDACTIONS.json").write_text(json.dumps({
        "what": "API-row archives of held-out accounts published with the row field `name` emptied where it held a display name",
        "why": "profile fields stay out of this repository; the ledger does not read the field",
        "how_to_check": "recheck.py reproduces the published outputs from these copies; a holder of the frozen originals regenerates them with redact_inputs.py",
        "files": table}, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"redacted_held_out_archives": len(table), "archives_with_a_display_name": len(keep_local)}))
    for name in keep_local:
        print("LOCAL", name)


if __name__ == "__main__":
    main(sys.argv[1])
