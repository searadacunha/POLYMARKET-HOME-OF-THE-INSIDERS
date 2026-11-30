#!/usr/bin/env python3
"""Refuse an investigation folder that breaks the rules. Exit 1 when anything is wrong.

  python3 scripts/validate_evidence.py investigations/<id>   # one investigation
  python3 scripts/validate_evidence.py                       # everything, plus root links
  python3 scripts/validate_evidence.py investigations/<id> --fill   # write missing hashes in EVIDENCE.md
"""
import argparse
import gzip
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_lib as lib  # noqa: E402

REQUIRED_FILES = ("README.md", "STATUS.md", "FINDINGS.md", "EVIDENCE.md", "data_manifest.json")
AUTHORED = ("README.md", "STATUS.md", "FINDINGS.md", "EVIDENCE.md")
FULL_HEX_RE = re.compile(r"0x[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?\b")
SHORT_HEX_RE = re.compile(r"0x([0-9a-fA-F]{4,})…([0-9a-fA-F]{2,})")
NUMBER_RE = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{1,3}(?: \d{3})+(?:,\d+)?|\d+[.,]\d+|\d{4,}(?![\w-]))")
PATH_RE = re.compile(r"(?:^|[\s;`(])(?:((?:investigations/[^/]+/)?(?:research_notes/[^/]+/)?(?:sources|results|tests|scripts)/[^\s;`,)]+)|(research_notes/[^/]+/[^\s;`,)]+)|(investigations/[^/]+/(?:FINDINGS|STATUS|README|EVIDENCE)\.md))")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
EVIDENCE_ROW_RE = re.compile(r"^\| `([^`]+)` \| (auto|[0-9a-f]{63,64}|local_only) \|", re.M)


def normalize_numbers(text):
    """Same digits whatever the thousands separator: 304 137,63 and 304,137.63 and 304137.63 agree."""
    text = text.replace(" ", " ").replace(" ", " ")
    return re.sub(r"(?<=\d)[ ,](?=\d{3}\b)", "", text).replace(",", ".")


def cited_paths(sources_field):
    """Extract file paths from Sources field. Handles both regex group formats."""
    matches = PATH_RE.findall(" " + sources_field)
    paths = []
    for m in matches:
        if isinstance(m, tuple):
            # Take the first non-empty group
            for group in m:
                if group:
                    paths.append(group)
                    break
        else:
            paths.append(m)
    return paths


def read_text(path):
    data = lib.read_for_scan(path)
    return data.decode("utf-8", "ignore")


def check_findings(inv_dir, errors):
    path = inv_dir / "FINDINGS.md"
    text = path.read_text()
    # A malformed finding must not disappear into the optional-section parser.
    for heading in re.findall(r"^##\s+F-[^\n]*$", text, re.M):
        if not lib.FINDING_RE.fullmatch(heading):
            errors.append(f"{inv_dir.name}: malformed finding heading: {heading}")
    findings, _ = lib.parse_findings(text)
    seen = set()
    for finding in findings:
        label = f"{inv_dir.name}:{finding['id']}"
        if finding["id"] in seen:
            errors.append(f"{label}: duplicate id")
        seen.add(finding["id"])
        if finding["level"] not in lib.LEVELS:
            errors.append(f"{label}: unknown level {finding['level']}")
        for bullet in ("Sources", "Method", "Limits", "Links"):
            if not finding.get(bullet, "").strip():
                errors.append(f"{label}: bullet {bullet} missing or empty")
        paths = cited_paths(finding.get("Sources", ""))
        if not paths:
            errors.append(f"{label}: no file cited in Sources")
        corpus = []
        for rel in paths:
            # Paths starting with investigations/ or research_notes/ are relative to repo root
            if rel.startswith("investigations/") or rel.startswith("research_notes/"):
                target = lib.REPO / rel
            else:
                target = inv_dir / rel
            if not target.exists():
                errors.append(f"{label}: source not found {rel}")
            elif not target.is_file():
                errors.append(f"{label}: source is not a file {rel}")
            else:
                try:
                    corpus.append(read_text(target))
                except (OSError, EOFError, ValueError) as exc:
                    errors.append(f"{label}: source unreadable {rel}: {exc}")
        if not corpus:
            continue
        joined = "\n".join(corpus)
        lower = joined.lower()
        checked = finding["claim"]
        for token in FULL_HEX_RE.findall(checked + " " + finding.get("Sources", "")):
            if token.lower() not in lower:
                errors.append(f"{label}: {token} not in the cited sources")
        for start, end in SHORT_HEX_RE.findall(checked):
            abbreviation = f"0x{start}…{end}".lower()
            address = re.compile(r"0x" + re.escape(start) + r"[0-9a-f]*" + re.escape(end) + r"(?![0-9a-f])", re.I)
            if abbreviation not in lower and not address.search(joined):
                errors.append(f"{label}: {abbreviation} not in the cited sources")
        normalized = normalize_numbers(joined)
        for number in NUMBER_RE.findall(checked):
            if normalize_numbers(number) not in normalized:
                errors.append(f"{label}: the number {number} is not in the cited sources")
    return findings


def check_manifest(inv_dir, errors):
    manifest = lib.load_manifest(inv_dir)
    if manifest is None:
        return
    listed = set()
    for entry in manifest["files"]:
        if entry.get("status") == "duplicate":
            target = lib.REPO / entry["repo_path"]
            if not target.is_file() or lib.sha256_file(target) != entry["sha256"]:
                errors.append(f"{inv_dir.name}: broken duplicate, {entry['path']} points to {entry['repo_path']}")
        if entry.get("status") != "imported":
            continue
        listed.add(entry["repo_path"])
        target = lib.REPO / entry["repo_path"]
        if not target.is_file():
            errors.append(f"{inv_dir.name}: manifest, missing file {entry['repo_path']}")
        elif lib.sha256_file(target) != entry["sha256"]:
            errors.append(f"{inv_dir.name}: hash mismatch {entry['repo_path']}")
    for dirpath, _, filenames in os.walk(inv_dir / "sources"):
        for name in filenames:
            if name == ".DS_Store" or name.startswith("._"):
                continue
            rel = str((Path(dirpath) / name).relative_to(lib.REPO))
            if rel not in listed:
                errors.append(f"{inv_dir.name}: file not in manifest {rel}")


def check_scan(inv_dir, known, errors):
    for dirpath, _, filenames in os.walk(inv_dir):
        for name in filenames:
            if name.startswith("._") or name == "local_only_hashes.sha256.gz":
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(lib.REPO)
            size = path.stat().st_size
            if size > lib.MAX_FILE_BYTES and name != "data_manifest.json":
                errors.append(f"{rel}: {size / 1e6:.0f} MB, above the limit")
            if name in (".env",) or name.startswith(".env.") or name.endswith((".pem", ".key")):
                errors.append(f"{rel}: forbidden file name")
            if path.suffix.lower() in lib.IMAGE_EXT:
                continue
            try:
                hits = lib.scan_bytes(lib.read_for_scan(path), known)
            except (OSError, EOFError, gzip.BadGzipFile, ValueError) as exc:
                errors.append(f"{rel}: unreadable by the scan, {type(exc).__name__}")
                continue
            if hits:
                errors.append(f"{rel} : {', '.join(sorted(set(h.split(':')[0] for h in hits)))}")


def fill_or_check_evidence(inv_dir, fill, errors):
    path = inv_dir / "EVIDENCE.md"
    text = path.read_text()
    manifest = lib.load_manifest(inv_dir) or {"files": []}
    # Build lookup: repo-relative path -> entry (for cross-investigation refs)
    # Also include local sources/ paths for backward compatibility
    by_repo_path = {}
    for e in manifest["files"]:
        if e.get("repo_path"):
            by_repo_path[e["repo_path"]] = e
        if e.get("path"):
            by_repo_path[f"sources/{e['path']}"] = e
    # Load cross-investigation manifests
    for other_inv in lib.investigation_dirs():
        if other_inv != inv_dir:
            other_manifest = lib.load_manifest(other_inv)
            if other_manifest:
                for e in other_manifest["files"]:
                    if e.get("repo_path"):
                        by_repo_path[e["repo_path"]] = e
    initial_errors = len(errors)

    def resolve(match):
        rel, value = match.group(1), match.group(2)
        # Try to resolve: first check if it's a local file in this investigation
        target = inv_dir / rel
        if target.is_file():
            digest = lib.sha256_file(target)
            recorded = by_repo_path.get(f"sources/{rel}") or by_repo_path.get(rel)
            if recorded and recorded.get("sha256") and recorded["sha256"] != digest:
                errors.append(f"{inv_dir.name}: EVIDENCE, hash mismatch with manifest for {rel}")
                return match.group(0)
        # Then check in manifest by repo_path (for cross-investigation refs)
        elif rel in by_repo_path:
            entry = by_repo_path[rel]
            if entry.get("sha256"):
                digest = entry["sha256"]
            else:
                errors.append(f"{inv_dir.name}: EVIDENCE cites {rel}, no hash in manifest")
                return match.group(0)
        else:
            errors.append(f"{inv_dir.name}: EVIDENCE cites {rel}, neither present nor in the manifest")
            return match.group(0)
        if not fill and value != "auto" and value != digest and value != "local_only":
            errors.append(f"{inv_dir.name}: EVIDENCE, wrong hash for {rel}")
        if value == "auto" and not fill:
            errors.append(f"{inv_dir.name}: EVIDENCE, hash not filled for {rel} (--fill)")
        return f"| `{rel}` | {digest} |"

    # EVIDENCE.md may also contain tables of endpoints, services or facts.
    # Only rows in an explicitly headed SHA-256 table declare file hashes.
    in_hash_table = False
    new_lines = []
    for line in text.splitlines(keepends=True):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 2 and cells[1].upper() == "SHA-256":
            in_hash_table = True
        elif not line.startswith("|"):
            in_hash_table = False
        elif in_hash_table and not re.fullmatch(r"[|\s:-]+", line):
            if not EVIDENCE_ROW_RE.match(line):
                errors.append(f"{inv_dir.name}: malformed evidence row")
            else:
                line = EVIDENCE_ROW_RE.sub(resolve, line)
        new_lines.append(line)
    new_text = "".join(new_lines)
    if fill and len(errors) == initial_errors and new_text != text:
        path.write_text(new_text)


def check_style(md_path, errors):
    if "\u2014" in md_path.read_text():
        errors.append(f"{md_path.relative_to(lib.REPO)}: em dash, use a comma or two sentences")


def check_links(md_path, errors):
    for target in LINK_RE.findall(md_path.read_text()):
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        if not (md_path.parent / target.split("#")[0]).exists():
            errors.append(f"{md_path.relative_to(lib.REPO)}: broken link {target}")


def check_investigation(inv_dir, known, fill, errors, ids):
    initial_errors = len(errors)
    for name in REQUIRED_FILES:
        if not (inv_dir / name).exists():
            errors.append(f"{inv_dir.name}: {name} missing")
    if any(not (inv_dir / name).exists() for name in ("STATUS.md", "FINDINGS.md", "EVIDENCE.md")):
        return
    fields, _ = lib.parse_status((inv_dir / "STATUS.md").read_text())
    if fields is None:
        errors.append(f"{inv_dir.name}: STATUS.md has no --- block")
    else:
        for key in ("id", "title", "state", "updated_utc", "origin", "version"):
            if not fields.get(key):
                errors.append(f"{inv_dir.name}: STATUS.md, field {key} missing")
        if fields.get("id") != inv_dir.name:
            errors.append(f"{inv_dir.name}: STATUS.md, id differs from the folder")
        if fields.get("state") not in lib.STATES:
            errors.append(f"{inv_dir.name}: STATUS.md, unknown state {fields.get('state')}")
    findings = check_findings(inv_dir, errors)
    for finding in findings:
        for other_id, other_finding in re.findall(r"\b([a-z0-9-]+):(F-\d{3,})", finding.get("Links", "")):
            other_path = lib.REPO / "investigations" / other_id / "FINDINGS.md"
            if other_id not in ids or not other_path.is_file():
                errors.append(f"{inv_dir.name}:{finding['id']}: link to missing {other_id}:{other_finding}")
            else:
                other, _ = lib.parse_findings(other_path.read_text())
                if other_finding not in [f["id"] for f in other]:
                    errors.append(f"{inv_dir.name}:{finding['id']}: link to missing {other_id}:{other_finding}")
    check_manifest(inv_dir, errors)
    check_scan(inv_dir, known, errors)
    for name in AUTHORED:
        if (inv_dir / name).exists():
            check_links(inv_dir / name, errors)
            check_style(inv_dir / name, errors)
    # --fill may refresh a correctly re-imported snapshot, but must not rewrite
    # recorded evidence when its sources or the investigation fail validation.
    fill_or_check_evidence(inv_dir, fill and len(errors) == initial_errors, errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?")
    parser.add_argument("--fill", action="store_true")
    args = parser.parse_args()
    known = lib.known_secret_values(lib.env_files_from_environment())
    errors = []
    ids = {p.name for p in lib.investigation_dirs()}
    if args.target:
        check_investigation(Path(args.target).resolve(), known, args.fill, errors, ids)
    else:
        for inv_dir in lib.investigation_dirs():
            check_investigation(inv_dir, known, args.fill, errors, ids)
        for name in ("README.md", "MASTER_REPORT.md", "INVENTORY.md", "METHODOLOGY.md", "CONTRIBUTING.md"):
            if (lib.REPO / name).exists():
                check_links(lib.REPO / name, errors)
                check_style(lib.REPO / name, errors)
    for line in errors:
        print("ERROR", line)
    print(f"{len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
