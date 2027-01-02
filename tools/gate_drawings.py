"""Gate: every sheet resolves, stays inside its canvas and renders its text.

Three fixture inputs cover the small, wide-with-crane and boundary-column
paths.  Any point outside the viewBox, any literal newline in a <text>, any
sheet without the screening notice, or any unresolvable slug fails the gate.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Repo-root shim so `tools.gate_drawings` resolves `peb` when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from peb.drawing_catalog import CATALOG, resolve_selection
from peb.drawings import _svg_view_box
from peb.schema import validate
from peb.svgprobe import all_points, all_text

FIXTURES = {
    "small": {"name": "gate_small", "span": 15, "n_bays": 3, "eave_height": 6,
              "crane": {"capacity_kn": 10}},
    "wide_crane": {"name": "gate_wide", "span": 40, "n_bays": 10, "eave_height": 12,
                   "position": "edge_x", "crane": {"capacity_kn": 100,
                                                   "bracket_height": 7}},
    "boundary_long": {"name": "gate_boundary", "span": 30, "n_bays": 14,
                      "eave_height": 9, "position": "corner",
                      "crane": {"capacity_kn": 50, "bracket_height": 5}},
}

TOL = 1.5


def check_input(label: str, payload: dict) -> list[str]:
    fails: list[str] = []
    p = validate(payload)
    chosen, _skipped, unknown = resolve_selection(p, "all")
    if unknown:
        fails.append(f"{label}: unknown slugs {unknown}")
    for entry in chosen:
        try:
            svg = entry.fn([]) if entry.needs_records else entry.fn(p)
        except Exception as exc:                      # noqa: BLE001 - gate reports all
            fails.append(f"{label}/{entry.slug}: raised {type(exc).__name__}: {exc}")
            continue
        try:
            w, h = _svg_view_box(svg)
        except ValueError as exc:
            fails.append(f"{label}/{entry.slug}: {exc}")
            continue
        for x, y in all_points(svg):
            if not (-TOL <= x <= w + TOL and -TOL <= y <= h + TOL):
                fails.append(f"{label}/{entry.slug}: point {x:.1f},{y:.1f} outside {w:.0f}x{h:.0f}")
                break
        texts = all_text(svg)
        if any("\n" in t for t in texts):
            fails.append(f"{label}/{entry.slug}: literal newline in <text> (unrendered)")
        if not any("SCREENING ONLY" in t for t in texts):
            fails.append(f"{label}/{entry.slug}: screening notice missing from title block")
        if any(len(t) > 140 for t in texts):
            fails.append(f"{label}/{entry.slug}: text over 140 chars will overrun the sheet")
    return fails


def main() -> int:
    fails: list[str] = []
    for label, payload in FIXTURES.items():
        fails += check_input(label, payload)
    if not fails:
        print(f"gate_drawings: OK — {len(CATALOG)} catalogue entries across "
              f"{len(FIXTURES)} fixtures")
        return 0
    for row in fails:
        print(f"FAIL {row}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
