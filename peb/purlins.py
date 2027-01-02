# -*- coding: utf-8 -*-
"""Purlin / girt screening — hot-rolled SHS (IS 800) vs cold-formed Z (IS 801).

The PEB drawings flag purlin sizing as **out of scope**:

    "Z or C purlins: depth and thickness from purlin design — not included here
     (verify separately)."
    "Purlins, girts: Z/C sizes to be confirmed from purlin design software."

This module fills that gap at *screening* level. For a given purlin span,
purlin spacing and roof loading it sizes members from two families — a
hot-rolled square hollow section (IS 800:2007) and a cold-formed Z purlin
(IS 801:1975) — checks bending, shear and deflection, and compares them
head-to-head on weight (and cost when a unit rate is supplied).

Section properties are computed from the mill dimensions by first principles
(no handbook values are invented). The cold-formed effective section modulus
uses the IS 801 / Winter effective-width reduction.

Units: m, kN, kN/m2, mm for mill dimensions, MPa for stress.
Screening only — the selected purlin must be confirmed in purpose-made
purlin-design software and by a qualified structural engineer.
"""
from __future__ import annotations

import math

E_MPA = 205000.0
RHO_STEEL_KG_M3 = 7850.0

# Candidate mill dimensions (mm). SHS: (side, wall). Z: (depth, flange, wall, lip).
# Dimensions only — all section properties below are derived from them.
SHS_SIZES = [
    (100, 4.0),
    (120, 4.0),
    (120, 5.0),
    (150, 5.0),
    (150, 6.0),
]
Z_SIZES = [
    (150, 65, 2.0, 15.0),
    (150, 65, 2.5, 15.0),
    (200, 65, 2.0, 15.0),
    (200, 65, 2.5, 15.0),
    (200, 75, 2.5, 15.0),
    (250, 75, 2.5, 15.0),
    (250, 75, 3.0, 15.0),
    (300, 80, 3.0, 15.0),
]


def _rect_props(rects: list) -> tuple:
    """Combined area, centroid-y and Ixx (mm2, mm, mm4) of axis-aligned plates."""
    a = cx = cy = 0.0
    for x0, y0, x1, y1 in rects:
        w, h = abs(x1 - x0), abs(y1 - y0)
        ar = w * h
        a += ar
        cx += ar * (x0 + x1) / 2.0
        cy += ar * (y0 + y1) / 2.0
    cx /= a
    cy /= a
    ixx = 0.0
    for x0, y0, x1, y1 in rects:
        w, h = abs(x1 - x0), abs(y1 - y0)
        ar = w * h
        yc = (y0 + y1) / 2.0
        ixx += w * h ** 3 / 12.0 + ar * (yc - cy) ** 2
    return a, cx, cy, ixx


def shs_props(side_mm: float, wall_mm: float) -> dict:
    """Hot-rolled square hollow section, exact thin-wall geometry."""
    b, t = side_mm, wall_mm
    core = b - 2.0 * t
    a = b ** 2 - core ** 2
    i = (b ** 4 - core ** 4) / 12.0
    return {"family": "SHS", "A_mm2": a, "Ix_mm4": i, "Zx_mm3": 2.0 * i / b,
            "d_mm": b, "t_mm": t}


def z_props(depth_mm: float, flange_mm: float, wall_mm: float, lip_mm: float) -> dict:
    """Cold-formed Z purlin, gross properties from plate geometry (square corners)."""
    d, b, t, c = depth_mm, flange_mm, wall_mm, lip_mm
    rects = [
        (-t / 2, -d / 2, t / 2, d / 2),                       # web
        (-t / 2, d / 2 - t, b - t / 2, d / 2),                # top flange (+x)
        (-(b - t / 2), -d / 2, t / 2, -d / 2 + t),            # bottom flange (-x)
        (b - t / 2 - t, d / 2 - t - c, b - t / 2, d / 2 - t),        # top lip
        (-(b - t / 2), -d / 2 + t, -(b - t / 2) + t, -d / 2 + t + c),  # bottom lip
    ]
    a, _cx, cy, ixx = _rect_props(rects)
    y_max = max(abs(d / 2.0 - cy), abs(-d / 2.0 - cy))
    return {"family": "Z", "A_mm2": a, "Ix_mm4": ixx, "Zx_mm3": ixx / y_max,
            "d_mm": d, "b_mm": b, "t_mm": t, "lip_mm": c,
            "buckling_lam": None}


def effective_width(width_mm: float, wall_mm: float, f_mpa: float,
                    k: float = 4.0, e_mpa: float = E_MPA) -> tuple:
    """IS 801 / Winter effective design width of a stiffened compression element.

    Returns (b_eff_mm, slenderness_lambda). lambda <= 0.673 -> fully effective.
    """
    lam = (1.052 / math.sqrt(k)) * (width_mm / wall_mm) * math.sqrt(f_mpa / e_mpa)
    if lam <= 0.673:
        return width_mm, lam
    return width_mm * (1.0 - 0.22 / lam) / lam, lam


def _moment_capacity_knm(z_mm3: float, fy_mpa: float, gm0: float) -> float:
    return z_mm3 * fy_mpa / gm0 / 1e6


def design_candidate(kind: str, dims: tuple, span_m: float, spacing_m: float,
                     roof_dead_kpa: float, roof_live_kpa: float, wind_roof_kpa: float,
                     fy_mpa: float, gm0: float, deflection_ratio: float) -> dict:
    """Screen one candidate section for the given purlin span / spacing / loads."""
    if kind == "SHS":
        props = shs_props(dims[0], dims[1])
        label = f"SHS {dims[0]:.0f}x{dims[1]:.0f}"
        z_eff = props["Zx_mm3"]
        lam = 0.0
    else:
        props = z_props(dims[0], dims[1], dims[2], dims[3])
        label = f"Z{dims[0]:.0f}x{dims[1]:.0f}x{dims[2]:.1f}"
        # Effective modulus: reduce the compression flange per IS 801.
        b_eff, lam = effective_width(props["b_mm"], props["t_mm"], fy_mpa)
        z_eff = props["Zx_mm3"] * (b_eff / props["b_mm"])

    l = span_m
    w_service = (roof_dead_kpa + roof_live_kpa) * spacing_m           # kN/m (gravity)
    w_dead = roof_dead_kpa * spacing_m
    w_wind = abs(wind_roof_kpa) * spacing_m
    # IS 800 Table 4: 1.5(DL+LL) gravity vs 0.9DL+1.5WL reverse (uplift).
    m_grav = 1.5 * w_service * l ** 2 / 8.0
    m_wind = (0.9 * w_dead + 1.5 * w_wind) * l ** 2 / 8.0
    m_design = max(m_grav, m_wind)
    v_design = max(1.5 * w_service, 0.9 * w_dead + 1.5 * w_wind) * l / 2.0
    md = _moment_capacity_knm(z_eff, fy_mpa, gm0)
    vd = props["A_mm2"] / 2.0 * fy_mpa / (math.sqrt(3.0) * gm0) / 1000.0
    # Service deflection uses gravity service load on the gross (Ix) section.
    defl_mm = 5.0 * w_service * (l * 1000.0) ** 4 / (384.0 * E_MPA * props["Ix_mm4"])
    defl_limit_mm = l * 1000.0 / deflection_ratio
    mass_kg_m = props["A_mm2"] * 1e-6 * RHO_STEEL_KG_M3
    u_bend = m_design / max(md, 1e-9)
    u_shear = v_design / max(vd, 1e-9)
    u_defl = defl_mm / max(defl_limit_mm, 1e-9)
    util = max(u_bend, u_shear, u_defl)
    return {
        "family": kind, "label": label,
        "d_mm": props["d_mm"], "t_mm": props["t_mm"],
        "A_mm2": round(props["A_mm2"], 1),
        "Ix_mm4": round(props["Ix_mm4"], 0),
        "Zx_mm3": round(props["Zx_mm3"], 0),
        "Zx_eff_mm3": round(z_eff, 0),
        "buckling_lam": round(lam, 3),
        "Md_kNm": round(md, 2),
        "M_design_kNm": round(m_design, 2),
        "V_design_kN": round(v_design, 2),
        "defl_mm": round(defl_mm, 1),
        "defl_limit_mm": round(defl_limit_mm, 1),
        "util_bend": round(u_bend, 3),
        "util_shear": round(u_shear, 3),
        "util_defl": round(u_defl, 3),
        "util": round(util, 3),
        "mass_kg_m": round(mass_kg_m, 2),
        "mass_kg": round(mass_kg_m * l, 2),
        "passed": util <= 1.0,
    }


def _best(rows: list) -> dict | None:
    passing = [r for r in rows if r["passed"]]
    if not passing:
        return None
    return min(passing, key=lambda r: r["mass_kg"])


def compare(span_m: float, spacing_m: float, roof_dead_kpa: float,
            roof_live_kpa: float, wind_roof_kpa: float,
            fy_shs_mpa: float = 250.0, fy_z_mpa: float = 250.0,
            gm0: float = 1.10, deflection_ratio: float = 180.0,
            cost_rate_per_kg: float = 0.0) -> dict:
    """Rank SHS and Z candidates for one purlin span and compare the lightest."""
    shs_rows = sorted(
        (design_candidate("SHS", s, span_m, spacing_m, roof_dead_kpa, roof_live_kpa,
                          wind_roof_kpa, fy_shs_mpa, gm0, deflection_ratio)
         for s in SHS_SIZES), key=lambda r: r["mass_kg"])
    z_rows = sorted(
        (design_candidate("Z", z, span_m, spacing_m, roof_dead_kpa, roof_live_kpa,
                          wind_roof_kpa, fy_z_mpa, gm0, deflection_ratio)
         for z in Z_SIZES), key=lambda r: r["mass_kg"])
    best_shs = _best(shs_rows)
    best_z = _best(z_rows)

    verdict = "no passing candidate"
    saving_pct = None
    winner = None
    if best_shs and best_z:
        winner = "Z purlin" if best_z["mass_kg"] < best_shs["mass_kg"] else "SHS"
        lighter, heavier = ((best_z, best_shs) if winner == "Z purlin" else (best_shs, best_z))
        saving_pct = round((heavier["mass_kg"] - lighter["mass_kg"]) / heavier["mass_kg"] * 100.0, 1)
        verdict = (f"{winner} is lighter by {saving_pct:.1f}% "
                   f"({lighter['label']} {lighter['mass_kg']:.1f} kg vs "
                   f"{heavier['label']} {heavier['mass_kg']:.1f} kg)")
    elif best_z or best_shs:
        winner = "Z purlin" if best_z else "SHS"
        verdict = f"only {winner} has a passing candidate"

    def _with_cost(row):
        if not row or cost_rate_per_kg <= 0:
            return row
        out = dict(row)
        out["cost"] = round(row["mass_kg"] * cost_rate_per_kg, 2)
        return out

    return {
        "span_m": span_m, "spacing_m": spacing_m,
        "roof_dead_kpa": roof_dead_kpa, "roof_live_kpa": roof_live_kpa,
        "wind_roof_kpa": wind_roof_kpa,
        "fy_shs_mpa": fy_shs_mpa, "fy_z_mpa": fy_z_mpa,
        "gm0": gm0, "deflection_ratio": deflection_ratio,
        "cost_rate_per_kg": cost_rate_per_kg,
        "shs": [_with_cost(r) for r in shs_rows],
        "z": [_with_cost(r) for r in z_rows],
        "best_shs": _with_cost(best_shs),
        "best_z": _with_cost(best_z),
        "winner": winner,
        "saving_pct": saving_pct,
        "verdict": verdict,
        "disclaimer": (
            "SCREENING ONLY. Section properties are derived from mill dimensions by "
            "first principles; cold-formed effective modulus uses the IS 801 / Winter "
            "effective-width reduction. Simplifications: one-way bending, simply "
            "supported span, square corners, no web crippling, no biaxial (gravity + "
            "wind) interaction, and a single gamma_m0. Confirm the selected purlin in "
            "purlin-design software (IS 800 / IS 801) before use."
        ),
    }
