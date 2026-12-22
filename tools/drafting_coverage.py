#!/usr/bin/env python3
"""Drafting coverage gate — fail whenever any issued component lacks drawings.

Permanent iteration loop for the drafting/drawing toolset: the gate enumerates
every component kind the design pipeline issues for RAJAT VILLA and asserts
that its drawing artefacts exist on disk.  New component kinds added to the
pipeline must be registered in :data:`EXPECT` — the gate then fails loudly the
first time a design output appears without its drawing twin, which is exactly
the class of gap the STRUDWIN eccentric-footing drawings exposed.

Exit codes: 0 = full coverage; 1 = missing artefacts (listed in the report);
2 = report could not be written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "design-projects" / "rajat-villa" / "output"
FDX = OUT / "FOOTING DESIGN" / "DXF"
FPDF = OUT / "FOOTING DESIGN" / "PDF"


def _glob(d: Path, pattern: str) -> list[Path]:
    return sorted(d.glob(pattern)) if d.is_dir() else []


EXPECT: dict[str, dict[str, list[str]]] = {
    "footings": {
        "layout": ["FOOTING_LAYOUT.dxf"],
        "bbs_csv": ["FOOTING_BBS.csv"],
        "bbs_dxf": ["FOOTING_BBS.dxf"],
        "a4_sheets_pdf": ["FG*_SHEET.pdf"],
        "a4_sheets_dxf": ["FG*_SHEET.dxf"],
    },
    "lift": {
        "dxf": ["../LIFT DESIGN/RAJAT_VILLA_LIFT.dxf"],
        "pdf": ["../LIFT DESIGN/RAJAT_VILLA_LIFT_DRAWINGS.pdf"],
    },
    "staircase": {
        "pdf": ["../STAIRCASE DESIGN/STAIR-*_DRAWINGS.pdf"],
        "csv": ["../STAIRCASE DESIGN/STAIR-*_SCHEDULE.csv"],
    },
    "sunshade": {
        "pdf": ["../SUNSHADE DESIGN/SH-*_DRAWINGS.pdf"],
        "csv": ["../SUNSHADE DESIGN/SH-*_SCHEDULE.csv"],
    },
    "lintel": {
        "pdf": ["../LINTEL DESIGN/L-*_DRAWINGS.pdf"],
        "csv": ["../LINTEL DESIGN/L-*_SCHEDULE.csv"],
    },
    "plinth_beam": {
        "pdf": ["../PLINTH BEAM DESIGN/PB-*_DRAWINGS.pdf"],
        "csv": ["../PLINTH BEAM DESIGN/PB-*_SCHEDULE.csv"],
    },
    "shear_wall": {
        "pdf": ["../SHEAR WALL DESIGN/SW-*_DRAWINGS.pdf"],
        "csv": ["../SHEAR WALL DESIGN/SW-*_SCHEDULE.csv"],
    },
    "straps": {
        "schedule": ["../FOOTING DESIGN/STRAP_BEAM_DESIGN.csv"],
    },
}


def _base_for(pattern: str) -> Path:
    if pattern.startswith("../"):
        return FDX.parent            # FOOTING DESIGN root resolves ../ into output/
    if pattern.endswith(".pdf"):
        return FPDF
    return FDX


def check() -> tuple[dict, list[str]]:
    report: dict[str, dict] = {}
    missing: list[str] = []
    for kind, artefacts in EXPECT.items():
        report[kind] = {}
        for label, patterns in artefacts.items():
            found: list[str] = []
            for pat in patterns:
                found.extend(str(p.relative_to(ROOT))
                             for p in _glob(_base_for(pat), pat))
            found = sorted(set(found))
            report[kind][label] = {"count": len(found), "files": found}
            if not found:
                missing.append(f"{kind}/{label}: no file matches "
                               + " | ".join(patterns))
    return report, missing


def main() -> int:
    report, missing = check()
    report["_summary"] = {
        "complete": not missing,
        "missing": missing,
        "kinds": sorted(k for k in report if not k.startswith("_")),
    }
    try:
        (ROOT / "design-projects" / "rajat-villa" / "output"
         / "DRAFTING-COVERAGE.json").parent.mkdir(parents=True, exist_ok=True)
        outp = (ROOT / "design-projects" / "rajat-villa" / "output"
                / "DRAFTING-COVERAGE.json")
        outp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        md = ["# Drafting coverage — issued components vs drawing artefacts", ""]
        md.append(f"Status: {'COMPLETE' if not missing else 'MISSING DRAUGHTS'}")
        md.append("")
        for kind in sorted(k for k in report if not k.startswith("_")):
            for label, info in report[kind].items():
                mark = "OK" if info["count"] else "MISSING"
                md.append(f"- {kind}/{label}: {mark} ({info['count']} files)")
        for m in missing:
            md.append(f"- ACTION: add drafting output for {m}")
        (ROOT / "design-projects" / "rajat-villa" / "output"
         / "DRAFTING-COVERAGE.md").write_text("\n".join(md) + "\n",
                                               encoding="utf-8")
    except OSError:
        return 2
    print(json.dumps(report["_summary"], indent=2))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
