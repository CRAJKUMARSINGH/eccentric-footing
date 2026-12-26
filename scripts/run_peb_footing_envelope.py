#!/usr/bin/env python3
"""Run a PEB input and emit a unified Design Envelope (markdown + optional HTML).

Usage:
    python scripts/run_peb_footing_envelope.py peb/samples/s01_warehouse.json \
        --out output/envelope_s01 [--html] [--no-footings] [--no-optimize]

Thin CLI over :mod:`reports.envelope_runner` (also used by ``peb.run
--envelope``).  Strips illustrative metadata (_note/title/location)
before validation, runs the PEB screening engine in dry-run mode, designs
a representative eccentric pad footing from the governing
portal-estimate forces, and writes ``DESIGN_ENVELOPE.md`` (and ``.html``
with ``--html``).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("input_pos", nargs="?", help="PEB input JSON/CSV (positional)")
    ap.add_argument("--input", dest="input_opt", help="PEB input JSON/CSV")
    ap.add_argument("--out", "-o", default="output/envelope", help="output directory")
    ap.add_argument("--project-name", "--project", dest="project_name", default=None,
                    help="override project name in envelope")
    ap.add_argument("--html", action="store_true", help="also write DESIGN_ENVELOPE.html")
    ap.add_argument("--no-footings", action="store_true",
                    help="skip footing design; emit PEB-only envelope")
    ap.add_argument("--no-optimize", action="store_true",
                    help="skip optimizer (faster, uses input sections)")
    args = ap.parse_args(argv)

    args.input = args.input_opt or args.input_pos
    if not args.input:
        ap.error("input JSON/CSV is required (positional or --input)")

    try:
        from reports.envelope_runner import run_for_file
        res = run_for_file(
            args.input, args.out,
            project_name=args.project_name,
            html=args.html,
            design_footings_flag=not args.no_footings,
            run_optimize=not args.no_optimize,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(f"wrote {res['md']}")
    if res["html"]:
        print(f"wrote {res['html']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
