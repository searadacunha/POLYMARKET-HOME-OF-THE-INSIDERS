"""Publish the export of amendment 003 (every funding transfer behind every deposit of a link, one row per log).

    python3 -I scripts/publish_links_transfer_logs.py <study folder>          (no network)

Reads derived/export/financial_links_transfer_logs.csv and its summary, written in the study folder by the frozen
code/ana_100_links_transfer_logs.py, and the lock of the study. Writes, in this note:
  data/study_export/financial_links_transfer_logs.csv           the rows of the keys already published (a documented case)
  data/study_export/financial_links_transfer_logs_summary.json  the summary; a key of no documented case is named by rank
                                                                and its amounts are left out (an exact amount finds a transfer)
  data/amendment_003_manifest.json                              the lock that follows amendment 002, the files added, the hashes
A key is published when it is already in data/study_export/financial_links.csv (the export reviewed before)."""
import csv, hashlib, json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = lambda *p: os.path.join(HERE, "data", *p)
AMOUNTS = ("usd_study_rows", "usd_logs_of_rows_with_a_value", "usd_logs_of_rows_without_a_value", "usd_logs")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(study):
    src = lambda *p: os.path.join(study, *p)
    rows = list(csv.DictReader(open(src("derived", "export", "financial_links_transfer_logs.csv"))))
    summary = json.load(open(src("derived", "export", "financial_links_transfer_logs_summary.json")))
    published = {r["root_key"] for r in csv.DictReader(open(OUT("study_export", "financial_links.csv")))}
    mine = [r for r in rows if r["root_key"] in published]
    with open(OUT("study_export", "financial_links_transfer_logs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(mine)
    for name, part in summary["keys_behind_two_wallets_or_more"].items():
        if name not in published:                                   # named by rank by the frozen script; its amounts stay in the study folder
            assert not name.startswith("0x"), "an unpublished key is named by its address in the summary"
            for k in AMOUNTS:
                part[k] = None
    summary["rows_published"] = len(mine)
    assert set(json.dumps(summary).split('"')) & published or not mine          # the only addresses left are published keys
    json.dump(summary, open(OUT("study_export", "financial_links_transfer_logs_summary.json"), "w"), indent=1)
    lock = json.load(open(src("PROTOCOL.lock")))
    add = [a for a in lock["ajouts"] if "code/ana_100_links_transfer_logs.py" in a["fichiers"]]
    assert len(add) == 1 and lock["ajouts"][-1] is add[0], "amendment 003 is not the last addition to the freeze"
    before = json.load(open(OUT("amendment_002_manifest.json")))
    assert add[0]["lock_sha_avant"] == before["study_lock_after_amendment_002_sha256"], "amendment 003 does not follow the lock of amendment 002"
    earlier = {k: v for k, v in lock["fichiers"].items() if k != "code/ana_100_links_transfer_logs.py"}
    files = {"study/code/ana_100_links_transfer_logs.py": src("code", "ana_100_links_transfer_logs.py"),
             "study/amendements/003-2026-11-15.md": src("amendements", "003-2026-11-15.md"),
             "study/amendements/001-ratification-2026-11-14.md": src("amendements", "001-ratification-2026-11-14.md")}
    for rel, path in files.items():                                 # the copies of this note must be the files of the study
        assert sha(os.path.join(HERE, rel)) == sha(path), rel + " differs from the study folder"
    manifest = {
        "what": "Amendment 003 (every funding transfer behind every deposit of a link, one row per log) and the ratification of "
                "amendment 001. The copy of the study in study/ keeps the lock as of amendment 001: the freeze guard refuses to rewrite "
                "a PROTOCOL.lock, and it is not worked around. This manifest records the lock of the study folder after amendment 003.",
        "study_lock_after_amendment_003_sha256": sha(src("PROTOCOL.lock")),
        "study_lock_after_amendment_002_sha256": before["study_lock_after_amendment_002_sha256"],
        "published_study_lock_sha256": before["published_study_lock_sha256"],
        "frozen_at_utc": lock["gele_le_utc"],
        "addition": add[0],
        "frozen_hashes_before_003": len(earlier),
        "frozen_hashes_before_003_sha256": hashlib.sha256(json.dumps(earlier, sort_keys=True).encode()).hexdigest(),
        "files": {rel: sha(path) for rel, path in files.items()},
        "outputs_in_the_study_folder": {
            "derived/export/financial_links_transfer_logs.csv": sha(src("derived", "export", "financial_links_transfer_logs.csv")),
            "derived/export/financial_links_transfer_logs_summary.json": sha(src("derived", "export", "financial_links_transfer_logs_summary.json"))},
        "published_outputs": {
            "data/study_export/financial_links_transfer_logs.csv": sha(OUT("study_export", "financial_links_transfer_logs.csv")),
            "data/study_export/financial_links_transfer_logs_summary.json": sha(OUT("study_export", "financial_links_transfer_logs_summary.json"))},
    }
    json.dump(manifest, open(OUT("amendment_003_manifest.json"), "w"), indent=1)
    print(json.dumps({"rows": len(rows), "rows_published": len(mine), "lock": manifest["study_lock_after_amendment_003_sha256"][:16]}))


if __name__ == "__main__":
    main(sys.argv[1])
