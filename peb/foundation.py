# -*- coding: utf-8 -*-
"""PEB support reactions to eccentric footing design requests and results.

Hard-wires the PEB pipeline to the public ``struds.api`` footing surface
without duplicating pressure / growth logic.

Data sources (in order of preference)
-------------------------------------
1. STAAD ``04_staad_results/*.anl`` support reactions (envelope per node).
2. Portal estimate from ``peb.checks._portal_estimate_forces`` (dry-run, no ANL).

Coordinate convention
---------------------
STAAD plane frame: FY vertical.  Support reactions that push down on the
footing are taken as compression ``N > 0``.  Moments about Z (``mz``) map to
``Mx`` in the footing API (bending about X produces eccentricity along Y).
Horizontal FX is recorded on the request loads and drives the pad sliding
check (base friction ``mu * V`` plus any passive resistance; see
``peb.checks.sliding_fos``).  The pedestal is not in the steel PEB model, so
a square RC stub is derived from the column section depth (clamped) so
punching and development have a finite column footprint.

Screening only: results from the estimate path are never construction-ready;
the PEB hold system keeps the soil/foundation hold open unless the input
carries geotechnical data and sign-off.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Sequence

from .aggregate import parse_reactions
from .generator import build_summary
from .schema import SECTION_GEOMETRY, SECTIONS, PebInput

# Public typed footing surface (single source of truth: struds.api).
try:
    from struds.api import (
        ColumnStub,
        Constraints,
        DesignRequest,
        DesignResult,
        Loads,
        Material,
        Soil,
        design as footing_design,
    )
    from struds.errors import CodeViolation
    _HAS_API = True
except ImportError:  # pragma: no cover - canonical layer always provides it
    _HAS_API = False
    DesignResult = Any  # type: ignore[assignment]
    CodeViolation = Exception  # type: ignore[assignment]


@dataclass(frozen=True, slots=True)
class SupportLoad:
    """One support's design envelope for footing sizing."""

    node: int | str
    N_kN: float          # compression positive
    Mx_kNm: float = 0.0  # moment about X
    My_kNm: float = 0.0  # moment about Y
    Hx_kN: float = 0.0   # horizontal (drives sliding check; see peb.checks)
    source: str = "unknown"


def _column_stub_mm(p: PebInput) -> tuple[float, float]:
    """RC pedestal plan size (mm) from the PEB column section depth."""
    _ax, _iz, d_m = SECTIONS[p.column]
    d_mm = d_m * 1000.0
    bf, _tf, _tw, _st = SECTION_GEOMETRY.get(
        p.column, (200.0, 14.0, 8.0, "approximate"))
    # Square-ish pedestal at least flange / depth, clamped to practical RC sizes.
    side = max(d_mm, bf, 300.0)
    side = min(max(side, 300.0), 800.0)
    return round(side, 0), round(side, 0)


def _soil_from_peb(p: PebInput, *, default_sbc: float = 250.0) -> Soil:
    fn = p.foundation
    sbc = float(fn.sbc_kpa) if fn.sbc_kpa is not None else default_sbc
    gamma = float(fn.soil_unit_weight or 18.0)
    # Founding depth stays with the PEB input (auto-filled to 0.75 m by the
    # schema loader); the footing engine applies its project default itself.
    return Soil(sbc_kpa=sbc, gamma_soil=gamma)


def _material_from_peb(p: PebInput) -> Material:
    fn = p.foundation
    return Material(
        fck=float(fn.fck_mpa or 25.0),
        fy=float(fn.fy_mpa or 415.0),
    )


def envelope_reactions_from_anl(text: str) -> list[SupportLoad]:
    """Per-node max-compression / max-|moment| envelope from STAAD reactions.

    Downward reactions (negative FY reported by STAAD for the support) are
    compression under the pad; upward reactions enter the uplift envelope only,
    which the pad designer does not size for.
    """
    rows = parse_reactions(text)
    if not rows:
        return []
    by_node: dict[int, list[dict]] = {}
    for r in rows:
        by_node.setdefault(int(r["node"]), []).append(r)
    out: list[SupportLoad] = []
    for node, cases in sorted(by_node.items()):
        comps = [max(-float(c.get("fy") or 0.0), 0.0) for c in cases]
        n_max = max(comps) if comps else 0.0
        mz_abs = max((abs(float(c.get("mz") or 0.0)) for c in cases), default=0.0)
        fx_abs = max((abs(float(c.get("fx") or 0.0)) for c in cases), default=0.0)
        out.append(SupportLoad(
            node=node,
            N_kN=round(n_max, 3),
            Mx_kNm=round(mz_abs, 3),  # plane-frame Mz maps to footing Mx
            My_kNm=0.0,
            Hx_kN=round(fx_abs, 3),
            source="staad-anl",
        ))
    return out


def load_reactions_from_outdir(out_dir: str) -> list[SupportLoad]:
    """Parse the first .ANL / .OUT under ``04_staad_results``; empty if none."""
    res = os.path.join(out_dir, "04_staad_results")
    if not os.path.isdir(res):
        return []
    files = sorted(
        f for f in os.listdir(res)
        if f.lower().endswith((".anl", ".out", ".txt"))
    )
    if not files:
        return []
    path = os.path.join(res, files[0])
    with open(path, encoding="cp1252", errors="replace") as f:
        text = f.read()
    return envelope_reactions_from_anl(text)


def estimate_support_loads(p: PebInput) -> list[SupportLoad]:
    """Dry-run fallback: two pinned bases share the portal estimate.

    Uses ``_portal_estimate_forces`` so the numbers match the hold system when
    STAAD is absent.  Not for construction.
    """
    from .checks import _portal_estimate_forces
    fr = _portal_estimate_forces(p)
    n = float(fr["col_axial_kN"])
    m = float(fr["col_moment_kNm"])
    h = float(fr["col_shear_kN"])
    return [
        SupportLoad(node=1, N_kN=n, Mx_kNm=m, My_kNm=0.0, Hx_kN=h,
                    source=fr["source"]),
        SupportLoad(node=5, N_kN=n, Mx_kNm=m, My_kNm=0.0, Hx_kN=h,
                    source=fr["source"]),
    ]


def collect_support_loads(p: PebInput, out_dir: str | None = None) -> list[SupportLoad]:
    """STAAD envelope when available, portal estimate otherwise."""
    if out_dir:
        loads = load_reactions_from_outdir(out_dir)
        if loads:
            return loads
    return estimate_support_loads(p)


def to_design_requests(
    p: PebInput,
    support_loads: Sequence[SupportLoad],
    *,
    position: str | None = None,
    outer_overhang_mm: float = 50.0,
) -> list[DesignRequest]:
    """Map each compressive support load to a ``struds.api`` DesignRequest."""
    if not _HAS_API:
        raise ImportError("struds.api is required; land the typed public API first")
    pos = position or p.position
    bx, by = _column_stub_mm(p)
    soil = _soil_from_peb(p)
    mat = _material_from_peb(p)
    col = ColumnStub(bx=bx, by=by, cover_mm=50.0)
    cons = Constraints(position=pos, outer_overhang_mm=outer_overhang_mm)
    reqs: list[DesignRequest] = []
    for sl in support_loads:
        if sl.N_kN <= 0:
            # Pure uplift: no pad compression design; the caller flags it.
            continue
        reqs.append(DesignRequest(
            column=col,
            loads=Loads(N=sl.N_kN, Mx=sl.Mx_kNm, My=sl.My_kNm, Hx=sl.Hx_kN),
            soil=soil,
            material=mat,
            constraints=cons,
        ))
    return reqs


def design_footings_for_peb(
    p: PebInput,
    out_dir: str | None = None,
    *,
    iterate: bool = True,
    position: str | None = None,
) -> dict:
    """Full bridge: collect loads, map requests, design each pad.

    Returns a dict with ``support_loads``, ``n_requests``, ``results``,
    ``errors``, ``source`` and the PEB ``summary``.  Pads the growth engine
    cannot close inside the project limits come back under ``errors`` as
    ``CodeViolation`` rows, never as silent passes.
    """
    if not _HAS_API:
        raise ImportError("struds.api is required; land the typed public API first")
    loads = collect_support_loads(p, out_dir)
    source = loads[0].source if loads else "none"
    reqs = to_design_requests(p, loads, position=position)
    results: list[DesignResult] = []
    errors: list[dict] = []
    designed = [s for s in loads if s.N_kN > 0]
    for sl, req in zip(designed, reqs):
        try:
            results.append(footing_design(req, iterate=iterate))
        except CodeViolation as exc:
            errors.append({
                "node": sl.node,
                "error": str(exc),
                "clause": getattr(exc, "clause", ""),
            })
    return {
        "support_loads": loads,
        "n_requests": len(reqs),
        "results": results,
        "errors": errors,
        "source": source,
        "summary": build_summary(p),
    }


def reactions_for_envelope(bridge_out: dict) -> list[dict]:
    """Shape support loads for the reports.envelope reaction table."""
    rows = []
    for sl in bridge_out.get("support_loads") or []:
        rows.append({
            "node": sl.node,
            "N": sl.N_kN,
            "Mx": sl.Mx_kNm,
            "My": sl.My_kNm,
        })
    return rows
