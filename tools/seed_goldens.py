#!/usr/bin/env python3
"""Rewrite the ``expected`` block of every footing golden from the live engine.

    python -m tools.seed_goldens            # report only
    python -m tools.seed_goldens --write    # rewrite expected blocks

A golden is only trusted once its numbers came from the engine and a human
read the diff afterwards (see ``docs/audit/GOLDEN-POLICY.md``). The rewrite
preserves every request block untouched; only ``expected`` moves.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from struds.api import (  # noqa: E402
    ColumnStub,
    Constraints,
    DesignRequest,
    Loads,
    Material,
    Soil,
    design,
)
from struds.errors import CodeViolation  # noqa: E402
from tools._gate import ROOT as R  # noqa: E402
from tools._gate import ok  # noqa: E402

GOLDEN = R / "tests" / "golden" / "footing"


def request_of(data: dict) -> DesignRequest:
    r = data["request"]
    return DesignRequest(
        column=ColumnStub(**r["column"]),
        loads=Loads(**r["loads"]),
        soil=Soil(**r["soil"]),
        material=Material(**r.get("material", {})),
        constraints=Constraints(**r["constraints"]),
    )


def build(path: Path, write: bool) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    req = request_of(data)
    try:
        res = design(req)
    except CodeViolation as exc:
        expected = {"raises": "CodeViolation",
                    "governing_field": exc.field or ""}
    else:
        tol = data.get("expected", {}).get("tolerance",
                                           {"L_mm": 50, "B_mm": 50, "D_mm": 50,
                                            "q_kpa": 5})
        expected = {
            "L": res.L,
            "B": res.B,
            "D": res.D,
            "q_max_kpa": round(res.pressure.q_max_kpa, 4),
            "q_min_kpa": round(res.pressure.q_min_kpa, 4),
            "contact_fraction": round(res.pressure.contact_fraction, 4),
            "status": res.pressure.status.name,
            "single_pad_ok": res.single_pad_ok,
            "strap_recommended": res.strap_recommended,
            "tolerance": tol,
        }
    row = {"case": data.get("id", path.stem), **expected}
    data["expected"] = expected
    if write:
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return row


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    for path in sorted(GOLDEN.glob("*.json")):
        if path.name.startswith("_"):
            continue
        row = build(path, args.write)
        if "raises" in row:
            print(f"{row['case']:<12} raises CodeViolation governed by "
                  f"{row['governing_field']}")
        else:
            print(f"{row['case']:<12} L{row['L']:>7.0f} B{row['B']:>7.0f} "
                  f"D{row['D']:>6.0f} q_max {row['q_max_kpa']:>7.1f} "
                  f"{row['status']}")
    return ok("written" if args.write else "report only")


if __name__ == "__main__":
    sys.exit(main())
