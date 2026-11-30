#!/usr/bin/env python3
"""docs/architecture.md describes every module of phi_forensics and every top-level folder, and names no missing path.

A module is described when its path (`phi_forensics/x.py`) appears in backticks; a folder, when `name/` does. A path
named is any backticked word, or Markdown link target, that holds a slash or ends in a file extension; a `*` in it is a
glob that must match. Top-level folders are those of `git ls-files`, so an untracked local folder is not required.
Run: python3 -B scripts/test_architecture_doc.py
"""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "architecture.md"
TOKEN = re.compile(r"`([^`\s]+)`")
LINK = re.compile(r"\]\(([^)\s]+)\)")
FILE = re.compile(r"[\w.-]+\.(?:md|py|toml|json|jsonl|yml|yaml|lock|csv|gz|txt|html|sql|sh)$")


def modules(root):
    """Every module and subfolder of phi_forensics, as repository paths."""
    package = root / "phi_forensics"
    found = [p.relative_to(root).as_posix() for p in package.rglob("*.py") if "tests" not in p.relative_to(package).parts]
    found += [p.relative_to(root).as_posix() + "/" for p in package.iterdir() if p.is_dir() and not p.name.startswith("__")]
    return sorted(found)


def folders(root):
    """The top-level folders that hold a tracked file."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    return sorted({line.split("/")[0] for line in listed if "/" in line})


def named_paths(text):
    """The backticked words and link targets of `text` that are paths."""
    words = TOKEN.findall(text) + [t for t in LINK.findall(text) if not t.startswith(("http://", "https://", "#"))]
    return sorted({w.rstrip(".,") for w in words if "/" in w or FILE.match(w)})


def problems(text, root, wanted_modules, wanted_folders):
    """One line per module or folder not described and per named path that does not exist under `root`."""
    out = [f"module not described: {m}" for m in wanted_modules if f"`{m}`" not in text]
    out += [f"folder not described: {f}/" for f in wanted_folders if f"`{f}/`" not in text]
    for path in named_paths(text):
        exists = any(root.glob(path.rstrip("/"))) if "*" in path else (root / path).exists()
        if not exists:
            out.append(f"names a path that does not exist: {path}")
    return out


class ArchitectureDoc(unittest.TestCase):
    def test_the_document_describes_the_checkout(self):
        self.assertEqual(problems(DOC.read_text(encoding="utf-8"), ROOT, modules(ROOT), folders(ROOT)), [])

    def test_the_lists_are_those_of_the_checkout(self):
        found = modules(ROOT)
        self.assertIn("phi_forensics/ledger.py", found)
        self.assertIn("phi_forensics/mcp/server.py", found)
        self.assertIn("phi_forensics/data/", found)
        self.assertNotIn("phi_forensics/tests/world.py", found)
        self.assertTrue({"phi_forensics", "investigations", "research_notes", "monitoring", ".github"} <= set(folders(ROOT)))

    def test_a_module_or_folder_left_out_is_reported(self):
        text = "`phi_forensics/ledger.py` and `scripts/`"
        self.assertEqual(problems(text, ROOT, ["phi_forensics/ledger.py", "phi_forensics/stats.py"], ["scripts", "monitoring"]),
                         ["module not described: phi_forensics/stats.py", "folder not described: monitoring/"])

    def test_a_missing_path_is_reported_and_other_code_words_are_not_paths(self):
        text = ("`phi_forensics/nope.py`, `investigations/*/NOPE.md`, `investigations/*/FINDINGS.md`, `nothing.json`, "
                "[a link](docs/missing.md), [web](https://example.org/x), `investigate.wallet_ledger`, `sources.HOSTS`, "
                "`data-api.polymarket.com`, `pyproject.toml`")
        self.assertEqual(problems(text, ROOT, [], []), [
            "names a path that does not exist: docs/missing.md", "names a path that does not exist: investigations/*/NOPE.md",
            "names a path that does not exist: nothing.json", "names a path that does not exist: phi_forensics/nope.py"])


if __name__ == "__main__":
    unittest.main()
