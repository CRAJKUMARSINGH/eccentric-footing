#!/usr/bin/env python3
"""
Build all 28 design sheets into output/ds/.

Usage:
    python ds/build_all.py
    python ds/build_all.py --outdir path/to/folder
"""
from __future__ import annotations

import argparse
import os
import sys

# allow running from repo root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ds.core.build import build
from ds.sheets import footings, elements, analysis, loads

# ------------------------------------------------------------------ registry
ALL_SHEETS = (
    footings.SHEETS
    + elements.SHEETS
    + analysis.SHEETS
    + loads.SHEETS
)


def main(outdir: str = "output/ds") -> None:
    os.makedirs(outdir, exist_ok=True)

    built, failed = [], []
    for factory in ALL_SHEETS:
        spec = factory()
        try:
            path = build(spec, outdir)
            built.append(os.path.basename(path))
            print(f"  OK  {os.path.basename(path)}")
        except Exception as exc:  # noqa: BLE001
            failed.append((spec.key, str(exc)))
            print(f"  FAIL {spec.key}: {exc}")

    print(f"\n{len(built)} built, {len(failed)} failed")
    if failed:
        for key, err in failed:
            print(f"  {key}: {err}")
        sys.exit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build all DS sheets")
    ap.add_argument("--outdir", default="output/ds", help="Output directory")
    args = ap.parse_args()
    main(args.outdir)
