#!/usr/bin/env python3
"""Build a standalone HTML gallery for a PEB ``07_drawings`` folder.

Thin CLI wrapper over ``peb.drawings_gallery`` (also generated
automatically at the end of every ``peb.run``).

Usage:
    python scripts/build_drawings_gallery.py output/peb_arbitrary_heavy2/07_drawings
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("drawings_dir", help="path to a 07_drawings folder")
    args = ap.parse_args(argv)
    d = Path(args.drawings_dir)
    if not d.is_dir():
        print(f"ERROR: not a directory: {d}", file=sys.stderr)
        return 2
    from peb.drawings_gallery import build_gallery
    out = build_gallery(d)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
