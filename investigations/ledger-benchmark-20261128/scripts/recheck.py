#!/usr/bin/env python3
"""Re-run the frozen benchmark on the held-out accounts from the files of this repository, offline.

What it does, in order:
1. Reads sources/PROTOCOL.lock (the SHA-256 of every file frozen before the held-out accounts were scored) and checks
   every frozen file this repository holds. A frozen file that is not published is counted with the reason the data
   manifest gives; none of them is read by the run on the held-out accounts.
2. Checks the inputs of every held-out account: each archive is either the frozen file (same hash as the lock) or one
   of the publication copies listed in results/REDACTIONS.json, in which the row field `name` was emptied. The catalogue
   records of the development accounts are checked too: one variant of the verdict sets apart the markets they hold.
3. Copies the frozen scripts to a temporary folder and runs the three frozen commands unchanged
   (run_10_pnl_positions.py, run_20_flows_links.py, ana_90_verdict.py). Two things differ from the original run and
   are stated in the report: the freeze guard, which looks for every frozen file on the machine of the study, is
   answered by the checks of steps 1 and 2; and the input manifest carries the hashes of the publication copies.
   No registry line is written: this is a reproduction, not a new test.
4. Compares the six outputs with the published ones, byte for byte (compressed files by their content).

Exit code 0 only when every check holds and the six outputs are identical. Standard library only, no network.

usage: recheck.py [--keep FOLDER] [--json]
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True   # this script imports one frozen module: no cache file may appear in the evidence folder

HERE = Path(__file__).resolve().parent
INVESTIGATION = HERE.parent
SOURCES = INVESTIGATION / "sources"
RESULTS = INVESTIGATION / "results"
REPO = INVESTIGATION.parents[1]
FAMILIES = ("api_rows", "chain_rows", "catalogue", "collateral_full", "counterparties", "chain_deltas")
OUTPUTS = ("pairs.jsonl.gz", "accounts.json", "reports.json", "summary.json", "flows_links.json", "verdict.json")
COMMANDS = (("run_10_pnl_positions.py", ["{repo}", "TEST", "FINAL"]), ("run_20_flows_links.py", ["{repo}", "TEST", "FINAL"]),
            ("ana_90_verdict.py", ["{study}/derived/test"]))

# The frozen scripts import `_etat_gel` and `enregistrer` from the study's registry module. This stand-in answers the
# freeze guard with the lock this script has just verified, and writes nothing.
SHIM = '''import json, sys, types
shim = types.ModuleType("registre")
shim._etat_gel = lambda study: ("apres_gel", {lock_sha!r}, json.load(open({lock!r})))
shim.enregistrer = lambda *a, **k: {{"repro": True}}
sys.modules["registre"] = shim
import runpy
sys.argv = {argv!r}
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def content(path):
    data = Path(path).read_bytes()
    return gzip.decompress(data) if str(path).endswith(".gz") else data


def check_lock():
    """(report, problems). Every published frozen file must match the lock; the others are counted by reason."""
    lock = json.loads((SOURCES / "PROTOCOL.lock").read_text())
    manifest = {f["path"]: f for f in json.loads((INVESTIGATION / "data_manifest.json").read_text())["files"]}
    report = {"frozen_utc": lock["gele_le_utc"], "frozen_files": len(lock["fichiers"]), "published_and_identical": 0, "not_published": {}}
    problems = []
    for rel, expected in lock["fichiers"].items():
        path = SOURCES / rel
        if path.is_file():
            if sha256(path) == expected:
                report["published_and_identical"] += 1
            else:
                problems.append(f"{rel}: published file differs from the frozen hash")
        else:
            entry = manifest.get(rel) or {}
            if entry.get("status") != "local_only" or entry.get("sha256") != expected:
                problems.append(f"{rel}: absent and not recorded as local_only with the frozen hash")
            key = "development inputs and files the held-out run does not read"
            report["not_published"][key] = report["not_published"].get(key, 0) + 1
    return lock, report, problems


def held_out_inputs(lock):
    """{frozen relative path: file to read}, a report and problems: the six input families of the held-out accounts and
    the catalogue records of the development accounts, which is everything the three commands read."""
    sys.path.insert(0, str(SOURCES / "code"))
    from split import split_of
    redactions = json.loads((RESULTS / "REDACTIONS.json").read_text())["files"]
    accounts = sorted({rel.split("/")[-1][:-8] for rel in lock["fichiers"] if rel.startswith("data/api_rows/0x")})
    held_out = [a for a in accounts if split_of(a) == "TEST"]
    files, problems, frozen, redacted = {}, [], 0, 0
    for account in held_out:
        for family in FAMILIES:
            rel = f"data/{family}/{account}.json.gz"
            path = SOURCES / rel
            if path.is_file():
                if sha256(path) != lock["fichiers"][rel]:
                    problems.append(f"{rel}: differs from the frozen hash")
                files[rel], frozen = path, frozen + 1
            elif rel in redactions:
                copy = RESULTS / "redacted_inputs" / family / f"{account}.json.gz"
                entry = redactions[rel]
                if entry["frozen_sha256"] != lock["fichiers"][rel]:
                    problems.append(f"{rel}: REDACTIONS.json names another frozen file")
                if not copy.is_file() or sha256(copy) != entry["redacted_sha256"]:
                    problems.append(f"{rel}: publication copy absent or different from REDACTIONS.json")
                files[rel], redacted = copy, redacted + 1
            else:
                problems.append(f"{rel}: input of a held-out account is not published")
    development = 0
    for account in accounts:
        if split_of(account) != "TEST":
            rel = f"data/catalogue/{account}.json.gz"
            path = SOURCES / rel
            if not path.is_file() or sha256(path) != lock["fichiers"][rel]:
                problems.append(f"{rel}: catalogue record of a development account absent or different from the frozen hash")
            files[rel], development = path, development + 1
    report = {"accounts_in_the_cohort": len(accounts), "held_out_accounts": len(held_out), "input_archives": len(files) - development,
              "identical_to_the_frozen_file": frozen, "publication_copies_with_the_name_field_emptied": redacted,
              "development_catalogue_records": development}
    return files, redactions, report, problems


def rerun(lock, files, redactions, keep):
    """Run the three frozen commands in a fresh folder. Returns (folder of the outputs, log lines)."""
    study = Path(keep) if keep else Path(tempfile.mkdtemp(prefix="ledger-benchmark-recheck-"))
    if (study / "derived").exists():
        shutil.rmtree(study / "derived")
    shutil.copytree(SOURCES / "code", study / "code", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    wanted = {str(path.relative_to(SOURCES)): path for path in (SOURCES / "data").rglob("*") if path.is_file()}   # every published frozen input, checked in step 1
    wanted.update({rel: source for rel, source in files.items()})                                                 # and the publication copies in place of the 17 others
    for rel, source in wanted.items():
        target = study / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            try:
                os.symlink(source, target)
            except OSError:   # a platform without symbolic links
                shutil.copyfile(source, target)
    (study / "data" / "MANIFEST.json").unlink()   # replaced below by a copy that names the publication copies
    manifest = json.loads((SOURCES / "data" / "MANIFEST.json").read_text())
    for rel, entry in redactions.items():   # the frozen run checks each input against this manifest
        manifest[rel[len("data/"):]]["sha256"] = entry["redacted_sha256"]
    (study / "data" / "MANIFEST.json").write_text(json.dumps(manifest))
    lock_path = SOURCES / "PROTOCOL.lock"
    log = []
    for script, arguments in COMMANDS:
        argv = [str(study / "code" / script)] + [a.format(repo=REPO, study=study) for a in arguments]
        code = SHIM.format(lock_sha=sha256(lock_path), lock=str(lock_path), argv=argv)
        environment = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PHI_REPO_ROOT")}
        done = subprocess.run([sys.executable, "-B", "-I", "-c", code], capture_output=True, text=True, cwd=study, env=environment)
        log.append({"command": f"{script} {' '.join(arguments)}", "exit": done.returncode, "stderr": done.stderr.strip()[-600:]})
        if done.returncode:
            break
    return study, log


def main(argv):
    keep = argv[argv.index("--keep") + 1] if "--keep" in argv else None
    lock, lock_report, problems = check_lock()
    files, redactions, input_report, more = held_out_inputs(lock)
    problems += more
    report = {"python": sys.version.split()[0], "lock": lock_report, "inputs": input_report, "problems": problems, "commands": [], "outputs": {}}
    identical = False
    if not problems:
        study, report["commands"] = rerun(lock, files, redactions, keep)
        if all(c["exit"] == 0 for c in report["commands"]) and len(report["commands"]) == len(COMMANDS):
            for name in OUTPUTS:
                mine, published = study / "derived" / "test" / name, SOURCES / "derived" / "test" / name
                same = mine.is_file() and content(mine) == content(published)
                report["outputs"][name] = {"identical": same, "sha256_of_the_content": hashlib.sha256(content(published)).hexdigest()}
            identical = all(v["identical"] for v in report["outputs"].values())
            verdict = json.loads((study / "derived" / "test" / "verdict.json").read_text())
            h1 = verdict["checks"]["H1"]
            report["recomputed"] = {"verdict": verdict.get("verdict"), "H1": f"{h1['numerator']} of {h1['denominator']} resolved pairs within one cent"}
        if not keep:
            shutil.rmtree(study, ignore_errors=True)
    report["result"] = "REPRODUCED" if identical else "NOT_REPRODUCED"
    if "--json" in argv:
        print(json.dumps(report, indent=1))
    else:
        print(f"lock of {lock_report['frozen_utc']} UTC: {lock_report['published_and_identical']} of {lock_report['frozen_files']} frozen files "
              f"published and identical, {sum(lock_report['not_published'].values())} not published")
        print(f"held-out inputs: {input_report['input_archives']} archives of {input_report['held_out_accounts']} accounts, "
              f"{input_report['identical_to_the_frozen_file']} identical to the frozen file, "
              f"{input_report['publication_copies_with_the_name_field_emptied']} publication copies; "
              f"{input_report['development_catalogue_records']} catalogue records of development accounts")
        for line in problems[:20]:
            print("PROBLEM", line)
        for c in report["commands"]:
            print(f"ran {c['command']}: exit {c['exit']}" + (f"\n{c['stderr']}" if c["exit"] else ""))
        for name, v in report["outputs"].items():
            print(f"{'identical' if v['identical'] else 'DIFFERENT':9} {name}")
        if "recomputed" in report:
            print(f"recomputed verdict: {report['recomputed']['verdict']}; H1: {report['recomputed']['H1']}")
        print(report["result"])
    return 0 if identical else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
