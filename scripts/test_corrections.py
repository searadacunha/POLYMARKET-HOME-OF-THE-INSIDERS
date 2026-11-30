#!/usr/bin/env python3
"""Check docs/corrections.json, the register of claims this repository later withdrew, corrected or narrowed.

For every entry: the cited files exist, each quote is in the file it is attributed to (at the cited commit, in the
cited archive, or in the checkout), the finding ids exist at the stated level, the claim is dated before its
correction, and the place of the original claim does not state it without the correction. An entry whose original
still stands unmarked must say so ("original not marked") and be listed in KNOWN_OPEN below.
Quotes are compared with runs of whitespace collapsed, because Markdown paragraphs wrap.
Run: python3 -B scripts/test_corrections.py (needs the git history of the checkout).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from phi_lib import parse_findings  # noqa: E402
import build_corrections as build  # noqa: E402

REGISTER = ROOT / "docs" / "corrections.json"
KINDS = {"false positive of a detector", "false positive of an investigation", "statistical error", "wrong figure",
         "overstatement"}
STATUSES = {"replaced", "marked", "original not marked"}
# Originals that still state the old claim without the correction. Each one is an open item, not a pass.
KNOWN_OPEN = {"C-002", "C-003", "C-005", "C-006", "C-007", "C-008", "C-009", "C-010", "C-011", "C-017", "C-018",
              "C-019", "C-022", "C-024"}


def flat(text):
    """`text` with every run of whitespace made one space."""
    return " ".join(text.split())


def git(root, *args):
    """Stdout of a git command in `root`, or None when it fails."""
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env={**os.environ, "TZ": "UTC"})
    return done.stdout if done.returncode == 0 else None


def read(root, path, commit=None):
    """The text of `path` in the checkout, or at `commit`; None when absent."""
    if commit:
        return git(root, "show", f"{commit}:{path}")
    file = root / path
    return file.read_text(encoding="utf-8", errors="replace") if file.is_file() else None


def has(text, quote):
    return text is not None and flat(quote) in flat(text)


def pointer(path):
    """The name a later note would use to point at a correction: its folder when the file name says nothing."""
    p = Path(path)
    return p.parent.name if p.name in {"REPORT.md", "README.md", "FINDINGS.md"} else p.name


def dated(root, side, where):
    """Problems with the date of one side: a commit gives its UTC date, unless a quoted text states the date."""
    out = []
    if side.get("commit"):
        day = git(root, "show", "-s", "--format=%ad", "--date=format-local:%Y-%m-%d", side["commit"])
        if day is None:
            out.append(f"{where}: commit {side['commit']} not found")
        elif "date_quote" not in side and day.strip() != side["date"][:10]:
            out.append(f"{where}: date {side['date']} is not the date of commit {side['commit']} ({day.strip()})")
    if "date_quote" in side:
        dq = side["date_quote"]
        if not has(read(root, dq["file"]), dq["quote"]):
            out.append(f"{where}: date quote not found in {dq['file']}: {dq['quote']!r}")
    elif not side.get("commit"):
        out.append(f"{where}: no commit and no date quote")
    return out


def before(root, claimed, correction):
    """True when the claim is dated before its correction (same day: the claim's commit is a strict ancestor)."""
    a, b = claimed["date"], correction["date"]
    if len(a) == len(b) and a != b:
        return a < b
    if a[:10] != b[:10]:
        return a[:10] < b[:10]
    ca, cb = claimed.get("commit"), correction.get("commit")
    return bool(ca and cb and ca != cb and git(root, "merge-base", "--is-ancestor", ca, cb) is not None)


def entry_problems(entry, root=ROOT):
    """One line per way `entry` is not supported by the files under `root`."""
    out, cid = [], entry.get("id", "?")
    claimed, correction, status = entry["claimed"], entry["correction"], entry["status"]
    if entry["kind"] not in KINDS:
        out.append(f"{cid}: unknown kind {entry['kind']!r}")
    if status not in STATUSES:
        return out + [f"{cid}: unknown status {status!r}"]
    for path in {claimed["file"], correction["file"], *(f["file"] for f in entry.get("findings", []))}:
        if not (root / path).is_file():
            out.append(f"{cid}: file does not exist: {path}")
    if out:
        return out
    current = read(root, claimed["file"])
    if claimed.get("commit") and not has(read(root, claimed["file"], claimed["commit"]), claimed["quote"]):
        out.append(f"{cid}: claim not in {claimed['file']} at {claimed['commit']}")
    if "archive" in claimed:
        archive = root / claimed["archive"]["file"]
        if not archive.is_file() or not has(archive.read_text(encoding="utf-8"), claimed["quote"]):
            out.append(f"{cid}: claim not in archive {claimed['archive']['file']}")
        elif hashlib.sha256(archive.read_bytes()).hexdigest() != claimed["archive"]["sha256"]:
            out.append(f"{cid}: archive {claimed['archive']['file']} does not have the stated SHA-256")
    if not claimed.get("commit") and "archive" not in claimed and not has(current, claimed["quote"]):
        out.append(f"{cid}: claim not in {claimed['file']}")
    text = read(root, correction["file"])
    if not has(text, correction["quote"]):
        out.append(f"{cid}: correction not in {correction['file']}: {correction['quote']!r}")
    if correction.get("commit") and not has(read(root, correction["file"], correction["commit"]), correction["quote"]):
        out.append(f"{cid}: correction not in {correction['file']} at {correction['commit']}")
    for also in entry.get("also_in", []):
        if not has(read(root, also["file"]), also["quote"]):
            out.append(f"{cid}: not in {also['file']}: {also['quote']!r}")
    out += dated(root, claimed, f"{cid} claim") + dated(root, correction, f"{cid} correction")
    if not before(root, claimed, correction):
        out.append(f"{cid}: the claim ({claimed['date']}) is not dated before its correction ({correction['date']})")
    for finding in entry.get("findings", []):
        levels = {f["id"]: f["level"] for f in parse_findings(read(root, finding["file"]))[0]}
        if levels.get(finding["id"]) != finding["level"]:
            out.append(f"{cid}: {finding['file']} {finding['id']} is {levels.get(finding['id'])}, not {finding['level']}")
    stands, marker = has(current, claimed["quote"]), entry.get("marker")
    if status == "replaced" and stands:
        out.append(f"{cid}: status replaced, but {claimed['file']} still states the claim")
    if status in {"replaced", "marked"} and not (marker and has(current, marker)):
        out.append(f"{cid}: status {status}, but the correction is not in {claimed['file']}: {marker!r}")
    if status == "marked" and not stands:
        out.append(f"{cid}: status marked, but the claim is no longer in {claimed['file']}: use replaced")
    if status == "original not marked":
        if not stands:
            out.append(f"{cid}: listed as not marked, but {claimed['file']} no longer states the claim: update the register")
        if marker:
            out.append(f"{cid}: an entry not marked has no marker")
        if pointer(correction["file"]) in (current or ""):
            out.append(f"{cid}: {claimed['file']} now names {pointer(correction['file'])}: check whether it is marked")
    return out


def load(path=REGISTER):
    return json.loads(path.read_text(encoding="utf-8"))


class Register(unittest.TestCase):
    def test_every_entry_is_supported_by_the_repository(self):
        problems = [p for e in load()["corrections"] for p in entry_problems(e)]
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_ids_are_unique_and_in_order(self):
        ids = [e["id"] for e in load()["corrections"]]
        self.assertEqual(ids, [f"C-{i:03d}" for i in range(1, len(ids) + 1)])

    def test_every_real_entry_fails_when_one_part_is_altered(self):
        """Negative controls on the real register: a check that passes whatever the text says proves nothing."""
        for entry in load()["corrections"]:
            other = "marked" if entry["status"] != "marked" else "replaced"
            for label, broken in (("claim", {**entry, "claimed": {**entry["claimed"], "quote": entry["claimed"]["quote"] + " (altered)"}}),
                                  ("correction", {**entry, "correction": {**entry["correction"], "quote": entry["correction"]["quote"] + " (altered)"}}),
                                  ("status", {**entry, "status": other, "marker": entry["marker"] or entry["correction"]["quote"]})):
                with self.subTest(entry=entry["id"], altered=label):
                    self.assertNotEqual(entry_problems(broken), [])

    def test_open_items_are_the_known_list(self):
        unmarked = {e["id"] for e in load()["corrections"] if e["status"] == "original not marked"}
        self.assertEqual(unmarked, KNOWN_OPEN)
        print(f"\nopen: {len(unmarked)} originals still state a corrected claim without the correction: "
              f"{', '.join(sorted(unmarked))}", file=sys.stderr)


def _entry(**changes):
    """A synthetic entry whose files live in a temporary folder."""
    entry = {"id": "C-900", "kind": "wrong figure", "status": "replaced", "marker": "The total is 12.",
             "claimed": {"file": "note.md", "quote": "The total is 11.", "date": "2026-01-01",
                         "archive": {"file": "archive/note.md", "sha256": ""},
                         "date_quote": {"file": "archive/note.md", "quote": "Written 1 January 2026."}},
             "correction": {"file": "erratum.md", "quote": "11 was a typing error.", "date": "2026-01-02",
                            "date_quote": {"file": "erratum.md", "quote": "Written 2 January 2026."}},
             "findings": [{"file": "FINDINGS.md", "id": "F-001", "level": "REFUTED"}]}
    for key, value in changes.items():
        part, _, field = key.partition("__")
        if field:
            entry[part] = {**entry[part], field: value}
        else:
            entry[part] = value
    return entry


class Negatives(unittest.TestCase):
    """Each check must fail on a copy built to break it, and pass on the copy that is right."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "archive").mkdir()
        self.write("archive/note.md", "Written 1 January 2026.\n\nThe total\nis 11.\n")
        self.write("note.md", "Written 1 January 2026.\n\nThe total is 12.\n")
        self.write("erratum.md", "Written 2 January 2026. 11 was a typing error.\n")
        self.write("FINDINGS.md", "## F-001 | REFUTED | The total is 11\n- Sources: note.md\n")

    def write(self, path, text):
        (self.root / path).write_text(text, encoding="utf-8")

    def problems(self, entry):
        if "archive" in entry["claimed"] and not entry["claimed"]["archive"]["sha256"]:
            data = (self.root / entry["claimed"]["archive"]["file"]).read_bytes()
            entry["claimed"]["archive"]["sha256"] = hashlib.sha256(data).hexdigest()
        return entry_problems(entry, self.root)

    def test_the_right_entry_passes(self):
        self.assertEqual(self.problems(_entry()), [])

    def test_a_missing_file_fails(self):
        self.assertEqual(self.problems(_entry(correction__file="gone.md")), ["C-900: file does not exist: gone.md"])

    def test_a_missing_quote_fails(self):
        found = self.problems(_entry(correction__quote="11 was a rounding error."))
        self.assertEqual(found, ["C-900: correction not in erratum.md: '11 was a rounding error.'"])

    def test_a_claim_absent_from_its_archive_fails(self):
        found = self.problems(_entry(claimed__quote="The total is 10."))
        self.assertEqual(found, ["C-900: claim not in archive archive/note.md"])

    def test_an_archive_with_another_hash_fails(self):
        entry = _entry(claimed__archive={"file": "archive/note.md", "sha256": "0" * 64})
        self.assertEqual(self.problems(entry), ["C-900: archive archive/note.md does not have the stated SHA-256"])

    def test_marked_while_the_old_sentence_stands_alone_fails(self):
        self.write("note.md", "The total is 11.\n")
        found = self.problems(_entry(status="marked"))
        self.assertEqual(found, ["C-900: status marked, but the correction is not in note.md: 'The total is 12.'"])

    def test_replaced_while_the_old_sentence_stands_fails(self):
        self.write("note.md", "The total is 11. The total is 12.\n")
        self.assertEqual(self.problems(_entry()), ["C-900: status replaced, but note.md still states the claim"])
        self.assertEqual(self.problems(_entry(status="marked")), [])

    def test_not_marked_is_reported_until_the_original_changes(self):
        self.write("note.md", "The total is 11.\n")
        self.assertEqual(self.problems(_entry(status="original not marked", marker=None)), [])
        self.write("note.md", "The total is 11. See erratum.md.\n")
        found = self.problems(_entry(status="original not marked", marker=None))
        self.assertEqual(found, ["C-900: note.md now names erratum.md: check whether it is marked"])
        self.write("note.md", "The total is 12.\n")
        found = self.problems(_entry(status="original not marked", marker=None))
        self.assertEqual(found, ["C-900: listed as not marked, but note.md no longer states the claim: update the register"])

    def test_a_claim_dated_after_its_correction_fails(self):
        found = self.problems(_entry(correction__date="2025-12-31"))
        self.assertEqual(found, ["C-900: the claim (2026-01-01) is not dated before its correction (2025-12-31)"])
        found = self.problems(_entry(correction__date="2026-01-01"))
        self.assertEqual(found, ["C-900: the claim (2026-01-01) is not dated before its correction (2026-01-01)"])

    def test_a_date_without_evidence_fails(self):
        entry = _entry()
        del entry["correction"]["date_quote"]
        self.assertEqual(self.problems(entry), ["C-900 correction: no commit and no date quote"])
        found = self.problems(_entry(correction__date_quote={"file": "erratum.md", "quote": "Written 3 January 2026."}))
        self.assertEqual(found, ["C-900 correction: date quote not found in erratum.md: 'Written 3 January 2026.'"])

    def test_a_finding_at_another_level_or_missing_fails(self):
        found = self.problems(_entry(findings=[{"file": "FINDINGS.md", "id": "F-001", "level": "CONFIRMED"}]))
        self.assertEqual(found, ["C-900: FINDINGS.md F-001 is REFUTED, not CONFIRMED"])
        found = self.problems(_entry(findings=[{"file": "FINDINGS.md", "id": "F-002", "level": "REFUTED"}]))
        self.assertEqual(found, ["C-900: FINDINGS.md F-002 is None, not REFUTED"])

    def test_an_unknown_kind_or_status_fails(self):
        self.assertEqual(self.problems(_entry(kind="typo")), ["C-900: unknown kind 'typo'"])
        self.assertEqual(self.problems(_entry(status="fixed")), ["C-900: unknown status 'fixed'"])


class Git(unittest.TestCase):
    """The commit checks, on a two-commit repository built here."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        env = "-c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false"
        self.commits = []
        for text, day in (("The total is 11.\n", "2026-01-01T10:00:00Z"), ("The total is 12.\n", "2026-01-01T11:00:00Z")):
            (self.root / "note.md").write_text(text, encoding="utf-8")
            (self.root / "erratum.md").write_text("11 was a typing error.\n" if "12" in text else "", encoding="utf-8")
            for args in (["init", "-q"] if not self.commits else [], ["add", "-A"], [*env.split(), "commit", "-q", "-m", "x", "--date", day]):
                if args:
                    subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True,
                                   env={**os.environ, "GIT_COMMITTER_DATE": day})
            self.commits.append(git(self.root, "rev-parse", "HEAD").strip())

    def entry(self, first, second):
        return {"id": "C-901", "kind": "wrong figure", "status": "replaced", "marker": "The total is 12.",
                "claimed": {"file": "note.md", "quote": "The total is 11.", "date": "2026-01-01", "commit": first},
                "correction": {"file": "erratum.md", "quote": "11 was a typing error.", "date": "2026-01-01", "commit": second}}

    def test_same_day_commits_in_order_pass(self):
        self.assertEqual(entry_problems(self.entry(*self.commits), self.root), [])

    def test_same_day_commits_in_the_wrong_order_fail(self):
        found = entry_problems(self.entry(self.commits[1], self.commits[0]), self.root)
        self.assertIn("C-901: claim not in note.md at " + self.commits[1], found)
        self.assertIn("C-901: the claim (2026-01-01) is not dated before its correction (2026-01-01)", found)

    def test_a_date_that_is_not_the_commit_date_fails(self):
        entry = self.entry(*self.commits)
        entry["claimed"]["date"] = "2025-12-31"
        self.assertEqual(entry_problems(entry, self.root),
                         [f"C-901 claim: date 2025-12-31 is not the date of commit {self.commits[0]} (2026-01-01)"])

    def test_an_unknown_commit_fails(self):
        entry = self.entry("0" * 40, self.commits[1])
        self.assertIn(f"C-901 claim: commit {'0' * 40} not found", entry_problems(entry, self.root))


class Page(unittest.TestCase):
    """docs/corrections.md is the register rendered by scripts/build_corrections.py, and --check sees a stale page."""

    def register(self):
        claimed = {"file": "a.md", "quote": "Q1", "date": "2026-01-01"}
        correction = {"file": "b.md", "quote": "Q2", "date": "2026-01-02T08:00Z"}
        return {"corrections": [
            {"id": "C-900", "title": "A | B", "kind": "wrong figure", "claimed": {**claimed, "commit": "abc1234"},
             "replaced_by": "R.", "correction": correction, "status": "replaced", "marker": "M"},
            {"id": "C-901", "title": "C", "kind": "overstatement", "claimed": claimed, "replaced_by": "R.",
             "correction": correction, "status": "original not marked", "marker": None, "frozen": True,
             "findings": [{"file": "F.md", "id": "F-001", "level": "REFUTED"}], "note": "N."}]}

    def test_the_committed_page_is_the_rendered_register(self):
        self.assertEqual(build.PAGE.read_text(encoding="utf-8"), build.render(load()))

    def test_render_states_counts_dates_and_the_place_of_each_claim(self):
        page = flat(build.render(self.register()))
        self.assertIn("2 corrections. At the place of the original claim: 1 replaced by the corrected text, 0 kept with "
                      "the correction beside it, 1 still stating the old claim without the correction.", page)
        self.assertIn("| [C-900](#c-900) | wrong figure | A \\| B | 2026-01-01, commit `abc1234` | 2026-01-02 08:00 UTC "
                      "| replaced |", page)
        self.assertIn("| [C-901](#c-901) | overstatement | C | 2026-01-01 | 2026-01-02 08:00 UTC | **not marked** |", page)
        self.assertIn("Claimed on 2026-01-01 in [`a.md`](../a.md): > Q1 Corrected on 2026-01-02 08:00 UTC in [`b.md`](../b.md): "
                      "> Q2 R. Original place: the sentence is gone from [`a.md`](../a.md), which now reads: > M ## C-901", page)
        self.assertIn("without the correction, an open item. The file is frozen and is not rewritten. Findings: F-001 of "
                      "[`F.md`](../F.md) (REFUTED). N.", page)

    def test_check_fails_on_a_stale_page_and_writes_nothing(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        (folder / "corrections.json").write_text(json.dumps(self.register()), encoding="utf-8")
        page = folder / "corrections.md"
        page.write_text("old\n", encoding="utf-8")
        saved = build.REGISTER, build.PAGE, sys.argv
        self.addCleanup(lambda: (setattr(build, "REGISTER", saved[0]), setattr(build, "PAGE", saved[1]), setattr(sys, "argv", saved[2])))
        build.REGISTER, build.PAGE = folder / "corrections.json", page
        sys.argv = ["build_corrections.py", "--check"]
        self.assertEqual(build.main(), 1)
        self.assertEqual(page.read_text(encoding="utf-8"), "old\n")
        sys.argv = ["build_corrections.py"]
        self.assertEqual(build.main(), 0)
        sys.argv = ["build_corrections.py", "--check"]
        self.assertEqual(build.main(), 0)
        page.unlink()
        self.assertEqual(build.main(), 1)


if __name__ == "__main__":
    unittest.main()
