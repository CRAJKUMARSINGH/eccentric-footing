"""Release gate: run the offline suite, lint, and doc-contract checks.

Usage: python tools/release_gate.py [--tag vX.Y.Z]
Exit 0 only when every stage passes. See docs/RELEASE.md.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

STAGES = [
    ("pytest -m offline", [sys.executable, "-m", "pytest", "-m", "offline", "-q"]),
    ("ruff", [sys.executable, "-m", "ruff", "check", "."]),
    ("doc contract", [sys.executable, "-m", "pytest", "tests/test_doc_contract.py", "-q"]),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default=None, help="release tag being prepared")
    ap.add_argument("--skip-pytest", action="store_true")
    args = ap.parse_args(argv)

    failed = []
    for name, cmd in STAGES:
        if args.skip_pytest and "pytest" in name and name != "doc contract":
            print(f"SKIP {name}")
            continue
        print(f"=== {name} ===", flush=True)
        proc = subprocess.run(cmd, cwd=Path(__file__).resolve().parent.parent)
        if proc.returncode != 0:
            failed.append(name)
            print(f"FAILED: {name}")
        else:
            print(f"ok: {name}")

    if args.tag:
        print(f"release gate for {args.tag}: "
              + ("PASS" if not failed else f"FAIL {failed}"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
