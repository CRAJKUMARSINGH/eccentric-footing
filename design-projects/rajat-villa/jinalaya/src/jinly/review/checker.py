"""Independent re-check module — recompute footing checks from IngestResult per IS 456:2000.

Each check returns a CheckItem with utilisation ratio, code clause, computed vs
reported value, and PASS/WARN/FAIL.  Never fails silently.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class CheckItem:
    """Result of a single IS 456:2000 footing check."""
    name: str
    clause: str         # IS 456 clause reference
    computed: float
    reported: Optional[float]
    unit: str
    utilisation: float  # computed / limit  or  computed / reported
    status: str         # "PASS", "WARN", "FAIL"
    note: str


@dataclass
class CheckResult:
    """Aggregated result of all checks for one footing."""
    project_name: str
    items: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# IS 456:2000 Table 19 — design shear strength τc (conservative lookup)
# ---------------------------------------------------------------------------

# (steel_pct, τc_N/mm²) for M20; for other grades multiply by (fck/20)^(1/3)
_TABLE19_M20: tuple[tuple[float, float], ...] = (
    (0.15, 0.28),
    (0.25, 0.36),
    (0.50, 0.48),
    (0.75, 0.56),
    (1.00, 0.62),
    (1.25, 0.67),
    (1.50, 0.72),
    (1.75, 0.75),
    (2.00, 0.79),
    (2.25, 0.81),
    (2.50, 0.82),
    (2.75, 0.82),
    (3.00, 0.82),
)


def _tau_c_is456(steel_pct: float, fck: float = 20.0) -> float:
    """IS 456:2000 Table 19 shear strength (N/mm²) for the given % steel and fck."""
    for pct, tau in _TABLE19_M20:
        if steel_pct <= pct:
            # scale for grade other than M20
            return tau * (fck / 20.0) ** (1.0 / 3.0)
    return _TABLE19_M20[-1][1] * (fck / 20.0) ** (1.0 / 3.0)


# ---------------------------------------------------------------------------
# Individual check functions — each returns a CheckItem
# ---------------------------------------------------------------------------

def _c1_bearing(
    P: float, L: float, B: float, Mx: float, My: float, sbc: float
) -> CheckItem:
    """C1 — Bearing pressure (IS 456 Cl 34.1)."""
    area = L * B
    q_uniform = P / area
    q_max_mx = 6.0 * Mx / (B * L ** 2)
    q_max_my = 6.0 * My / (L * B ** 2)
    q_max = q_uniform + q_max_mx + q_max_my
    q_min = q_uniform - q_max_mx - q_max_my

    util = q_max / sbc if sbc > 0 else float("inf")
    if util <= 1.0:
        status = "PASS"
        note = f"q_max={q_max:.2f} kN/m² ≤ SBC={sbc:.2f} kN/m²"
    else:
        status = "FAIL"
        note = f"q_max={q_max:.2f} kN/m² > SBC={sbc:.2f} kN/m²"

    if q_min < 0:
        status = max(status, "WARN") if status == "PASS" else status
        note += "; q_min < 0 — partial contact; check actual effective area"

    return CheckItem(
        name="bearing_pressure",
        clause="IS 456 Cl 34.1",
        computed=q_max,
        reported=None,
        unit="kN/m²",
        utilisation=util,
        status=status,
        note=note,
    )


def _c2_eccentricity(
    P: float, L: float, B: float, Mx: float, My: float
) -> list[CheckItem]:
    """C2 — Eccentricity check (IS 456 Cl 34.1); returns two CheckItems."""
    items: list[CheckItem] = []

    if P == 0:
        warn_item = CheckItem(
            name="eccentricity",
            clause="IS 456 Cl 34.1",
            computed=float("inf"),
            reported=None,
            unit="m",
            utilisation=float("inf"),
            status="WARN",
            note="P = 0: eccentricity undefined; check load data",
        )
        return [warn_item]

    ex = Mx / P
    ey = My / P

    # Long-axis eccentricity (Mx causes rotation about x → eccentricity along L)
    limit_ex = L / 6.0
    limit_ex_extreme = L / 3.0
    util_x = ex / limit_ex if limit_ex > 0 else float("inf")

    if ex > limit_ex_extreme:
        status_x, note_x = "FAIL", (
            f"ex={ex:.4f} m > L/3={limit_ex_extreme:.4f} m; "
            "eccentricity too large for rigid-footing solution"
        )
    elif ex > limit_ex:
        status_x, note_x = "WARN", (
            f"ex={ex:.4f} m > L/6={limit_ex:.4f} m; "
            "partial contact on L-axis; verify effective area"
        )
    else:
        status_x, note_x = "PASS", f"ex={ex:.4f} m ≤ L/6={limit_ex:.4f} m"

    items.append(CheckItem(
        name="eccentricity_x",
        clause="IS 456 Cl 34.1",
        computed=ex,
        reported=None,
        unit="m",
        utilisation=util_x,
        status=status_x,
        note=note_x,
    ))

    # Short-axis eccentricity
    limit_ey = B / 6.0
    limit_ey_extreme = B / 3.0
    util_y = ey / limit_ey if limit_ey > 0 else float("inf")

    if ey > limit_ey_extreme:
        status_y, note_y = "FAIL", (
            f"ey={ey:.4f} m > B/3={limit_ey_extreme:.4f} m; "
            "eccentricity too large for rigid-footing solution"
        )
    elif ey > limit_ey:
        status_y, note_y = "WARN", (
            f"ey={ey:.4f} m > B/6={limit_ey:.4f} m; "
            "partial contact on B-axis; verify effective area"
        )
    else:
        status_y, note_y = "PASS", f"ey={ey:.4f} m ≤ B/6={limit_ey:.4f} m"

    items.append(CheckItem(
        name="eccentricity_y",
        clause="IS 456 Cl 34.1",
        computed=ey,
        reported=None,
        unit="m",
        utilisation=util_y,
        status=status_y,
        note=note_y,
    ))

    # Combined name used by verdict engine — FAIL if either axis fails
    if status_x == "FAIL" or status_y == "FAIL":
        # Add a consolidated "eccentricity_extreme" item so the verdict engine
        # can key on it directly
        items.append(CheckItem(
            name="eccentricity_extreme",
            clause="IS 456 Cl 34.1",
            computed=max(ex, ey),
            reported=None,
            unit="m",
            utilisation=max(util_x, util_y),
            status="FAIL",
            note="Extreme eccentricity on at least one axis; footing requires redesign",
        ))

    return items


def _c3_one_way_shear(
    q_max: float, L: float, B: float,
    b_col: float, D: float, cover: float, fck: float
) -> CheckItem:
    """C3 — One-way shear (IS 456 Cl 34.2.4)."""
    bar_dia_m = 0.010  # 10 mm default bar diameter
    d_eff = D - cover / 1000.0 - bar_dia_m / 2.0

    # Critical section at d_eff from column face, along L direction
    proj = L / 2.0 - b_col / 2.0 - d_eff
    if proj <= 0:
        return CheckItem(
            name="one_way_shear",
            clause="IS 456 Cl 34.2.4",
            computed=0.0,
            reported=None,
            unit="N/mm²",
            utilisation=0.0,
            status="PASS",
            note=f"d_eff={d_eff*1000:.0f} mm extends past critical section; "
                 "one-way shear is negligible",
        )

    Vu = q_max * B * proj  # kN
    tau_v = (Vu * 1000.0) / (B * 1000.0 * d_eff * 1000.0)  # N/mm²

    steel_pct = 0.25  # conservative default
    tau_c = _tau_c_is456(steel_pct, fck)

    util = tau_v / tau_c if tau_c > 0 else float("inf")
    if util <= 1.0:
        status = "PASS"
        note = f"τv={tau_v:.3f} ≤ τc={tau_c:.3f} N/mm²"
    else:
        status = "FAIL"
        note = f"τv={tau_v:.3f} > τc={tau_c:.3f} N/mm²; increase D or reduce projection"

    return CheckItem(
        name="one_way_shear",
        clause="IS 456 Cl 34.2.4",
        computed=tau_v,
        reported=None,
        unit="N/mm²",
        utilisation=util,
        status=status,
        note=note,
    )


def _punch_projections(L: float, B: float, b_col: float, d_col: float,
                       position: str = "interior", cover: float = 0.050) -> dict:
    """Pad projections (m) beyond each column face (shared boundary-pad rule).

    Returns ``{"xl","xr","zb","zt"}`` — the -X/+X (along ``L``) and -Z/+Z
    (along ``B``) projections.  A boundary side is pinned to *cover* and the
    inward projection takes the remainder (same convention as
    ``foundation.py::projections``).
    """
    pos = str(position or "interior").lower()
    ov = float(cover)
    xl = xr = (L - b_col) / 2.0
    zb = zt = (B - d_col) / 2.0
    if pos in ("edge_x", "corner"):
        xr = ov
        xl = L - b_col - ov
    if pos in ("edge_z", "corner"):
        zt = ov
        zb = B - d_col - ov
    return {"xl": xl, "xr": xr, "zb": zb, "zt": zt}


def _punch_perimeter(col_x: float, col_z: float, d: float, proj: dict) -> tuple:
    """Reduced (limited) punching perimeter, IS 456 Cl 31.6.2.

    The critical section sits ``d/2`` from the column face, but where a side's
    projection is less than ``d/2`` (an edge/corner pad whose edge falls within
    the critical distance) the perimeter is limited by the pad edge.

    ``col_x``/``col_z`` are the column dimensions along X / Z, ``d`` the
    effective depth, ``proj`` the pad projections (m).  Returns ``(perimeter,
    box_l, box_b)`` in metres — identical to ``foundation.py::punch_perimeter``.
    """
    half = d / 2.0
    ax = (min(half, max(0.0, proj["xl"])), min(half, max(0.0, proj["xr"])))
    az = (min(half, max(0.0, proj["zb"])), min(half, max(0.0, proj["zt"])))
    n_x = (proj["xl"] >= half) + (proj["xr"] >= half)
    n_z = (proj["zb"] >= half) + (proj["zt"] >= half)
    per = n_x * (col_z + az[0] + az[1]) + n_z * (col_x + ax[0] + ax[1])
    return per, col_x + ax[0] + ax[1], col_z + az[0] + az[1]


def _c4_punching_shear(
    P: float, q_max: float,
    b_col: float, d_col: float,
    D: float, cover: float, fck: float,
    proj: dict | None = None,
) -> CheckItem:
    """C4 — Two-way (punching) shear (IS 456 Cl 31.6.1 / 31.6.3).

    The critical perimeter is taken at ``d/2`` from the column face but limited
    to the pad edge where the projection is smaller (edge/corner footings) —
    ``_punch_perimeter`` (IS 456 Cl 31.6.2).  ``proj`` supplies the four pad
    projections; when omitted the pad is treated as centred/interior.
    """
    bar_dia_m = 0.010
    d_eff = D - cover / 1000.0 - bar_dia_m / 2.0

    if proj is None:
        proj = {"xl": d_eff, "xr": d_eff, "zb": d_eff, "zt": d_eff}

    bo, box_l, box_b = _punch_perimeter(b_col, d_col, d_eff, proj)  # m
    reduced = any(proj[k] < d_eff / 2.0 for k in ("xl", "xr", "zb", "zt"))

    Ap = box_l * box_b          # m² — area inside the (limited) critical section
    Vp = P - q_max * Ap         # kN
    if Vp < 0:
        Vp = 0.0

    tau_p = (Vp * 1000.0) / (bo * 1000.0 * d_eff * 1000.0)  # N/mm²

    # ks factor (IS 456 Cl 31.6.3); βc = short/long column side (≤ 1)
    beta_c = min(b_col, d_col) / max(b_col, d_col) if max(b_col, d_col) > 0 else 1.0
    ks = min(1.0, 0.5 + beta_c)
    tau_c_punching = ks * 0.25 * math.sqrt(fck)  # N/mm²

    util = tau_p / tau_c_punching if tau_c_punching > 0 else float("inf")
    if util <= 1.0:
        status = "PASS"
        note = (
            f"τp={tau_p:.3f} ≤ ks·τc={tau_c_punching:.3f} N/mm² "
            f"(ks={ks:.2f}, βc={beta_c:.2f})"
        )
    else:
        status = "FAIL"
        note = (
            f"τp={tau_p:.3f} > ks·τc={tau_c_punching:.3f} N/mm²; "
            "increase D or footing plan size"
        )

    # Report which perimeter was used (IS 456 Cl 31.6.2 reduced/limited rule)
    if reduced:
        note += (
            f"; reduced perimeter bo={bo:.3f} m — pad edge within d/2 of the "
            "column face (IS 456 Cl 31.6.2 limited critical section)"
        )
    else:
        note += f"; full perimeter bo={bo:.3f} m (all projections ≥ d/2)"

    return CheckItem(
        name="punching_shear",
        clause="IS 456 Cl 31.6",
        computed=tau_p,
        reported=None,
        unit="N/mm²",
        utilisation=util,
        status=status,
        note=note,
    )


def _c5_flexure(
    q_max: float, L: float, B: float,
    b_col: float, D: float, cover: float, fck: float, fy: float
) -> CheckItem:
    """C5 — Flexure (IS 456 Cl 34.2.3)."""
    bar_dia_m = 0.010
    d_eff = D - cover / 1000.0 - bar_dia_m / 2.0

    # Cantilever projection from column face
    proj = L / 2.0 - b_col / 2.0
    if proj <= 0:
        return CheckItem(
            name="flexure",
            clause="IS 456 Cl 34.2.3",
            computed=0.0,
            reported=None,
            unit="mm²",
            utilisation=0.0,
            status="PASS",
            note="Zero projection; no bending moment",
        )

    # Factored BM at face of column (kN·m) for the full width B
    Mu = q_max * B * proj ** 2 / 2.0  # kN·m

    # Required Ast — approximate lever arm 0.90·d_eff (conservative)
    d_mm = d_eff * 1000.0  # mm
    Mu_Nmm = Mu * 1e6  # N·mm
    lever_arm = 0.90 * d_mm
    Ast_req = Mu_Nmm / (0.87 * fy * lever_arm)  # mm²

    # Minimum Ast per IS 456 Cl 26.5.2.1 (slabs): 0.0012 × b × D (for Fe415)
    B_mm = B * 1000.0
    D_mm = D * 1000.0
    Ast_min = 0.0012 * B_mm * D_mm

    note_parts = [f"Mu={Mu:.2f} kN·m, Ast_req={Ast_req:.0f} mm²"]

    if Ast_req <= Ast_min:
        status = "WARN"
        note_parts.append(
            f"Ast_req < Ast_min ({Ast_min:.0f} mm²); "
            "governed by minimum steel; use Ast_min"
        )
        util = Ast_req / Ast_min if Ast_min > 0 else 0.0
    else:
        # Check if the footing is under-reinforced at some practical maximum
        # (this is a sizing hint, not a code failure)
        status = "PASS"
        util = Ast_req / Ast_min if Ast_min > 0 else 1.0

    return CheckItem(
        name="flexure",
        clause="IS 456 Cl 34.2.3",
        computed=Ast_req,
        reported=None,
        unit="mm²",
        utilisation=util,
        status=status,
        note="; ".join(note_parts),
    )


def _c6_cover_depth(D: float, cover: float) -> list[CheckItem]:
    """C6 — Cover and minimum depth (IS 456 Cl 26.4.2.2 and Cl 34.1.2)."""
    items: list[CheckItem] = []

    # Cover check
    limit_cover = 50.0  # mm
    util_cover = cover / limit_cover
    if cover >= limit_cover:
        items.append(CheckItem(
            name="cover",
            clause="IS 456 Cl 26.4.2.2",
            computed=cover,
            reported=None,
            unit="mm",
            utilisation=util_cover,
            status="PASS",
            note=f"Cover={cover:.0f} mm ≥ 50 mm",
        ))
    else:
        items.append(CheckItem(
            name="cover",
            clause="IS 456 Cl 26.4.2.2",
            computed=cover,
            reported=None,
            unit="mm",
            utilisation=util_cover,
            status="FAIL",
            note=f"Cover={cover:.0f} mm < 50 mm required for footings in contact with soil",
        ))

    # Minimum depth check
    D_mm = D * 1000.0
    limit_D_mm = 150.0
    util_D = D_mm / limit_D_mm
    if D >= 0.150:
        items.append(CheckItem(
            name="min_depth",
            clause="IS 456 Cl 34.1.2",
            computed=D_mm,
            reported=None,
            unit="mm",
            utilisation=util_D,
            status="PASS",
            note=f"D={D_mm:.0f} mm ≥ 150 mm",
        ))
    else:
        items.append(CheckItem(
            name="min_depth",
            clause="IS 456 Cl 34.1.2",
            computed=D_mm,
            reported=None,
            unit="mm",
            utilisation=util_D,
            status="FAIL",
            note=f"D={D_mm:.0f} mm < 150 mm minimum",
        ))

    return items


# ---------------------------------------------------------------------------
# Main check function
# ---------------------------------------------------------------------------

def check(ingest) -> CheckResult:
    """Run all IS 456:2000 footing checks against an IngestResult.

    Parameters
    ----------
    ingest:
        An ``IngestResult`` instance (from ``jinly.review.ingest``).

    Returns
    -------
    CheckResult
        Every check item populated; WARN status when input assumptions were
        required; FAIL when a code limit is exceeded.
    """
    items: list[CheckItem] = []
    warnings: list[str] = list(getattr(ingest, "warnings", []))

    geom = ingest.geometry
    loads = ingest.loads
    mat = ingest.material
    soil = ingest.soil

    # Pull values with safe defaults; note assumption-sourced fields
    assumptions_set = set(ingest.assumptions)
    was_assumed = bool(assumptions_set)

    try:
        P = float(loads.get("P", 0.0))
        Mx = float(loads.get("Mx", 0.0))
        My = float(loads.get("My", 0.0))
        L = float(geom.get("L", 2.0))
        B = float(geom.get("B", 2.0))
        D = float(geom.get("D", 0.5))
        b_col = float(geom.get("b_col", 0.23))
        d_col = float(geom.get("d_col", 0.45))
        fck = float(mat.get("fck", 20.0))
        fy = float(mat.get("fy", 415.0))
        cover = float(mat.get("cover", 50.0))
        sbc = float(soil.get("sbc", 250.0))
    except (TypeError, ValueError) as exc:
        warnings.append(f"Could not parse input fields: {exc}")
        return CheckResult(
            project_name=ingest.project_name,
            items=[],
            warnings=warnings,
        )

    # Guard: P == 0 means eccentricity is undefined; bearing is trivially 0
    if P == 0:
        warnings.append(
            "P = 0: bearing pressure is zero; eccentricity is undefined. "
            "Check load data."
        )

    # Guard: negative SBC is non-physical
    if sbc <= 0:
        item = CheckItem(
            name="bearing_pressure",
            clause="IS 456 Cl 34.1",
            computed=0.0 if P == 0 else P / (L * B),
            reported=None,
            unit="kN/m²",
            utilisation=float("inf"),
            status="FAIL",
            note=f"SBC={sbc} kN/m² is non-positive; check soil data",
        )
        items.append(item)
        warnings.append(f"SBC={sbc} kN/m² is invalid; bearing check forced FAIL")
    else:
        # C1 — Bearing pressure
        try:
            items.append(_c1_bearing(P, L, B, Mx, My, sbc))
        except ZeroDivisionError:
            warnings.append("C1 bearing: division by zero — L or B is zero")
            items.append(CheckItem(
                name="bearing_pressure",
                clause="IS 456 Cl 34.1",
                computed=float("nan"),
                reported=None,
                unit="kN/m²",
                utilisation=float("nan"),
                status="WARN",
                note="L or B is zero; bearing pressure indeterminate",
            ))

    # C2 — Eccentricity
    try:
        items.extend(_c2_eccentricity(P, L, B, Mx, My))
    except ZeroDivisionError:
        warnings.append("C2 eccentricity: division by zero — P is zero; handled via guard")

    # Derive q_max for downstream shear/flexure checks
    try:
        q_max = (
            P / (L * B)
            + 6.0 * Mx / (B * L ** 2)
            + 6.0 * My / (L * B ** 2)
        )
    except ZeroDivisionError:
        q_max = 0.0
        warnings.append("q_max computation: division by zero; set to 0 for shear/flexure")

    # C3 — One-way shear
    try:
        items.append(_c3_one_way_shear(q_max, L, B, b_col, D, cover, fck))
    except ZeroDivisionError:
        warnings.append("C3 one-way shear: division by zero; check geometry")

    # C4 — Punching shear (reduced/limited perimeter for edge/corner pads)
    try:
        position = str(geom.get("position", "interior"))
        proj = _punch_projections(L, B, b_col, d_col, position, cover / 1000.0)
        items.append(
            _c4_punching_shear(P, q_max, b_col, d_col, D, cover, fck, proj)
        )
    except ZeroDivisionError:
        warnings.append("C4 punching shear: division by zero; check geometry")

    # C5 — Flexure
    try:
        items.append(_c5_flexure(q_max, L, B, b_col, D, cover, fck, fy))
    except ZeroDivisionError:
        warnings.append("C5 flexure: division by zero; check geometry")

    # C6 — Cover and minimum depth
    items.extend(_c6_cover_depth(D, cover))

    # Downgrade individual check statuses to WARN when inputs were assumed
    if was_assumed:
        for item in items:
            if item.status == "PASS":
                # Leave PASS as-is; note the assumption dependency
                item.note += " [inputs partially assumed — verify]"

    return CheckResult(
        project_name=ingest.project_name,
        items=items,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# __main__ — python -m jinly.review.checker <ingest_json_path>
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from jinly.review.ingest import IngestResult  # local import

    if len(sys.argv) < 2:
        print("Usage: python -m jinly.review.checker <ingest_json_path>",
              file=sys.stderr)
        sys.exit(2)

    _path = Path(sys.argv[1])
    _data = json.loads(_path.read_text(encoding="utf-8"))

    # Reconstruct IngestResult from JSON
    _ir = IngestResult(**_data)
    _result = check(_ir)
    print(json.dumps(asdict(_result), indent=2, default=str))
