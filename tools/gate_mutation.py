#!/usr/bin/env python3
"""Mutation ratchet. Fails below the committed score.

    python -m tools.gate_mutation --check

The score lives in the repo (`docs/audit/mutation.md`), so it survives CI. Ratchet
upward only; a drop needs a named reason in the PR.

The gate reads the recorded score and never runs ``mutmut`` itself — a mutation
run rewrites source in place and is minutes long, so it belongs on a clean tree
by hand, not inside an every-PR gate.
"""
from __future__ import annotations

import argparse
import re

from tools._gate import ROOT, fail, ok

DOC = ROOT / "docs" / "audit" / "mutation.md"
SCORE = re.compile(r"^score:\s*([\d.]+)%", re.MULTILINE)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", required=True)
    ap.add_argument("--score", type=float, default=None,
                    help="record a new score (ratchets upward only)")
    args = ap.parse_args(argv)
    if not DOC.exists():
        return fail("no docs/audit/mutation.md")
    text = DOC.read_text(encoding="utf-8")
    m = SCORE.search(text)
    if not m:
        return fail("mutation.md has no 'score: N%' line")
    recorded = float(m.group(1))
    if args.score is None:
        return ok(f"recorded score {recorded}%")
    if args.score < recorded:
        return fail(f"score {args.score}% < recorded {recorded}%")
    DOC.write_text(SCORE.sub(f"score: {args.score}%", text), encoding="utf-8")
    return ok(f"score ratcheted {recorded}% -> {args.score}%")


if __name__ == "__main__":
    raise SystemExit(main())
