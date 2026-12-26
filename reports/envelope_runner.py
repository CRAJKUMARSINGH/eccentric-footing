#!/usr/bin/env python3
"""Reusable Design Envelope runner (PEB + eccentric footing).

Shared by ``scripts/run_peb_footing_envelope.py`` (CLI) and
``peb.run --envelope`` (per-run output).  Runs the PEB screening engine
in dry-run mode, designs a representative eccentric pad footing from the
governing portal-estimate forces, and writes ``DESIGN_ENVELOPE.md``
(and ``.html`` on request).

The script strips illustrative metadata (_note/title/location) before
validation.  ``struds.api`` is resolved from the repo ``src/`` tree, not
the installed ``struds`` distribution.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from peb.checks import evaluate_holds  # noqa: E402
from peb.generator import build_summary  # noqa: E402
from peb.optimize import optimize  # noqa: E402
from reports.envelope import write_envelope  # noqa: E402


def clean_input(data: dict) -> dict:
    """Drop illustrative metadata keys before schema validation."""
    return {k: v for k, v in data.items() if k not in ("_note", "title", "location")}


def load_peb_input(path):
    """Load a PEB input JSON/CSV into a validated ``PebInput``."""
    from peb.schema import load_file, validate
    path = Path(path)
    if path.suffix.lower() == ".json":
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return validate(clean_input(data))
    return load_file(str(path))


def design_footings(p, hold_register: dict) -> list:
    """Design representative pad footings from governing PEB forces.

    Returns a list of dicts compatible with ``reports.envelope.build_envelope``.
    In dry-run mode the forces come from the portal estimate; edge/corner
    positions are not differentiated because per-node reactions require STAAD.
    """
    from struds.api import (
        ColumnStub,
        Constraints,
        DesignRequest,
        Loads,
        Material,
        Soil,
        design,
    )
    from struds.errors import CodeViolation

    forces = hold_register.get("governing_forces") or {}
    N = float(forces.get("max_compression_kN") or forces.get("col_axial_kN") or 0.0)
    M = float(forces.get("col_moment_kNm") or 0.0)

    fn = getattr(p, "foundation", None)
    if fn is not None and getattr(fn, "sbc_kpa", None):
        sbc = float(fn.sbc_kpa)
    else:
        sbc = 250.0

    founding_m = getattr(fn, "founding_depth_m", None) if fn else None
    max_depth = float(founding_m * 1000.0) if founding_m else 1500.0

    col = ColumnStub(bx=450.0, by=450.0, cover_mm=50.0)
    soil = Soil(sbc_kpa=sbc, gamma_soil=18.0)
    mat = Material(fck=25.0, fy=415.0)
    con = Constraints(
        position="interior",
        outer_overhang_mm=50.0,
        max_depth_mm=max_depth,
        max_plan_mm=6000.0,
        max_iterations=200,
    )
    req = DesignRequest(
        column=col,
        loads=Loads(N=N, Mx=0.0, My=M),
        soil=soil,
        material=mat,
        constraints=con,
    )

    try:
        res = design(req)
        return [{
            "name": "P1",
            "L": res.L,
            "B": res.B,
            "D": res.D,
            "pressure": {
                "q_max_kpa": res.pressure.q_max_kpa,
                "status": res.pressure.status.name,
            },
            "single_pad_ok": res.single_pad_ok,
            "strap_recommended": res.strap_recommended,
        }]
    except CodeViolation as exc:
        last = getattr(exc, "result", None) or {}
        geom = last.get("geometry", {}) if isinstance(last, dict) else {}
        checks = last.get("checks", {}) if isinstance(last, dict) else {}
        return [{
            "name": "P1",
            "L": geom.get("length_mm", 0.0),
            "B": geom.get("width_mm", 0.0),
            "D": geom.get("depth_mm", 0.0),
            "pressure": {
                "q_max_kpa": checks.get("qmax_kpa", 0.0),
                "status": last.get("loads", {}).get("mode", "strap_required"),
            },
            "single_pad_ok": False,
            "strap_recommended": True,
        }]


def build_envelope(p, out_dir, *, project_name=None, html=False,
                   design_footings_flag=True, run_optimize=True) -> dict:
    """Emit DESIGN_ENVELOPE.md (+ .html) for a validated ``PebInput``.

    Returns ``{"md": Path, "html": Path|None}``.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = build_summary(p)
    hold_register = evaluate_holds(p, None)

    optimize_best = None
    if run_optimize:
        try:
            res = optimize(p)
            optimize_best = res.get("best")
        except Exception as exc:
            print(f"WARNING: optimizer failed ({exc}); using input sections", file=sys.stderr)

    footings = design_footings(p, hold_register) if design_footings_flag else []

    project_name = project_name or getattr(p, "name", "Untitled")
    md_path = out_dir / "DESIGN_ENVELOPE.md"
    write_envelope(
        p,
        hold_register,
        footings,
        md_path,
        project_name=project_name,
        summary=summary,
        optimize_best=optimize_best,
    )
    result = {"md": md_path, "html": None}
    if html:
        try:
            from reports.envelope_html import write_envelope_html
            html_path = out_dir / "DESIGN_ENVELOPE.html"
            write_envelope_html(md_path, html_path)
            result["html"] = html_path
        except ImportError:
            print("WARNING: reports.envelope_html not available; markdown only",
                  file=sys.stderr)
        except Exception as exc:
            print(f"WARNING: HTML envelope failed ({exc})", file=sys.stderr)
    return result


def run_for_file(input_path, out_dir, *, project_name=None, html=False,
                 design_footings_flag=True, run_optimize=True) -> dict:
    """Load ``input_path`` (JSON/CSV), validate, and emit the envelope."""
    p = load_peb_input(input_path)
    return build_envelope(
        p, out_dir,
        project_name=project_name, html=html,
        design_footings_flag=design_footings_flag,
        run_optimize=run_optimize,
    )
