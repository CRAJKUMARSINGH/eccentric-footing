#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rectangular pad-footing designer for axial load + biaxial moment.

Bearing is evaluated on a rigid pad with the exact partial-contact biaxial
pressure solver (ported from ``src/calculate.js``): trapezoidal pressure while
the resultant stays inside the kern, a triangular / partial-contact zone once it
leaves it (the soil cannot pull, IS 1904:2021 Cl 15). Boundary ("edge_x",
"edge_y", "corner") pads place a cover-only overhang on the constrained side(s),
so the column load is genuinely eccentric about the pad centroid.

The section is then verified at ULS: one-way shear, punching (reduced perimeter
for edge/corner) and flexure in both directions, with the minimum slab steel of
IS 456 Cl 26.5.2.1.
"""
from __future__ import annotations

import math

from ..errors import GeometryError, InputError
from . import is456

_CORNERS = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))

_CONTACT_OK = ("full_contact", "partial_contact")
_GOVERNING_ORDER = ("bearing_ok", "contact_ok", "punch_ok",
                    "oneway_x_ok", "oneway_y_ok", "flexure_x_ok", "flexure_y_ok")
_BLANK_MESH = {"dia_mm": 0.0, "n": 0, "spacing_mm": 0.0, "provided_mm2": 0.0}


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
            b = _basis(((u * p[0] + v * q[0] + w * r[0]) / 6.0,
                        (u * p[1] + v * q[1] + w * r[1]) / 6.0))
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
    """Rigid-pad service bearing pressure under axial load ``P`` (kN) and
    resultant eccentricities ``ex`` (along ``length``) / ``ey`` (along ``width``),
    all in metres.

    Returns a dict with qmax/qmin (kPa), mean, contact fraction, mode and status.
    """
    if P <= 0:
        return {"status": "no_net_compression", "kern": 0.0,
                "reason": "net compression is zero", "qmax": 0.0, "qmin": 0.0,
                "mean": 0.0, "contact_fraction": 0.0, "pressures": [0.0] * 4}
    x, y = 2.0 * ex / length, 2.0 * ey / width
    kern = 3.0 * (abs(x) + abs(y))
    if abs(x) >= 1.0 or abs(y) >= 1.0:
        return {"status": "resultant_at_or_beyond_edge", "kern": kern,
                "reason": (f"resultant outside the pad: ex {ex * 1000:.0f} mm, "
                           f"ey {ey * 1000:.0f} mm on {length * 1000:.0f} x "
                           f"{width * 1000:.0f} mm"),
                "qmax": 0.0, "qmin": 0.0, "mean": 0.0,
                "contact_fraction": 0.0, "pressures": [0.0] * 4}
    target = (1.0, x, y)
    a = [1.0, 3.0 * x, 3.0 * y]
    matrix, area, values = _integrate(a)
    if kern > 1.0:
        for _ in range(100):
            error = [target[i] - values[i] for i in range(3)]
            norm = math.sqrt(sum(e * e for e in error))
            if norm < 1e-9:
                break
            step = _solve3(matrix, error)
            if step is None:
                break
            scale, improved = 1.0, False
            while scale >= 2.0 ** -20:
                trial = [a[j] + scale * step[j] for j in range(3)]
                m2, ar2, v2 = _integrate(trial)
                e2 = [target[i] - v2[i] for i in range(3)]
                if math.sqrt(sum(e * e for e in e2)) < norm:
                    a, matrix, area, values = trial, m2, ar2, v2
                    improved = True
                    break
                scale /= 2.0
            if not improved:
                break
        if math.sqrt(sum((target[i] - values[i]) ** 2 for i in range(3))) >= 1e-9:
            return {"status": "pressure_solver_did_not_converge", "kern": kern,
                    "reason": (f"solver stalled at ex {ex * 1000:.0f} mm, "
                               f"ey {ey * 1000:.0f} mm"),
                    "qmax": 0.0, "qmin": 0.0, "mean": 0.0,
                    "contact_fraction": 0.0, "pressures": [0.0] * 4}
    mean = P / (length * width)
    pr = [max(0.0, _dot(a, _basis(p)) * mean) for p in _CORNERS]
    return {"status": "full_contact" if kern <= 1.0 else "partial_contact",
            "reason": None,
            "qmax": max(pr), "qmin": min(pr), "mean": mean, "kern": kern,
            "contact_fraction": area / 4.0, "pressures": pr}


def _bearing_only(bp, L, B, D, cx, cy, d, position, outer, length_mm, width_mm,
                  depth_mm, col_x_mm, col_y_mm, outer_overhang_mm, Ptot, P_kN,
                  Mx_kNm, My_kNm, ex, ey, sbc_gross, xl, xr, yb, yt):
    """Result dict for a pad that never reached the section checks."""
    checks = {
        "bearing_ok": False, "qmax_kpa": 0.0, "qmin_kpa": 0.0,
        "sbc_gross_kpa": round(sbc_gross, 1), "contact_fraction": 0.0,
        "contact_ok": False, "oneway_x_tv": 0.0, "oneway_x_tc": 0.0,
        "oneway_x_ok": True, "oneway_y_tv": 0.0, "oneway_y_tc": 0.0,
        "oneway_y_ok": True, "punch_perimeter_m": 0.0, "punch_tv": 0.0,
        "punch_tau_all": 0.0, "punch_ok": True, "flexure_x_Mu": 0.0,
        "flexure_y_Mu": 0.0, "flexure_x_ok": True, "flexure_y_ok": True,
    }
    return {
        "type": "pad_footing",
        "geometry": {"length_mm": length_mm, "width_mm": width_mm, "depth_mm": depth_mm,
                     "col_x_mm": col_x_mm, "col_y_mm": col_y_mm, "d_mm": round(d * 1000.0),
                     "position": position, "outer_overhang_mm": outer_overhang_mm,
                     "overhang_mm": {"x_left": round(xl * 1000), "x_right": round(xr * 1000),
                                     "y_bot": round(yb * 1000), "y_top": round(yt * 1000)}},
        "loads": {"P_kN": P_kN, "Mx_kNm": Mx_kNm, "My_kNm": My_kNm,
                  "self_weight_kN": round(Ptot - P_kN, 2), "P_total_kN": round(Ptot, 2),
                  "ex_mm": round(ex * 1000), "ey_mm": round(ey * 1000),
                  "kern_m": round(bp.get("kern", 0.0), 3), "mode": bp["status"]},
        "mesh": {"along_x": dict(_BLANK_MESH), "along_y": dict(_BLANK_MESH)},
        "checks": checks, "feasible": False, "governing": "bearing_ok",
        "infeasible_reason": bp.get("reason") or bp["status"], "detail_note": None,
    }


_REASONS = {
    "bearing_ok": lambda c, bp: f"qmax {c['qmax_kpa']} > SBC {c['sbc_gross_kpa']} kPa",
    "contact_ok": lambda c, bp: f"contact {c['contact_fraction']:.2f} < 0.667",
    "punch_ok": lambda c, bp: f"punching {c['punch_tv']} > {c['punch_tau_all']} N/mm2",
    "oneway_x_ok": lambda c, bp: f"one-way shear x {c['oneway_x_tv']} > {c['oneway_x_tc']} N/mm2",
    "oneway_y_ok": lambda c, bp: f"one-way shear y {c['oneway_y_tv']} > {c['oneway_y_tc']} N/mm2",
    "flexure_x_ok": lambda c, bp: f"Mu,x {c['flexure_x_Mu']} kNm over Mu,lim",
    "flexure_y_ok": lambda c, bp: f"Mu,y {c['flexure_y_Mu']} kNm over Mu,lim",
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


def design(P_kN, Mx_kNm=0.0, My_kNm=0.0, col_x_mm=230.0, col_y_mm=300.0,
           length_mm=2000.0, width_mm=2000.0, depth_mm=600.0,
           net_sbc_kpa=250.0, sbc_gross_kpa=None, df_mm=750.0,
           fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
           gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
           pcc_thk_mm=100.0, pcc_ext_mm=150.0,
           position="center", outer_overhang_mm=50.0):
    """Check a rectangular pad footing under service axial + biaxial moment.

    ``Mx_kNm`` bends about the X axis (eccentricity along ``width``); ``My_kNm``
    bends about the Y axis (eccentricity along ``length``). Bearing is compared
    against the gross SBC (``net + γ_soil·Df`` unless ``sbc_gross_kpa`` given).
    """
    L, B, D = length_mm / 1000.0, width_mm / 1000.0, depth_mm / 1000.0
    cx, cy = col_x_mm / 1000.0, col_y_mm / 1000.0
    d = (depth_mm - cover_mm - bar_dia / 2.0) / 1000.0
    outer = outer_overhang_mm / 1000.0
    if d <= 0:
        raise GeometryError(
            f"cover {cover_mm} + half bar {bar_dia / 2:.0f} leaves no effective depth "
            f"in {depth_mm} mm", field="depth_mm")
    if L <= cx or B <= cy:
        raise GeometryError(
            f"{length_mm} x {width_mm} mm pad is smaller than the "
            f"{col_x_mm} x {col_y_mm} mm column", field="length_mm")
    if position in ("edge_x", "corner") and L - outer <= cx:
        raise GeometryError(f"outer overhang {outer_overhang_mm} mm leaves no pad "
                            f"under the column in {length_mm} mm", field="outer_overhang_mm")
    if position in ("edge_y", "corner") and B - outer <= cy:
        raise GeometryError(f"outer overhang {outer_overhang_mm} mm leaves no pad "
                            f"under the column in {width_mm} mm", field="outer_overhang_mm")
    if position not in ("center", "edge_x", "edge_y", "corner"):
        raise InputError(f"unknown position {position!r}", field="position")
    if sbc_gross_kpa is not None:
        sbc_gross = sbc_gross_kpa
    elif net_sbc_kpa > 0:
        sbc_gross = net_sbc_kpa + gamma_soil * (df_mm / 1000.0)
    else:
        raise InputError(f"net SBC {net_sbc_kpa} kPa is not positive "
                         f"and no gross SBC was given", field="net_sbc_kpa")

    sw_rc = gamma_concrete * L * B * D
    sw_pcc = gamma_pcc * (L + 2 * pcc_ext_mm / 1000.0) * (B + 2 * pcc_ext_mm / 1000.0) * (pcc_thk_mm / 1000.0)
    sw_soil = gamma_soil * L * B * max(0.0, df_mm / 1000.0 - D)
    sw = sw_rc + sw_pcc + sw_soil
    Ptot = P_kN + sw

    xl, xr, yb, yt, eg_x, eg_y = _projections(L, B, cx, cy, position, outer)
    ex = eg_x + My_kNm / Ptot
    ey = eg_y + Mx_kNm / Ptot
    bp = bearing_pressure(Ptot, L, B, ex, ey)
    if bp["status"] not in _CONTACT_OK:
        return _bearing_only(bp, L, B, D, cx, cy, d, position, outer, length_mm,
                             width_mm, depth_mm, col_x_mm, col_y_mm,
                             outer_overhang_mm, Ptot, P_kN, Mx_kNm, My_kNm, ex, ey,
                             sbc_gross, xl, xr, yb, yt)

    # ── ULS section checks ────────────────────────────────────────────────────
    qu = is456.GAMMA_F * bp["qmax"]                      # kPa net upward pressure
    proj_x = max(xl, xr)
    proj_y = max(yb, yt)
    Mu_x = qu * proj_x ** 2 / 2.0 * B                    # kN·m, steel along X
    Mu_y = qu * proj_y ** 2 / 2.0 * L                    # kN·m, steel along Y
    mu_lim_x = is456.mu_lim(width_mm, d * 1000.0, fck, fy)
    mu_lim_y = is456.mu_lim(length_mm, d * 1000.0, fck, fy)
    flex_x_ok, flex_y_ok = Mu_x <= mu_lim_x, Mu_y <= mu_lim_y
    # Cap at Mu,lim so an over-stressed pad reports FAIL instead of raising.
    ast_x = max(is456.flexure_ast(min(Mu_x, mu_lim_x), width_mm, d * 1000.0, fck, fy),
                is456.min_steel_slab(width_mm, depth_mm, fy))
    ast_y = max(is456.flexure_ast(min(Mu_y, mu_lim_y), length_mm, d * 1000.0, fck, fy),
                is456.min_steel_slab(length_mm, depth_mm, fy))
    detail_note = None
    try:
        mesh_x = is456.choose_bars(ast_x, width_mm, bar_dia, cover_mm, max_spc=200.0)
        mesh_y = is456.choose_bars(ast_y, length_mm, bar_dia, cover_mm, max_spc=200.0)
    except ValueError as exc:
        mesh_x = mesh_y = {"dia_mm": bar_dia, "n": 0, "spacing_mm": 0.0, "provided_mm2": 0.0}
        detail_note = str(exc)

    # One-way shear (critical section at distance d from the column face).
    vx = qu * max(0.0, proj_x - d) * B
    vy = qu * max(0.0, proj_y - d) * L
    tv_x = vx * 1000.0 / (B * 1000.0 * d * 1000.0)
    tv_y = vy * 1000.0 / (L * 1000.0 * d * 1000.0)
    pt_x = mesh_x["provided_mm2"] / (width_mm * d * 1000.0) * 100.0
    pt_y = mesh_y["provided_mm2"] / (length_mm * d * 1000.0) * 100.0
    tc_x, tc_y = is456.tau_c(pt_x, fck), is456.tau_c(pt_y, fck)

    # Punching shear with the reduced perimeter.
    per = _punch_perimeter(cx, cy, d, position)
    vp = qu * max(0.0, L * B - (cx + d) * (cy + d))
    tv_p = vp / (per * d * 1000.0) if per * d > 0 else 1e9   # N/mm² (vp kN, per·d m²)
    beta_c = min(cx, cy) / max(cx, cy)
    ks = min(1.0, 0.5 + beta_c)
    tau_all_p = ks * min(0.25 * math.sqrt(fck), is456.tau_c_max(fck))

    checks = {
        "bearing_ok": bp["status"] in ("full_contact", "partial_contact") and bp["qmax"] <= sbc_gross + 1e-6,
        "qmax_kpa": round(bp.get("qmax", 0.0), 1), "qmin_kpa": round(bp.get("qmin", 0.0), 1),
        "sbc_gross_kpa": round(sbc_gross, 1),
        "contact_fraction": round(bp.get("contact_fraction", 1.0), 3),
        "contact_ok": bp.get("contact_fraction", 1.0) >= 2.0 / 3.0 - 1e-6,   # IS 1904:2021 Cl 15
        "oneway_x_tv": round(tv_x, 3), "oneway_x_tc": round(tc_x, 3), "oneway_x_ok": tv_x <= tc_x,
        "oneway_y_tv": round(tv_y, 3), "oneway_y_tc": round(tc_y, 3), "oneway_y_ok": tv_y <= tc_y,
        "punch_perimeter_m": round(per, 3), "punch_tv": round(tv_p, 3),
        "punch_tau_all": round(tau_all_p, 3), "punch_ok": tv_p <= tau_all_p,
        "flexure_x_Mu": round(Mu_x, 2), "flexure_y_Mu": round(Mu_y, 2),
        "flexure_x_ok": flex_x_ok, "flexure_y_ok": flex_y_ok,
    }
    governing = next((k for k in _GOVERNING_ORDER if not checks[k]), None)
    feasible = governing is None

    return {
        "type": "pad_footing",
        "geometry": {"length_mm": length_mm, "width_mm": width_mm, "depth_mm": depth_mm,
                     "col_x_mm": col_x_mm, "col_y_mm": col_y_mm, "d_mm": round(d * 1000.0),
                     "position": position, "outer_overhang_mm": outer_overhang_mm,
                     "overhang_mm": {"x_left": round(xl * 1000), "x_right": round(xr * 1000),
                                     "y_bot": round(yb * 1000), "y_top": round(yt * 1000)}},
        "loads": {"P_kN": P_kN, "Mx_kNm": Mx_kNm, "My_kNm": My_kNm,
                  "self_weight_kN": round(sw, 2), "P_total_kN": round(Ptot, 2),
                  "ex_mm": round(ex * 1000), "ey_mm": round(ey * 1000),
                  "kern_m": round(bp.get("kern", 0.0), 3), "mode": bp["status"]},
        "mesh": {"along_x": mesh_x, "along_y": mesh_y},
        "checks": checks,
        "feasible": feasible,
        "governing": governing,
        "infeasible_reason": None if feasible else _REASONS[governing](checks, bp),
        "detail_note": detail_note,
    }
