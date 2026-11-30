#!/usr/bin/env python3
"""check_pins.py: each rule fails on one unpinned example and stays silent on its pinned twin; the real files pass."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_pins as c  # noqa: E402

SHA = "11d5960a326750d5838078e36cf38b85af677262"
H = "--hash=sha256:" + "ab" * 32


class Rules(unittest.TestCase):
    def test_an_action_by_tag_or_branch_fails_by_sha_or_local_passes(self):
        text = (f"    steps:\n      - uses: actions/checkout@{SHA} # v4.4.0\n      - uses: actions/setup-python@v5\n"
                f"        uses: 'owner/repo/sub@main'\n      - uses: ./local-action\n      - uses: actions/cache@{SHA[:12]}\n")
        self.assertEqual(c.action_problems("w.yml", text), [
            "w.yml: action not pinned by a full commit SHA: actions/setup-python@v5",
            "w.yml: action not pinned by a full commit SHA: owner/repo/sub@main",
            f"w.yml: action not pinned by a full commit SHA: actions/cache@{SHA[:12]}"])

    def test_a_container_action_needs_a_digest(self):
        text = f"- uses: docker://alpine:3.20\n- uses: docker://alpine@sha256:{'cd' * 32}\n"
        self.assertEqual(c.action_problems("w.yml", text), ["w.yml: container action without a digest: docker://alpine:3.20"])

    def test_a_pip_install_without_hashes_fails(self):
        text = ("run: python -m pip install coverage==7.17.5\nrun: python -m pip install --require-hashes -r requirements/coverage.txt\n"
                '  "$RUNNER_TEMP/sdk/bin/pip" install mcp\n  pip3 install --no-index --no-deps dist/x.whl\n  - name: Install coverage.py with pip\n')
        self.assertEqual(c.pip_problems("w.yml", text), ["w.yml: pip install without --require-hashes: run: python -m pip install coverage==7.17.5",
                                                         'w.yml: pip install without --require-hashes: "$RUNNER_TEMP/sdk/bin/pip" install mcp'])

    def test_a_requirement_needs_an_exact_pin_and_a_hash(self):
        text = (f"# comment\n\nok==1.2.3 \\\n    {H}\nextra[cli]==2.0 {H}\nmarked==1.0 ; sys_platform == 'win32' {H}\n"
                f"loose>=1.0 {H}\nstar==1.* {H}\nbare\nunhashed==4.5.6\n")
        self.assertEqual(c.requirement_problems("r.txt", text), [
            "r.txt: not an exact == pin: loose>=1.0", "r.txt: not an exact == pin: star==1.*", "r.txt: not an exact == pin: bare",
            "r.txt: no sha256 hash: unhashed==4.5.6"])

    def test_a_build_requirement_that_is_a_range_fails(self):
        self.assertEqual(c.build_problems("p.toml", '[build-system]\nrequires = ["setuptools>=77", "wheel==0.45.1", "x ~= 1.0"]\n'),
                         ["p.toml: build requirement is not an exact == pin: setuptools>=77",
                          "p.toml: build requirement is not an exact == pin: x ~= 1.0"])
        self.assertEqual(c.build_problems("p.toml", '[project]\nname = "x"\n'), [])

    def test_a_base_image_by_tag_fails_by_digest_passes(self):
        text = (f"FROM python:3.12.8-slim-bookworm AS build\nFROM --platform=linux/amd64 python@sha256:{'ef' * 32}\n"
                f"from scratch\nFROM python:3.12.8@sha256:{'01' * 32}\n")
        self.assertEqual(c.image_problems("Dockerfile", text), ["Dockerfile: base image without a digest: python:3.12.8-slim-bookworm"])


class Checkout(unittest.TestCase):
    def test_the_repository_is_pinned(self):
        self.assertEqual(c.check(c.ROOT), [])

    def test_a_copy_with_one_regression_per_file_fails_on_each(self):
        root = Path(tempfile.mkdtemp(prefix="pins-"))
        self.addCleanup(shutil.rmtree, root, True)
        for name in (".github/workflows", "requirements", "deploy/viewer"):
            shutil.copytree(c.ROOT / name, root / name)
        shutil.copy2(c.ROOT / "pyproject.toml", root / "pyproject.toml")
        self.assertEqual(c.check(root), [])
        (root / ".github/workflows/extra.yml").write_text("steps:\n  - uses: actions/checkout@v4\n  - run: pip install mcp\n")
        (root / "requirements/extra.txt").write_text("coverage>=7\n")
        toml = root / "pyproject.toml"
        toml.write_text(toml.read_text().replace('"setuptools==84.2.1"', '"setuptools>=77"'))
        docker = root / "deploy/viewer/Dockerfile"
        docker.write_text(docker.read_text().split("@sha256:")[0] + "\n")
        self.assertEqual(c.check(root), [
            ".github/workflows/extra.yml: action not pinned by a full commit SHA: actions/checkout@v4",
            ".github/workflows/extra.yml: pip install without --require-hashes: - run: pip install mcp",
            "requirements/extra.txt: not an exact == pin: coverage>=7",
            "pyproject.toml: build requirement is not an exact == pin: setuptools>=77",
            "deploy/viewer/Dockerfile: base image without a digest: python:3.12.8-slim-bookworm"])


if __name__ == "__main__":
    unittest.main()
