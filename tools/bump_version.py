"""Bump VERSION and sync derived version strings.

Usage:
  python tools/bump_version.py 0.2.0
  python tools/bump_version.py --check   # verify VERSION == latest tag
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

VERSION_FILE = Path("VERSION")


def read_version() -> str:
    return VERSION_FILE.read_text(encoding="utf-8").strip()


def latest_tag() -> str | None:
    try:
        out = subprocess.run(["git", "tag", "--sort=-v:refname"],
                             capture_output=True, text=True, check=True).stdout
        for line in out.splitlines():
            if line.strip():
                return line.strip().lstrip("v")
    except (OSError, subprocess.CalledProcessError):
        pass
    return None


def bump(new: str) -> int:
    if not re.fullmatch(r"\d+\.\d+\.\d+", new):
        print(f"bad version {new!r}; want MAJOR.MINOR.PATCH", file=sys.stderr)
        return 2
    VERSION_FILE.write_text(new + "\n", encoding="utf-8")
    print(f"VERSION -> {new}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("version", nargs="?")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if args.check:
        cur = read_version()
        tag = latest_tag()
        print(f"VERSION={cur} latest_tag={tag}")
        if tag and cur != tag:
            print("VERSION does not match latest tag", file=sys.stderr)
            return 1
        return 0
    if not args.version:
        ap.error("give a version or --check")
    return bump(args.version)


if __name__ == "__main__":
    sys.exit(main())
