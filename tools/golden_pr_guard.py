#!/usr/bin/env python3
"""Fail a PR that moves a golden without saying why.

    python -m tools.golden_pr_guard --changed a.json b.json --body-file body.md
"""
from __future__ import annotations

import argparse
import sys

from tools._gate import fail, ok

HEADING = "## Golden impact"
PLACEHOLDER = ("<!--", "which fixtures", "why")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--changed", nargs="*", default=[])
    ap.add_argument("--body-file", required=True)
    args = ap.parse_args(argv)
    touched = [c for c in args.changed if c.startswith("tests/golden/")]
    if not touched:
        return ok("no golden files touched")
    try:
        with open(args.body_file, encoding="utf-8") as fh:
            body = fh.read()
    except OSError:
        return fail("cannot read the PR body")
    if HEADING not in body:
        return fail(f"{len(touched)} golden file(s) changed but the PR body has "
                    f"no '{HEADING}' section")
    section = body.split(HEADING, 1)[1].split("\n## ", 1)[0]
    prose = [ln for ln in section.splitlines()
             if ln.strip() and not ln.strip().startswith(PLACEHOLDER)]
    if not prose:
        return fail(f"'{HEADING}' section is empty")
    return ok(f"golden impact declared for {len(touched)} file(s)")


if __name__ == "__main__":
    sys.exit(main())
