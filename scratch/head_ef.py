#!/usr/bin/env python3
"""Rectangular pad-footing designer for axial load + biaxial moment.

Bearing is evaluated on a rigid pad with the exact partial-contact biaxial
pressure solver (ported from ``src/calculate.js``): trapezoidal pressure while
the resultant stays inside the kern, a triangular / partial-contact zone once it
leaves it (the soil cannot pull, IS 1904:2021 Cl 15). Boundary ("edge_x",
"edge_y", "corner") pads place a cover-only overhang on the constrained side(s),
so the column load is genuinely eccentric about the pad centroid.

The section is then verified at ULS: one-way shear, punching (reduced perimeter
for edge/corner) and flexure in both directions (ULS demands are integrated from the
solved pressure field, not a uniform q_max surrogate), with the minimum slab steel of
IS 456 Cl 26.5.2.1.
"""

from __future__ import annotations

import math

from ..errors import CodeViolation, GeometryError, InputError
from . import contact as _contact
from . import is456

_CORNERS = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))

_CONTACT_OK = ("full_contact", "partial_contact")
_GOVERNING_ORDER = (
    "bearing_ok",
    "contact_ok",
    "punch_ok",
    "oneway_x_ok",
    "oneway_y_ok",
    "flexure_x_ok",
    "flexure_y_ok",
    "dev_ok",
)
# col_bearing_ok is a reported check but NOT a growth governor — overstress is
# resolved via dowels (IS 456 Cl 34.4), not by resizing the pad.
_BLANK_MESH = {"dia_mm": 0.0, "n": 0, "spacing_mm": 0.0, "provided_mm2": 0.0}

GROW_MM = 50.0
MAX_DIMENSION_MM = 6000.0
MAX_DEPTH_MM = 2000.0
MAX_ITERATIONS = 40


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _basis(p):
    return (1.0, p[0], p[1])


def _clip(a):
    """Clip the normalized base square to the positive side of the plane."""
    contact = []
    for i in range(4):
        p, q = _CORNERS[i], _CORNERS[(i + 1) % 4]
        u, v = _dot(a, _basis(p)), _dot(a, _basis(q))
        if u >= 0:
            contact.append(p)
        if (u > 0 and v < 0) or (u < 0 and v > 0):
            t = u / (u - v)
            contact.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return contact


def _integrate(a):
    """Area, second-moment matrix and plane values of the positive pressure zone."""
    contact = _clip(a)
    matrix = [[0.0] * 3 for _ in range(3)]
    area = 0.0
    for i in range(1, len(contact) - 1):
        p, q, r = contact[0], contact[i], contact[i + 1]
        tri = abs((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])) / 2.0
        area += tri
        for u, v, w in ((4, 1, 1), (1, 4, 1), (1, 1, 4)):  # exact quadratic quadrature
            b = _basis(
                ((u * p[0] + v * q[0] + w * r[0]) / 6.0, (u * p[1] + v * q[1] + w * r[1]) / 6.0)
            )
            for row in range(3):
                for col in range(3):
                    matrix[row][col] += tri / 12.0 * b[row] * b[col]
    return matrix, area, [_dot(row, a) for row in matrix]


def _solve3(matrix, rhs):
    rows = [list(matrix[i]) + [rhs[i]] for i in range(3)]
    for i in range(3):
        pivot = max(range(i, 3), key=lambda j: abs(rows[j][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        if not rows[i][i]:
            return None
        rows[i] = [x / rows[i][i] for x in rows[i]]
        for j in range(3):
            if j != i:
                f = rows[j][i]
                rows[j] = [x - f * rows[i][k] for k, x in enumerate(rows[j])]
    return [row[3] for row in rows]


def bearing_pressure(P, length, width, ex=0.0, ey=0.0):
    """Rigid-pad service bearing pressures under axial load ``P`` (kN) and
    biaxial resultant eccentricities ``ex`` (along ``length``) / ``ey`` (along
    ``width``), all in metres.

    Delegates to the field-capable solver in :mod:`struds.components.contact`
    (closed-form kern plane, shrink-on-tension iteration, deterministic
    far-corner fallback) and additionally exposes the solved field as
    ``model`` so the ULS section checks can integrate the actual pressure
    diagram instead of a uniform ``q_max`` surrogate.
    """
    m = _contact.build_pressure(P, ex, ey, length, width)
    corners = [m.q_at(sx * length / 2.0, sy * width / 2.0) for sx, sy in _CORNERS]
    base = {"qmax": m.q_max, "qmin": m.q_min, "kern": m.kern, "pressures": corners, "model": m}
    if m.status != "ok":
        status = {
            "no_vertical_load": "no_net_compression",
            "resultant_at_or_beyond_edge": "resultant_at_or_beyond_edge",
            "unconverged": "pressure_solver_did_not_converge",
        }.get(m.reason, "pressure_solver_did_not_converge")
        reason = {
            "no_vertical_load": "net compression is zero",
            "resultant_at_or_beyond_edge": (
                f"resultant outside the pad: ex {ex * 1000:.0f} mm, "
                f"ey {ey * 1000:.0f} mm on {length * 1000:.0f} x "
                f"{width * 1000:.0f} mm"
            ),
            "unconverged": (f"solver stalled at ex {ex * 1000:.0f} mm, ey {ey * 1000:.0f} mm"),
        }.get(m.reason, m.reason)
        return dict(
            base, status=status, reason=reason, qmax=0.0, qmin=0.0, mean=0.0, contact_fraction=0.0
        )
    mean = P / (length * width) if length and width else 0.0
    return dict(
        base,
        status="full_contact" if m.full_contact else "partial_contact",
        reason=None,
        mean=mean,
        contact_fraction=m.area_ratio,
    )


def _bearing_only(
    bp,
    L,
    B,
    D,
    cx,
    cy,
    d,
    position,
    outer,
    length_mm,
    width_mm,
    depth_mm,
    col_x_mm,
    col_y_mm,
    outer_overhang_mm,
    Ptot,
    P_kN,
    Mx_kNm,
    My_kNm,
    ex,
    ey,
    sbc_gross,
    xl,
    xr,
    yb,
    yt,
):
    """Result dict for a pad that never reached the section checks."""
    checks = {
        "bearing_ok": False,
        "qmax_kpa": 0.0,
        "qmin_kpa": 0.0,
        "sbc_gross_kpa": round(sbc_gross, 1),
        "contact_fraction": 0.0,
        "contact_ok": False,
        "oneway_x_tv": 0.0,
        "oneway_x_tc": 0.0,
        "oneway_x_ok": True,
        "oneway_y_tv": 0.0,
        "oneway_y_tc": 0.0,
        "oneway_y_ok": True,
        "punch_perimeter_m": 0.0,
        "punch_tv": 0.0,
        "punch_tau_all": 0.0,
        "punch_ok": True,
        "flexure_x_Mu": 0.0,
        "flexure_y_Mu": 0.0,
        "flexure_x_Mu_lim": 0.0,
        "flexure_y_Mu_lim": 0.0,
        "flexure_x_ok": True,
        "flexure_y_ok": True,
        "dev_ld_mm": 0.0,
        "dev_avail_mm": 0.0,
        "dev_ok": True,
        "col_bearing_sig_mpa": 0.0,
        "col_bearing_all_mpa": 0.0,
        "col_bearing_ok": True,
    }
    return {
        "type": "pad_footing",
        "geometry": {
            "length_mm": length_mm,
            "width_mm": width_mm,
            "depth_mm": depth_mm,
            "col_x_mm": col_x_mm,
            "col_y_mm": col_y_mm,
            "d_mm": round(d * 1000.0),
            "position": position,
            "outer_overhang_mm": outer_overhang_mm,
            "overhang_mm": {
                "x_left": round(xl * 1000),
                "x_right": round(xr * 1000),
                "y_bot": round(yb * 1000),
                "y_top": round(yt * 1000),
            },
        },
        "loads": {
            "P_kN": P_kN,
            "Mx_kNm": Mx_kNm,
            "My_kNm": My_kNm,
            "self_weight_kN": round(Ptot - P_kN, 2),
            "P_total_kN": round(Ptot, 2),
            "ex_mm": round(ex * 1000),
            "ey_mm": round(ey * 1000),
            "kern_m": round(bp.get("kern", 0.0), 3),
            "mode": bp["status"],
        },
        "mesh": {"along_x": dict(_BLANK_MESH), "along_y": dict(_BLANK_MESH)},
        "checks": checks,
        "feasible": False,
        "governing": "bearing_ok",
        "infeasible_reason": bp.get("reason") or bp["status"],
        "detail_note": None,
    }


_REASONS = {
    "bearing_ok": lambda c, bp: f"qmax {c['qmax_kpa']} > SBC {c['sbc_gross_kpa']} kPa",
    "contact_ok": lambda c, bp: f"contact {c['contact_fraction']:.2f} < 0.667",
    "punch_ok": lambda c, bp: f"punching {c['punch_tv']} > {c['punch_tau_all']} N/mm2",
    "oneway_x_ok": lambda c, bp: f"one-way shear x {c['oneway_x_tv']} > {c['oneway_x_tc']} N/mm2",
    "oneway_y_ok": lambda c, bp: f"one-way shear y {c['oneway_y_tv']} > {c['oneway_y_tc']} N/mm2",
    "flexure_x_ok": lambda c, bp: f"Mu,x {c['flexure_x_Mu']} kNm over Mu,lim",
    "flexure_y_ok": lambda c, bp: f"Mu,y {c['flexure_y_Mu']} kNm over Mu,lim",
    "dev_ok": lambda c, bp: f"Ld {c['dev_ld_mm']} mm over {c['dev_avail_mm']} mm embed",
}


def _projections(length, width, col_x, col_y, position, outer):
    """Per-side overhangs and geometric eccentricities (m) for a pad position."""
    if position in ("edge_x", "corner"):
        xl, xr = outer, length - outer - col_x
    else:
        xl = xr = (length - col_x) / 2.0
    if position in ("edge_y", "corner"):
        yb, yt = outer, width - outer - col_y
    else:
        yb = yt = (width - col_y) / 2.0
    return xl, xr, yb, yt, (xl - xr) / 2.0, (yb - yt) / 2.0


def _punch_perimeter(col_x, col_y, d, position):
    """Reduced punching perimeter (m): 3-sided edge, 2-sided corner (IS 456 Cl 31.6)."""
    cx, cy = col_x + d, col_y + d
    if position == "edge_x":
        return cy + 2 * cx
    if position == "edge_y":
        return cx + 2 * cy
    if position == "corner":
        return cx + cy
    return 2 * (cx + cy)


def _punch_tau_all(cx, cy, fck):
    """Two-way shear capacity (N/mm2) with the IS 456 Cl 31.6.3 ks factor."""
    beta_c = min(cx, cy) / max(cx, cy)
    ks = min(1.0, 0.5 + beta_c)
    return ks * min(0.25 * math.sqrt(fck), is456.tau_c_max(fck))


def _growth_order(governing, ex_mm, ey_mm, position, L, B):
    """Axes to grow, in priority order, for the governing failure.

    Bearing failures want a bigger plan area, and on a boundary pad only the
    free side can move. Section failures want depth, which also relieves
    bearing, so the pad is the fallback once depth is capped.
    """
    if governing in ("bearing_ok", "contact_ok"):
        if position == "edge_x":
            return ("L", "D", "B")
        if position == "edge_y":
            return ("B", "D", "L")
        if position == "corner":
            return ("L", "B", "D")
        return ("L", "B", "D") if abs(ex_mm) * B >= abs(ey_mm) * L else ("B", "L", "D")
    return ("D", "L", "B")


def _grow(geom, governing, ex_mm, ey_mm, position):
    """Next geometry, or the same tuple when every axis is capped."""
    L, B, D = geom
    for axis in _growth_order(governing, ex_mm, ey_mm, position, L, B):
        if axis == "L" and L < MAX_DIMENSION_MM:
            return (L + GROW_MM, B, D)
        if axis == "B" and B < MAX_DIMENSION_MM:
            return (L, B + GROW_MM, D)
        if axis == "D" and D < MAX_DEPTH_MM:
            return (L, B, D + GROW_MM)
    return geom


def _validate(
    length_mm,
    width_mm,
    depth_mm,
    col_x_mm,
    col_y_mm,
    cover_mm,
    bar_dia,
    outer_overhang_mm,
    position,
    net_sbc_kpa,
    sbc_gross_kpa,
):
    d = depth_mm - cover_mm - bar_dia / 2.0
    if d <= 0:
        raise GeometryError(
            f"cover {cover_mm} + half bar {bar_dia / 2:.0f} leaves no effective depth "
            f"in {depth_mm} mm",
            field="depth_mm",
        )
    if length_mm <= col_x_mm or width_mm <= col_y_mm:
        raise GeometryError(
            f"{length_mm} x {width_mm} mm pad is smaller than the "
            f"{col_x_mm} x {col_y_mm} mm column",
            field="length_mm",
        )
    if position not in ("center", "edge_x", "edge_y", "corner"):
        raise InputError(f"unknown position {position!r}", field="position")
    if position in ("edge_x", "corner") and length_mm - outer_overhang_mm <= col_x_mm:
        raise GeometryError(
            f"outer overhang {outer_overhang_mm} mm leaves no pad "
            f"under the column in {length_mm} mm",
            field="outer_overhang_mm",
        )
    if position in ("edge_y", "corner") and width_mm - outer_overhang_mm <= col_y_mm:
        raise GeometryError(
            f"outer overhang {outer_overhang_mm} mm leaves no pad "
            f"under the column in {width_mm} mm",
            field="outer_overhang_mm",
        )
    if sbc_gross_kpa is not None and net_sbc_kpa > 0:
        raise InputError("give net_sbc_kpa or sbc_gross_kpa, not both", field="net_sbc_kpa")
    if sbc_gross_kpa is None and net_sbc_kpa <= 0:
        raise InputError(
            f"net SBC {net_sbc_kpa} kPa is not positive and no gross SBC was given",
            field="net_sbc_kpa",
        )


def design(
    P_kN,
    Mx_kNm=0.0,
    My_kNm=0.0,
    col_x_mm=230.0,
    col_y_mm=300.0,
    length_mm=2000.0,
    width_mm=2000.0,
    depth_mm=600.0,
    net_sbc_kpa=250.0,
    sbc_gross_kpa=None,
    df_mm=750.0,
    fck=25.0,
    fy=415.0,
    cover_mm=50.0,
    bar_dia=12.0,
    gamma_concrete=25.0,
    gamma_soil=18.0,
    gamma_pcc=24.0,
    pcc_thk_mm=100.0,
    pcc_ext_mm=150.0,
    position="center",
    outer_overhang_mm=50.0,
    iterate=True,
    max_iterations=MAX_ITERATIONS,
):
    """Proportion a rectangular pad footing under service axial + biaxial moment.

    ``Mx_kNm`` bends about the X axis (eccentricity along ``width``); ``My_kNm``
    bends about the Y axis (eccentricity along ``length``). Bearing is compared
    against the gross SBC (``net + γ_soil·Df`` unless ``sbc_gross_kpa`` given).

    ``length_mm`` / ``width_mm`` / ``depth_mm`` are the starting size and are
    grown in 50 mm steps until every check passes. ``iterate=False`` does a
    single pass and returns the verdict unchanged. Raises ``CodeViolation`` with
    the last attempt in ``.result`` if the search cannot converge.
    """
    _validate(
        length_mm,
        width_mm,
        depth_mm,
        col_x_mm,
        col_y_mm,
        cover_mm,
        bar_dia,
        outer_overhang_mm,
        position,
        net_sbc_kpa,
        sbc_gross_kpa,
    )
    if iterate and (type(max_iterations) is not int or max_iterations < 1):
        raise InputError("max_iterations must be a positive integer", field="max_iterations")
    geom = (length_mm, width_mm, depth_mm)
    seen = {geom}
    last = None
    for _ in range(max_iterations if iterate else 1):
        last = _check(
            P_kN,
            Mx_kNm,
            My_kNm,
            col_x_mm,
            col_y_mm,
            *geom,
            net_sbc_kpa,
            sbc_gross_kpa,
            df_mm,
            fck,
            fy,
            cover_mm,
            bar_dia,
            gamma_concrete,
            gamma_soil,
            gamma_pcc,
            pcc_thk_mm,
            pcc_ext_mm,
            position,
            outer_overhang_mm,
        )
        if last["feasible"] or not iterate:
            return last
        nxt = _grow(
            geom, last["governing"], last["loads"]["ex_mm"], last["loads"]["ey_mm"], position
        )
        if nxt == geom:
            raise CodeViolation(
                f"{last['governing']} at every cap "
                f"({MAX_DIMENSION_MM:.0f} mm plan, {MAX_DEPTH_MM:.0f} mm depth): "
                f"{last['infeasible_reason']}",
                field=last["governing"],
                result=last,
            )
        if nxt in seen:
            raise CodeViolation(
                f"search oscillates between {geom} and {nxt}: {last['infeasible_reason']}",
                field=last["governing"],
                result=last,
            )
        seen.add(nxt)
        geom = nxt
    raise CodeViolation(
        f"{max_iterations} iterations without convergence, last "
        f"{last['governing']}: {last['infeasible_reason']}",
        field=last["governing"],
        result=last,
    )


def _check(
    P_kN,
    Mx_kNm,
    My_kNm,
    col_x_mm,
    col_y_mm,
    length_mm,
    width_mm,
    depth_mm,
    net_sbc_kpa,
    sbc_gross_kpa,
    df_mm,
    fck,
    fy,
    cover_mm,
    bar_dia,
    gamma_concrete,
    gamma_soil,
    gamma_pcc,
    pcc_thk_mm,
    pcc_ext_mm,
    position,
    outer_overhang_mm,
):
    """Single-pass check at one fixed geometry. Validates nothing."""
    L, B, D = length_mm / 1000.0, width_mm / 1000.0, depth_mm / 1000.0
    cx, cy = col_x_mm / 1000.0, col_y_mm / 1000.0
    d = (depth_mm - cover_mm - bar_dia / 2.0) / 1000.0
    outer = outer_overhang_mm / 1000.0
    sbc_gross = (
        sbc_gross_kpa if sbc_gross_kpa is not None else net_sbc_kpa + gamma_soil * (df_mm / 1000.0)
    )

    sw_rc = gamma_concrete * L * B * D
    sw_pcc = (
        gamma_pcc
        * (L + 2 * pcc_ext_mm / 1000.0)
        * (B + 2 * pcc_ext_mm / 1000.0)
        * (pcc_thk_mm / 1000.0)
    )
    sw_soil = gamma_soil * L * B * max(0.0, df_mm / 1000.0 - D)
    sw = sw_rc + sw_pcc + sw_soil
    Ptot = P_kN + sw

    xl, xr, yb, yt, eg_x, eg_y = _projections(L, B, cx, cy, position, outer)
    ex = eg_x + My_kNm / Ptot
    ey = eg_y + Mx_kNm / Ptot
    bp = bearing_pressure(Ptot, L, B, ex, ey)
    if bp["status"] not in _CONTACT_OK:
        return _bearing_only(
            bp,
            L,
            B,
            D,
            cx,
            cy,
            d,
            position,
            outer,
            length_mm,
            width_mm,
            depth_mm,
            col_x_mm,
            col_y_mm,
            outer_overhang_mm,
            Ptot,
            P_kN,
            Mx_kNm,
            My_kNm,
            ex,
            ey,
            sbc_gross,
            xl,
            xr,
            yb,
            yt,
        )

    # ── ULS section checks ────────────────────────────────────────────────────
    # --- ULS section checks, integrated from the solved pressure field ---
    field = bp["model"]
    dem = _contact.section_demands(
        field,
        col_x_mm,
        col_y_mm,
        xl + cx / 2.0 - L / 2.0,
        yb + cy / 2.0 - B / 2.0,
        d * 1000.0,
        d * 1000.0,
    )
    g = is456.GAMMA_F
    Mu_x = g * dem["Mu_along_l"]  # total kN*m at the column faces
    Mu_y = g * dem["Mu_along_b"]
    mu_lim_x = is456.mu_lim(width_mm, d * 1000.0, fck, fy)
    mu_lim_y = is456.mu_lim(length_mm, d * 1000.0, fck, fy)
    flex_x_ok, flex_y_ok = Mu_x <= mu_lim_x, Mu_y <= mu_lim_y
    ast_x = max(
        is456.flexure_ast(min(Mu_x, mu_lim_x), width_mm, d * 1000.0, fck, fy),
        is456.min_steel_slab(width_mm, depth_mm, fy),
    )
    ast_y = max(
        is456.flexure_ast(min(Mu_y, mu_lim_y), length_mm, d * 1000.0, fck, fy),
        is456.min_steel_slab(length_mm, depth_mm, fy),
    )
    detail_note = None
    try:
        mesh_x = is456.choose_bars(ast_x, width_mm, bar_dia, cover_mm, max_spc=200.0)
        mesh_y = is456.choose_bars(ast_y, length_mm, bar_dia, cover_mm, max_spc=200.0)
    except ValueError as exc:
        mesh_x = mesh_y = {"dia_mm": bar_dia, "n": 0, "spacing_mm": 0.0, "provided_mm2": 0.0}
        detail_note = str(exc)
    # One-way shear (critical section at distance d from the column face).
    vx = g * dem["Vu_along_l"]
    vy = g * dem["Vu_along_b"]
    tv_x = vx * 1000.0 / (B * 1000.0 * d * 1000.0)
    tv_y = vy * 1000.0 / (L * 1000.0 * d * 1000.0)
    pt_x = mesh_x["provided_mm2"] / (width_mm * d * 1000.0) * 100.0
    pt_y = mesh_y["provided_mm2"] / (length_mm * d * 1000.0) * 100.0
    tc_x, tc_y = is456.tau_c(pt_x, fck), is456.tau_c(pt_y, fck)
    # Punching shear with the reduced perimeter, from the field integral.
    per = _punch_perimeter(cx, cy, d, position)
    vp = g * dem["Vu_punch"]
    tv_p = vp / (per * d * 1000.0) if per * d > 0 else 1e9
    tau_all_p = _punch_tau_all(cx, cy, fck)
    # Development length (embedment past the nearer column face) and column bearing.
    ld = is456.dev_length(fck, fy, bar_dia)
    avail_embed = min(L / 2.0 - dem["face_hi_l"], dem["face_lo_l"] + L / 2.0) * 1000.0 - cover_mm
    sig_b, sig_allow = is456.column_bearing(g * P_kN, col_x_mm, col_y_mm, L * B, fck)
    checks = {
        "bearing_ok": bp["status"] in ("full_contact", "partial_contact")
        and bp["qmax"] <= sbc_gross + 1e-6,
        "qmax_kpa": round(bp.get("qmax", 0.0), 1),
        "qmin_kpa": round(bp.get("qmin", 0.0), 1),
        "sbc_gross_kpa": round(sbc_gross, 1),
        "contact_fraction": round(bp.get("contact_fraction", 1.0), 3),
        "contact_ok": bp.get("contact_fraction", 1.0) >= 2.0 / 3.0 - 1e-6,
        "oneway_x_tv": round(tv_x, 3),
        "oneway_x_tc": round(tc_x, 3),
        "oneway_x_ok": tv_x <= tc_x,
        "oneway_y_tv": round(tv_y, 3),
        "oneway_y_tc": round(tc_y, 3),
        "oneway_y_ok": tv_y <= tc_y,
        "punch_perimeter_m": round(per, 3),
        "punch_tv": round(tv_p, 3),
        "punch_tau_all": round(tau_all_p, 3),
        "punch_ok": tv_p <= tau_all_p,
        "flexure_x_Mu": round(Mu_x, 2),
        "flexure_y_Mu": round(Mu_y, 2),
        "flexure_x_Mu_lim": round(mu_lim_x, 2),
        "flexure_y_Mu_lim": round(mu_lim_y, 2),
        "flexure_x_ok": flex_x_ok,
        "flexure_y_ok": flex_y_ok,
        "dev_ld_mm": round(ld, 0),
        "dev_avail_mm": round(avail_embed, 0),
        "dev_ok": ld <= avail_embed,
        "col_bearing_sig_mpa": round(sig_b, 2),
        "col_bearing_all_mpa": round(sig_allow, 2),
        "col_bearing_ok": sig_b <= sig_allow,
    }
    governing = next((k for k in _GOVERNING_ORDER if not checks[k]), None)
    # col_bearing_ok is advisory — overstress is resolved with dowels (IS 456 Cl 34.4),
    # not by resizing the pad. It does not block feasibility.
    feasible = governing is None

    return {
        "type": "pad_footing",
        "geometry": {
            "length_mm": length_mm,
            "width_mm": width_mm,
            "depth_mm": depth_mm,
            "col_x_mm": col_x_mm,
            "col_y_mm": col_y_mm,
            "d_mm": round(d * 1000.0),
            "position": position,
            "outer_overhang_mm": outer_overhang_mm,
            "overhang_mm": {
                "x_left": round(xl * 1000),
                "x_right": round(xr * 1000),
                "y_bot": round(yb * 1000),
                "y_top": round(yt * 1000),
            },
        },
        "loads": {
            "P_kN": P_kN,
            "Mx_kNm": Mx_kNm,
            "My_kNm": My_kNm,
            "self_weight_kN": round(sw, 2),
            "P_total_kN": round(Ptot, 2),
            "ex_mm": round(ex * 1000),
            "ey_mm": round(ey * 1000),
            "kern_m": round(bp.get("kern", 0.0), 3),
            "mode": bp["status"],
        },
        "mesh": {"along_x": mesh_x, "along_y": mesh_y},
        "checks": checks,
        "feasible": feasible,
        "governing": governing,
        "infeasible_reason": None if feasible else _REASONS[governing](checks, bp),
        "detail_note": detail_note,
    }
