#!/usr/bin/env python3
"""Fail when a piece of the build or CI environment is not pinned to exact, verifiable bytes.

    python3 scripts/check_pins.py            # exit 1 and one line per problem

Rules: every action of .github/workflows/ is used by a full commit SHA (never a tag or a branch); every requirement of
requirements/*.txt is `name==version` with at least one sha256 hash; every `pip install` of a workflow checks hashes
(--require-hashes) or downloads nothing (--no-index); every build requirement of pyproject.toml is `name==version`; every FROM of deploy/**/Dockerfile names
its image by digest. Reads files only.
"""
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
EXACT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?==[A-Za-z0-9.+!-]+")
HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")
USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^\s'\"#]+)", re.M)
PIP_INSTALL = re.compile(r"\bpip3?['\"]?\s+install\b")
FROM = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", re.M | re.I)


def action_problems(name, text):
    """The `uses:` of a workflow that do not name a full commit SHA (a local ./action is part of the checkout)."""
    problems = []
    for used in USES.findall(text):
        if used.startswith("./"):
            continue
        if used.startswith("docker://"):
            if not re.search(r"@sha256:[0-9a-f]{64}$", used):
                problems.append(f"{name}: container action without a digest: {used}")
        elif not SHA.fullmatch(used.rpartition("@")[2]):
            problems.append(f"{name}: action not pinned by a full commit SHA: {used}")
    return problems


def pip_problems(name, text):
    """The `pip install` lines of a workflow that may download a file without checking its hash."""
    return [f"{name}: pip install without --require-hashes: {line.strip()}" for line in text.splitlines()
            if PIP_INSTALL.search(line) and "--require-hashes" not in line and "--no-index" not in line]


def requirement_problems(name, text):
    """The entries of a requirements file that are not `name==version` with a sha256 hash."""
    problems = []
    for entry in re.sub(r"\\\n", " ", text).splitlines():
        entry = entry.split(" #")[0].strip()
        if not entry or entry.startswith("#"):
            continue
        head = entry.split()[0]
        if not EXACT.fullmatch(head.split(";")[0]):
            problems.append(f"{name}: not an exact == pin: {head}")
        elif not HASH.search(entry):
            problems.append(f"{name}: no sha256 hash: {head}")
    return problems


def build_problems(name, text):
    """The build requirements of a pyproject.toml that are a range instead of one exact version."""
    requires = tomllib.loads(text).get("build-system", {}).get("requires", [])
    return [f"{name}: build requirement is not an exact == pin: {r}" for r in requires if not EXACT.fullmatch(r.replace(" ", ""))]


def image_problems(name, text):
    """The FROM images of a Dockerfile that are named by tag instead of digest."""
    return [f"{name}: base image without a digest: {image}" for image in FROM.findall(text)
            if image.lower() != "scratch" and not re.search(r"@sha256:[0-9a-f]{64}$", image)]


def check(root):
    """Every pinning problem of the checkout at `root`, as one line each."""
    problems = []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        text, name = path.read_text(encoding="utf-8"), path.relative_to(root).as_posix()
        problems += action_problems(name, text) + pip_problems(name, text)
    for path in sorted((root / "requirements").glob("*.txt")):
        problems += requirement_problems(path.relative_to(root).as_posix(), path.read_text(encoding="utf-8"))
    problems += build_problems("pyproject.toml", (root / "pyproject.toml").read_text(encoding="utf-8"))
    for path in sorted((root / "deploy").rglob("Dockerfile*")):
        problems += image_problems(path.relative_to(root).as_posix(), path.read_text(encoding="utf-8"))
    return problems


def main():
    problems = check(ROOT)
    print("\n".join(problems) or "ok: actions, requirements, build backend and base images are pinned")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
