#!/usr/bin/env python3
"""Verify the frozen behavioral replay without overwriting existing evidence."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_bytes(data, expected, label):
    if sha256(data) != expected:
        raise ValueError(f"SHA-256 mismatch: {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((HERE / "manifest.json").read_text())
    for name, digest in manifest["source_sha256"].items():
        verify_bytes((REPO / name).read_bytes(), digest, name)
    script = HERE / "rejouer.py"
    verify_bytes(script.read_bytes(), manifest["replay_sha256"], script.name)
    expected_outputs = {}
    for name, entry in manifest["results"].items():
        archived = HERE / "results" / name
        data = archived.read_bytes()
        if archived.suffix == ".gz":
            data = gzip.decompress(data)
            name = archived.stem
        verify_bytes(data, entry["sha256_uncompressed"], name)
        if len(data) != entry["bytes_uncompressed"]:
            raise ValueError(f"Byte count mismatch: {name}")
        expected_outputs[name] = data
    print(f"PASS: {len(manifest['source_sha256'])} pinned inputs, "
          f"{len(expected_outputs)} archived outputs and replay script.")
    if args.replay:
        with tempfile.TemporaryDirectory(prefix="polymarket-behavioral-") as directory:
            output = Path(directory)
            copied_script = output / script.name
            shutil.copyfile(script, copied_script)
            with (output / "resultats.txt").open("wb") as log:
                subprocess.run([sys.executable, "-u", str(copied_script)],
                               cwd=REPO, stdout=log, check=True)
            observed = {p.name for p in output.iterdir() if p != copied_script}
            if observed != set(expected_outputs):
                raise ValueError(f"Output filenames differ: {observed}")
            for name, expected in expected_outputs.items():
                if (output / name).read_bytes() != expected:
                    raise ValueError(f"Replay differs from archive: {name}")
        print(f"PASS: {len(expected_outputs)} replay outputs byte-identical.")


if __name__ == "__main__":
    main()
