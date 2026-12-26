#!/usr/bin/env python3
"""Render every drifting golden as a markdown table for the PR comment.

    python -m tools.golden_diff --out docs/audit/golden-diff.md
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from tools._gate import ok  # noqa: E402
from tools.golden_audit import audit, markdown  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    rows = audit()
    body = markdown(rows)
    if rows:
        body += ("\nReview the physics, then regenerate with "
                 "`python -m tools.seed_goldens --write` and read the diff.\n")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(body, encoding="utf-8")
    return ok(f"{len(rows)} row(s) -> {args.out}")


if __name__ == "__main__":
    sys.exit(main())
