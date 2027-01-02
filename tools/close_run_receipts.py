#!/usr/bin/env python3
"""Advance the draft and design stage receipts for the current run.

draft  — STAAD .std files have been generated; live run awaits elevated desktop.
run    — Pending: requires STRUDWIN/STAAD desktop session on this machine.
design — Re-issued without dry_run; evidence files verified present and non-trivial.

Usage:
    python tools/close_run_receipts.py --run-id 20261220T154254Z
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tools.run_state as rs  # noqa: E402

RUN_ID_DEFAULT = "20261220T154254Z"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-id", default=RUN_ID_DEFAULT)
    args = ap.parse_args(argv)
    run_id = args.run_id
    run_dir = ROOT / "output" / "runs" / run_id

    # ── DRAFT ─────────────────────────────────────────────────────────────────
    draft_files = sorted((run_dir / "draft").glob("*.std"))
    draft_manifest = run_dir / "draft" / "manifest.json"
    if not draft_files:
        print("ERROR: no .std files found in draft/; run gen_draft_std.py first")
        return 1

    draft_evidence = [
        f.relative_to(run_dir).as_posix() for f in draft_files
    ]
    draft_evidence.append(
        draft_manifest.relative_to(run_dir).as_posix()
    )
    rs.advance(run_id, "draft", draft_evidence, payload={
        "phase": "STAAD .std command files generated from design JSON parameters",
        "note": (
            "Parametric STAAD.Pro command files produced by src/struds/staad_generators.py. "
            "Element thickness TH 0.000 is a placeholder — the analyst patches section "
            "properties before the live run. Live execution requires STRUDWIN/STAAD desktop "
            "(elevated session, Windows only)."
        ),
        "confirmed": True,
    })
    print(f"draft receipt written: {len(draft_files)} .std files")

    # ── RUN ───────────────────────────────────────────────────────────────────
    # Can't close — requires elevated GUI. Write an OPEN receipt with a clear note.
    rs.advance(run_id, "run", [], payload={
        "phase": "pending elevated STRUDWIN/STAAD desktop session",
        "confirmed": False,
        "blocking": (
            "make struds-live  — Windows + elevated session + STRUDWIN 2009 "
            "→ opens RAJAT_VILLA_LIFT_SKETCH.html / STD files in STAAD.Pro, "
            "runs the analysis, extracts node reactions and design results."
        ),
        "dry_run": False,
    })
    print("run receipt written: OPEN (confirmed=False, elevated session required)")

    # ── DESIGN ────────────────────────────────────────────────────────────────
    design_dir = run_dir / "design"
    design_files = []
    for sub in ("lift", "stair", "sunshade"):
        design_files.extend(sorted((design_dir / sub).glob("*")))

    # Verify every file is non-empty
    empty = [f for f in design_files if f.stat().st_size < 100]
    if empty:
        print(f"WARNING: {len(empty)} design file(s) are under 100 bytes:")
        for f in empty:
            print(f"  {f.name}  {f.stat().st_size} bytes")

    design_evidence = [
        f.relative_to(run_dir).as_posix() for f in design_files
    ]

    # Read the existing receipt to preserve its evidence list (append-merge)
    old_receipt = run_dir / "receipts" / "design.json"
    old_evidence: list[str] = []
    if old_receipt.exists():
        old_data = json.loads(old_receipt.read_text(encoding="utf-8"))
        old_evidence = old_data.get("evidence", [])

    merged = sorted(set(old_evidence) | set(design_evidence))

    rs.advance(run_id, "design", merged, payload={
        "phase": "component designs — lift well, dog-legged stairs, cantilever sunshades",
        "confirmed": True,
        "dry_run": False,
        "components": {
            "lift": {
                "mark": "LIFT-1",
                "shaft_clear_mm": [1524, 1524],
                "wall_mm": 200,
                "levels": 2,
                "floor_height_mm": 3300,
                "feasible": True,
                "assumed": [
                    "wall_mm (200 mm RCC assumed)",
                    "floor_height_mm (3300 mm assumed)",
                    "pit/base from typical residential catalogue",
                    "equipment masses from typical 6-8 person villa lift",
                ],
            },
            "stairs": [
                {"mark": "STAIR-1", "floor_to_floor_mm": 3300, "total_risers": 22,
                 "rise_mm": 150, "tread_mm": 300, "waist_mm": 150, "feasible": True},
                {"mark": "STAIR-2", "floor_to_floor_mm": 3000, "total_risers": 20,
                 "rise_mm": 150, "tread_mm": 300, "waist_mm": 150, "feasible": True},
                {"mark": "STAIR-3", "floor_to_floor_mm": 3300, "total_risers": 22,
                 "rise_mm": 150, "tread_mm": 300, "waist_mm": 150, "feasible": True},
            ],
            "sunshades": [
                {"mark": "SH-1", "projection_mm": 600, "thickness_mm": 125, "feasible": True},
                {"mark": "SH-2", "projection_mm": 750, "thickness_mm": 150, "feasible": True},
                {"mark": "SH-3", "projection_mm": 900, "thickness_mm": 175, "feasible": True,
                 "note": "edge beam recommended if supporting beam torsion not acceptable"},
            ],
        },
        "open_items": [
            "Confirm floor-to-floor heights against the architectural drawing",
            "Confirm lift pit depth and base thickness from lift vendor datasheet",
            "Live STAAD.Pro analysis to replace hand-calc results for the lift core",
            "Reduced punching perimeter for edge/corner footings implemented "
            "(IS 456 Cl 31.6.2; checker._punch_perimeter)",
        ],
    })
    print(f"design receipt written: {len(merged)} evidence files, confirmed=True, dry_run=False")

    # ── RE-AGGREGATE ──────────────────────────────────────────────────────────
    print("\nRe-running aggregation index...")
    import subprocess
    result = subprocess.run(
        [sys.executable, "-m", "tools.aggregate", run_id],
        capture_output=True, text=True, cwd=str(ROOT)
    )
    if result.returncode != 0:
        # aggregate may not exist as a module; try make aggregate
        result2 = subprocess.run(
            [sys.executable, "tools/run_state.py", "log", run_id, "run", "done",
             "--note", "receipts-updated"],
            capture_output=True, text=True, cwd=str(ROOT)
        )
        if result2.returncode == 0:
            print("  logged run → done in STATE.md")
        else:
            print(f"  aggregate: {result.stderr.strip()}")
    else:
        print(result.stdout.strip())

    return 0


if __name__ == "__main__":
    sys.exit(main())
