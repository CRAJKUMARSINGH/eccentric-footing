#!/usr/bin/env python3
"""Generate STAAD .std draft files for the three STAAD-due elements:
   lift core, staircases (3 variants), sunshades (3 projections).
Writes all files into output/runs/<run_id>/draft/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from struds.staad_generators import (  # noqa: E402
    generate_lift_core,
    generate_staircase,
    generate_sunshade,
)

RUN_ID = "20261220T154254Z"
RUN = ROOT / "output" / "runs" / RUN_ID
DRAFT = RUN / "draft"
DRAFT.mkdir(parents=True, exist_ok=True)


def _write(path: Path, staad_file) -> None:
    # StaadFile is a dataclass with a .text field (not .emit())
    text = staad_file.text if hasattr(staad_file, "text") else str(staad_file)
    path.write_text(text, encoding="utf-8")
    print(f"  wrote {path.name:30s}  {path.stat().st_size:6d} bytes")


def main() -> int:
    print("=== Generating STAAD draft files ===")

    # ── LIFT CORE ────────────────────────────────────────────────────────────
    # Clear shaft 1524 × 1524 mm, wall 200 mm → outer 1924 × 1924 mm
    # 2 storeys @ 3300 mm; seismic lateral base shear 25.4 kN (10 % of service P)
    lc = generate_lift_core(
        core_length=1.924, core_width=1.924, wall_thickness=0.200,
        storey_height=3.300, mesh_x=4, mesh_z=4, fck=25.0,
        floor_dead=0.0, floor_live=0.0, lateral=25.4,
    )
    _write(DRAFT / "LIFT_CORE.std", lc)

    # ── STAIRCASE ─────────────────────────────────────────────────────────────
    # Common: waist 150 mm, width 1200 mm, landings 1200 mm, fck 25, finish 0.6, LL 3.0
    stair_params = [
        # (mark,  floor_h,  steps/flight)
        ("STAIR-1", 3.300, 11),
        ("STAIR-2", 3.000, 10),
        ("STAIR-3", 3.300, 11),   # same geometry as STAIR-1, separate instance
    ]
    for mark, _fh, steps in stair_params:
        st = generate_staircase(
            waist=0.150, width=1.200,
            bottom_landing=1.200, top_landing=1.200,
            rise=0.150, tread=0.300, steps=steps,
            fck=25.0, finish_load=0.6, live_load=3.0,
        )
        _write(DRAFT / f"{mark}.std", st)

    # ── SUNSHADES ─────────────────────────────────────────────────────────────
    # Typical column spacing 3810 mm, column 230 mm, supporting beam 230 × 450 mm
    sunshade_params = [
        # (mark,  proj_m, band_m, thk_m)
        ("SUNSHADE-SH1", 0.600, 1.200, 0.125),
        ("SUNSHADE-SH2", 0.750, 1.500, 0.150),
        ("SUNSHADE-SH3", 0.900, 1.800, 0.175),
    ]
    for mark, proj, band, thk in sunshade_params:
        sh = generate_sunshade(
            band_length=band, projection=proj, thickness=thk,
            column_spacing=3.810, column_size=0.230,
            beam_width=0.230, beam_depth=0.450, stub_height=0.300,
            fck=25.0, finish_load=1.5,
        )
        _write(DRAFT / f"{mark}.std", sh)

    # ── manifest ──────────────────────────────────────────────────────────────
    files = sorted(DRAFT.glob("*.std"))
    manifest = {
        "run_id": RUN_ID,
        "stage": "draft",
        "files": [{"name": f.name, "bytes": f.stat().st_size} for f in files],
        "note": (
            "STAAD .std command files generated from design JSON parameters. "
            "Live run requires Windows + STRUDWIN/STAAD desktop (elevated session)."
        ),
    }
    (DRAFT / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nManifest: {len(files)} .std files in {DRAFT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
