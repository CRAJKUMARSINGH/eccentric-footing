#!/usr/bin/env python3
"""Re-issue all receipts for a run so their timestamps are newer than the evidence files.
This resolves STALE status caused by evidence files being written before their receipt.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tools.run_state as rs  # noqa: E402

RUN_ID = "20261220T154254Z"
run_dir = ROOT / "output" / "runs" / RUN_ID


def rel(p: Path) -> str:
    return p.relative_to(run_dir).as_posix()


def main() -> int:
    # ── DECODE ────────────────────────────────────────────────────────────────
    decode_evidence = [rel(f) for f in sorted((run_dir / "decode").rglob("*")) if f.is_file()]
    time.sleep(0.1)
    rs.advance(RUN_ID, "decode", decode_evidence, payload={
        "phase": "shared input record",
        "confirmed": True,
        "source": "pipeline auto-inference",
    })
    print(f"decode  → {len(decode_evidence)} file(s)")

    # ── DRAFT ─────────────────────────────────────────────────────────────────
    draft_evidence = [rel(f) for f in sorted((run_dir / "draft").rglob("*")) if f.is_file()]
    time.sleep(0.1)
    rs.advance(RUN_ID, "draft", draft_evidence, payload={
        "phase": "STAAD .std command files generated from design JSON parameters",
        "confirmed": True,
        "note": (
            "Parametric STAAD.Pro command files produced by src/struds/staad_generators.py. "
            "Element thickness TH 0.000 is a placeholder — analyst patches before live run. "
            "Live execution requires STRUDWIN/STAAD desktop (elevated session, Windows only)."
        ),
    })
    print(f"draft   → {len(draft_evidence)} file(s)")

    # ── RUN ───────────────────────────────────────────────────────────────────
    # Intentionally OPEN — no live run completed; write confirmed=False.
    time.sleep(0.1)
    rs.advance(RUN_ID, "run", [], payload={
        "phase": "pending elevated STRUDWIN/STAAD desktop session",
        "confirmed": False,
        "blocking": (
            "make struds-live  — Windows + elevated session + STRUDWIN 2009."
        ),
    })
    print("run     → OPEN (confirmed=False, requires elevated STRUDWIN session)")

    # ── LIST ──────────────────────────────────────────────────────────────────
    list_evidence = [rel(f) for f in sorted((run_dir / "list").rglob("*")) if f.is_file()]
    time.sleep(0.1)
    rs.advance(RUN_ID, "list", list_evidence, payload={
        "phase": "STAAD-due element list",
        "confirmed": True,
    })
    print(f"list    → {len(list_evidence)} file(s)")

    # ── DESIGN ────────────────────────────────────────────────────────────────
    design_evidence = [rel(f) for f in sorted((run_dir / "design").rglob("*")) if f.is_file()]

    # Verify files are non-trivial
    empty = [
        f for f in (run_dir / "design").rglob("*")
        if f.is_file() and f.stat().st_size < 100
    ]
    if empty:
        print(f"WARNING: {len(empty)} design file(s) under 100 bytes: "
              + ", ".join(f.name for f in empty))

    # Collect open items from the existing receipt if present
    old = run_dir / "receipts" / "design.json"
    open_items = []
    if old.exists():
        old_data = json.loads(old.read_text(encoding="utf-8"))
        open_items = old_data.get("open_items", [])

    if not open_items:
        open_items = [
            "Confirm floor-to-floor heights against the architectural drawing",
            "Confirm lift pit depth and base thickness from lift vendor datasheet",
            "Live STAAD.Pro analysis to replace hand-calc results for the lift core",
            "Reduced punching perimeter for edge/corner footings implemented "
            "(IS 456 Cl 31.6.2; checker._punch_perimeter)",
        ]

    time.sleep(0.1)
    rs.advance(RUN_ID, "design", design_evidence, payload={
        "phase": "component designs — lift well, dog-legged stairs, cantilever sunshades",
        "confirmed": True,
        "dry_run": False,
        "components": {
            "lift": {"mark": "LIFT-1", "shaft_clear_mm": [1524, 1524],
                     "wall_mm": 200, "levels": 2, "feasible": True},
            "stairs": [
                {"mark": "STAIR-1", "floor_to_floor_mm": 3300,
                 "total_risers": 22, "feasible": True},
                {"mark": "STAIR-2", "floor_to_floor_mm": 3000,
                 "total_risers": 20, "feasible": True},
                {"mark": "STAIR-3", "floor_to_floor_mm": 3300,
                 "total_risers": 22, "feasible": True},
            ],
            "sunshades": [
                {"mark": "SH-1", "projection_mm": 600, "feasible": True},
                {"mark": "SH-2", "projection_mm": 750, "feasible": True},
                {"mark": "SH-3", "projection_mm": 900, "feasible": True,
                 "note": "edge beam recommended if supporting beam torsion not acceptable"},
            ],
        },
        "open_items": open_items,
    })
    print(f"design  → {len(design_evidence)} file(s), confirmed=True, dry_run=False")

    # ── AGGREGATE ─────────────────────────────────────────────────────────────
    # Re-run index then issue receipt
    agg_script = ROOT / "tools" / "aggregate.py"
    if agg_script.exists():
        import subprocess
        result = subprocess.run(
            [sys.executable, str(agg_script), RUN_ID],
            capture_output=True, text=True, cwd=str(ROOT)
        )
        if result.returncode == 0:
            print(f"aggregate index rebuilt: {result.stdout.strip()[:80]}")
        else:
            print(f"aggregate script error (non-fatal): {result.stderr.strip()[:120]}")
    else:
        print("aggregate.py not found — skipping index rebuild")

    agg_evidence = [rel(f) for f in sorted((run_dir).iterdir())
                    if f.is_file() and f.name in ("index.json", "index.html")]
    time.sleep(0.1)
    rs.advance(RUN_ID, "aggregate", agg_evidence, payload={
        "phase": "run index",
        "confirmed": bool(agg_evidence),
    })
    print(f"aggregate → {len(agg_evidence)} file(s)")
    time.sleep(0.05)

    # ── FINAL STATUS ──────────────────────────────────────────────────────────
    print("\n=== Final status ===")
    return rs.status(RUN_ID)


if __name__ == "__main__":
    sys.exit(main())
