"""Jinalaya (JINLY) — FOOTING / FOUNDATION MODULE (Phase D).

General, self-contained **isolated-footing** sizing + IS 456:2000 ULS checks for
a regular RCC frame, driven by the *service* column reactions and the soil
bearing capacity.  This is the reusable generalisation of the RAJAT-VILLA
edge/corner footing engine (``scripts/generate_edge_footing_designs.py``): it
keeps that engine's proven IS 456 formulas but drops the case-specific FG table
so a footing can be sized for **any** column / reaction.

Geometry (boundary practice, RAJAT-VILLA contract)
--------------------------------------------------
* The column sits on the property line; the pad edge on a **boundary side is
  pinned to the cover** (``OUTER = cover``) and every extra plan dimension grows
  **inward**.  Positions: ``interior`` | ``edge_x`` | ``edge_z`` | ``corner``.
* ``L`` is measured along global **X**, ``B`` along global **Z**.

Loads / eccentricity
--------------------
``load = {"p", "mx", "mz"}`` — ``p`` is the **service column axial** (kN, footing
self-weight is added internally).  ``mz`` (moment about Z) produces the
eccentricity along X; ``mx`` (moment about X) produces the eccentricity along Z.

Checks (IS 456:2000)
--------------------
Service bearing (rigid pad, partial contact — IS 1904 gate ``contact >= 2/3``,
``qmax <= SBC_gross = SBC_net + gamma_s * Df``); punching shear with the reduced
(reduced-perimeter) edge/corner box; one-way shear; flexure limit (``Mu_lim``);
column-base bearing; and bar development length.  Depth then plan dimensions are
grown until every check passes (plan growth is inward only).

All output is deterministic (no timestamps) so it can be diffed and locked down
by tests.

CLI
    python design-projects/rajat-villa/jinalaya/foundation.py                         # built-in demo table
    python design-projects/rajat-villa/jinalaya/foundation.py --reactions r.json      # {"rows": [...]}
    python design-projects/rajat-villa/jinalaya/foundation.py --reactions r.json --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

_POS_ALIAS = {"center": "interior", "centre": "interior", "internal": "interior"}


# ------------------------------------------------------------------- parameters

def default_foundation_params() -> dict:
    """Canonical IS 456 / IS 1904 design parameters (kN, m, N/mm^2)."""
    return {
        "sbc_net_kpa": 150.0,       # net safe bearing capacity
        "founding_depth_m": 1.5,    # Df to underside of pad
        "gamma_soil_kn_m3": 18.0,
        "gamma_concrete_kn_m3": 25.0,
        "gamma_pcc_kn_m3": 24.0,
        "pcc_thickness_m": 0.100,
        "pcc_extension_m": 0.150,
        "cover_m": 0.050,           # bottom cover to footing mesh
        "bar_dia_m": 0.012,         # T12 mesh
        "spacing_max_mm": 200.0,
        "fck": 25.0,
        "fy": 415.0,
        "aspect_max": 2.0,          # max L/B for a constructible pad
        "min_depth_m": 0.150,
        "max_depth_m": 2.0,
        "max_plan_m": 6.0,
        "plan_step_m": 0.025,
        "depth_step_m": 0.025,
        "estimate_depth_m": 1.10,   # D used for the first bearing estimate
        "load_factor": 1.5,         # 1.5(DL+LL)
        "contact_min": 2.0 / 3.0,   # IS 1904:2021 Cl 15
        "pt_min_pct": 0.12,         # IS 456 Cl 34.5.1 min mesh steel
        "tau_bd_t": 2.24,           # N/mm2, M25 / Fe415 tension bond
        "base_bearing_ratio": 0.45,  # 0.45 fck column-base bearing cap
    }


def sbc_gross(params: dict | None = None) -> float:
    """Gross SBC = net SBC + overburden gamma_s * Df (IS 1904:2021 Cl 18)."""
    p = {**default_foundation_params(), **(params or {})}
    return p["sbc_net_kpa"] + p["gamma_soil_kn_m3"] * p["founding_depth_m"]


# ------------------------------------------------------------------- geometry

def projections(L: float, B: float, l: float, b: float, position: str,
                cover: float = 0.050) -> dict:
    """Pad projections (m) for a boundary-pinned pad.

    Returns ``{"xp","zp","xl","xr","zb","zt"}``: ``xp/zp`` are the column-centre
    offsets from the pad centre toward the +X / +Z boundary; ``xl/xr`` are the
    -X / +X side projections, ``zb/zt`` the -Z / +Z side projections.  A boundary
    side is pinned to *cover* and the inward projection takes the rest.
    """
    pos = _POS_ALIAS.get(str(position).lower(), str(position).lower())
    ov = float(cover)
    if pos == "interior":
        xp = zp = 0.0
        xl = xr = (L - l) / 2.0
        zb = zt = (B - b) / 2.0
        return {"xp": xp, "zp": zp, "xl": xl, "xr": xr, "zb": zb, "zt": zt}
    if pos in ("edge_x", "corner"):
        xp = (L / 2.0) - (l / 2.0) - ov
        xr = ov
        xl = L - l - ov
    else:
        xp = 0.0
        xl = xr = (L - l) / 2.0
    if pos in ("edge_z", "corner"):
        zp = (B / 2.0) - (b / 2.0) - ov
        zt = ov
        zb = B - b - ov
    else:
        zp = 0.0
        zb = zt = (B - b) / 2.0
    return {"xp": xp, "zp": zp, "xl": xl, "xr": xr, "zb": zb, "zt": zt}


def self_weight(L: float, B: float, D: float, params: dict | None = None) -> tuple:
    """RC pad + PCC blinding + soil backfill above the pad (kN).

    Returns ``(total, rc, pcc, soil)``.
    """
    p = {**default_foundation_params(), **(params or {})}
    rc = p["gamma_concrete_kn_m3"] * L * B * D
    pcc = (p["gamma_pcc_kn_m3"] * (L + 2 * p["pcc_extension_m"])
           * (B + 2 * p["pcc_extension_m"]) * p["pcc_thickness_m"])
    soil = p["gamma_soil_kn_m3"] * L * B * max(0.0, p["founding_depth_m"] - D)
    return rc + pcc + soil, rc, pcc, soil


# -------------------------------------------------------- bearing pressure

def bearing_pressure(P_total: float, L: float, B: float, e_L: float,
                     e_B: float) -> dict:
    """Rigid-pad service bearing pressure with partial contact.

    ``e_L`` / ``e_B`` are the resultant eccentricities along L (X) and B (Z).
    Inside the kern the pressure is trapezoidal; past it the pad lifts and the
    pressure is triangular with contact length ``3*(L/2 - e)``.
    """
    A = L * B
    qavg = P_total / A
    kern_L = L / 6.0
    kern_B = B / 6.0
    eL = abs(e_L)
    eB = abs(e_B)
    if eL <= kern_L and eB <= kern_B:
        qmax = qavg * (1 + 6 * eL / L + 6 * eB / B)
        qmin = qavg * (1 - 6 * eL / L - 6 * eB / B)
        return {"qmax": qmax, "qmin": qmin, "qavg": qavg, "mode": "trapezoidal",
                "contact_L": L, "contact_B": B, "fraction": 1.0}
    if eL / kern_L >= eB / kern_B:
        cL = max(0.0, 3.0 * (L / 2.0 - eL))
        qmax = 2.0 * P_total / (B * cL) if cL > 0 else 1e9
        cB = B
        frac = cL / L
    else:
        cB = max(0.0, 3.0 * (B / 2.0 - eB))
        qmax = 2.0 * P_total / (L * cB) if cB > 0 else 1e9
        cL = L
        frac = cB / B
    return {"qmax": qmax, "qmin": 0.0, "qavg": qavg, "mode": "triangular",
            "contact_L": cL, "contact_B": cB, "fraction": frac}


# ------------------------------------------------------------ section helpers

TAU_C_TABLE = [
    (0.15, 0.28), (0.25, 0.36), (0.50, 0.48), (0.75, 0.56), (1.00, 0.62),
    (1.25, 0.67), (1.50, 0.72), (1.75, 0.75), (2.00, 0.79), (2.50, 0.82),
    (3.00, 0.82),
]


def tau_c(pt_pct: float) -> float:
    """Concrete shear strength tau_c (N/mm^2, M25) — IS 456 Table 19."""
    if pt_pct <= TAU_C_TABLE[0][0]:
        return TAU_C_TABLE[0][1]
    for i in range(len(TAU_C_TABLE) - 1):
        p1, t1 = TAU_C_TABLE[i]
        p2, t2 = TAU_C_TABLE[i + 1]
        if p1 <= pt_pct <= p2:
            return t1 + (t2 - t1) * (pt_pct - p1) / (p2 - p1)
    return TAU_C_TABLE[-1][1]


def ast_flex(Mu_kNm: float, b_m: float, d_m: float,
             params: dict | None = None) -> float:
    """Singly-reinforced Ast (mm^2). IS 456 Cl G-1.1. Returns 1e9 if impossible."""
    p = {**default_foundation_params(), **(params or {})}
    b = b_m * 1000.0
    d = d_m * 1000.0
    Mu = Mu_kNm * 1e6
    if Mu <= 0:
        return 0.0
    a2 = (0.87 * p["fy"]) ** 2 / (p["fck"] * b)
    a1 = -0.87 * p["fy"] * d
    disc = a1 * a1 - 4 * a2 * Mu
    if disc < 0:
        return 1e9
    return (-a1 - math.sqrt(disc)) / (2 * a2)


def balanced_moment(b_m: float, d_m: float, params: dict | None = None) -> float:
    """Mu,lim for a singly-reinforced section (kNm). IS 456 Annex G."""
    p = {**default_foundation_params(), **(params or {})}
    k = 0.479  # xu,max/d for Fe415
    r = 0.36 * p["fck"] * k * (1 - 0.42 * k)
    return r * (b_m * 1000.0) * (d_m * 1000.0) ** 2 / 1e6


def select_mesh(Ast_req_mm2: float, width_m: float,
                params: dict | None = None) -> tuple:
    """Pick ``bar_dia_m`` bars at spacing <= ``spacing_max_mm``.

    Returns ``(n, Ast_prov_mm2, spacing_mm)``.
    """
    p = {**default_foundation_params(), **(params or {})}
    area = math.pi * (p["bar_dia_m"] * 1000.0) ** 2 / 4.0
    n_min = max(2, math.ceil(Ast_req_mm2 / area))
    avail = (width_m - 2 * p["cover_m"]) * 1000.0
    n_spc = 2 + math.ceil(avail / p["spacing_max_mm"])
    n = max(n_min, n_spc)
    spc = avail / (n - 1) if n > 1 else avail
    spc = max(75.0, min(p["spacing_max_mm"], spc))
    return n, n * area, spc


def dev_length_mm(params: dict | None = None) -> float:
    """Tension development length Ld (mm). IS 456 Cl 26.2.1."""
    p = {**default_foundation_params(), **(params or {})}
    return 0.87 * p["fy"] * (p["bar_dia_m"] * 1000.0) / (4 * p["tau_bd_t"])


def punch_perimeter(l: float, b: float, d: float, proj: dict) -> tuple:
    """Reduced punching perimeter (IS 456 Cl 31.6.2) for a pad with *proj*.

    Returns ``(perimeter, box_l, box_b)`` where the box is the critical
    rectangle the shear force must be taken over.
    """
    half = d / 2.0
    ax = (min(half, max(0.0, proj["xl"])), min(half, max(0.0, proj["xr"])))
    az = (min(half, max(0.0, proj["zb"])), min(half, max(0.0, proj["zt"])))
    n_x = (proj["xl"] >= half) + (proj["xr"] >= half)
    n_z = (proj["zb"] >= half) + (proj["zt"] >= half)
    per = n_x * (b + az[0] + az[1]) + n_z * (l + ax[0] + ax[1])
    return per, l + ax[0] + ax[1], b + az[0] + az[1]


# ------------------------------------------------------------------ evaluation

def check_isolated(L: float, B: float, D: float, column: dict, load: dict,
                   position: str = "interior",
                   params: dict | None = None) -> dict:
    """Full service + ULS check record for a pad of size ``L x B x D``."""
    p = {**default_foundation_params(), **(params or {})}
    l = float(column.get("l", 0.30))
    b = float(column.get("b", column.get("l", 0.30)))
    P1 = float(load.get("p", 0.0))
    mx = float(load.get("mx", 0.0))
    mz = float(load.get("mz", 0.0))
    pos = _POS_ALIAS.get(str(position).lower(), str(position).lower())

    proj = projections(L, B, l, b, pos, p["cover_m"])
    Sw, rc, pcc, soil = self_weight(L, B, D, p)
    Ptot = P1 + Sw
    e_L = proj["xp"] + (mz / Ptot if Ptot else 0.0)
    e_B = proj["zp"] + (mx / Ptot if Ptot else 0.0)
    bp = bearing_pressure(Ptot, L, B, e_L, e_B)
    sbc_g = sbc_gross(p)

    d = D - p["cover_m"] - p["bar_dia_m"] / 2.0
    lf = p["load_factor"]
    qu = lf * bp["qmax"]

    # punching shear (reduced perimeter)
    per, box_l, box_b = punch_perimeter(l, b, d, proj)
    Vp = qu * max(0.0, L * B - box_l * box_b)
    tau_p = Vp / (per * d) if per * d > 0 else 1e9
    beta_c = min(b, l) / max(b, l)
    ks = min(1.0, 0.5 + beta_c)
    tau_p_all = ks * 0.25 * math.sqrt(p["fck"]) * 1000.0
    punch_ok = tau_p <= tau_p_all

    # flexure (two directions) + one-way shear
    cant_x = max(proj["xl"], proj["xr"])
    cant_z = max(proj["zb"], proj["zt"])
    Mux = 0.5 * qu * B * cant_x ** 2
    Muz = 0.5 * qu * L * cant_z ** 2
    Ast_x = max(ast_flex(Mux, B, d, p), p["pt_min_pct"] / 100.0 * B * D * 1e6)
    Ast_z = max(ast_flex(Muz, L, d, p), p["pt_min_pct"] / 100.0 * L * D * 1e6)
    pt_x = 100.0 * Ast_x / (B * 1000.0 * d * 1000.0)
    pt_z = 100.0 * Ast_z / (L * 1000.0 * d * 1000.0)
    V1x = qu * B * max(0.0, cant_x - d)
    V1z = qu * L * max(0.0, cant_z - d)
    tau_1x = V1x / (B * d) if d > 0 else 1e9
    tau_1z = V1z / (L * d) if d > 0 else 1e9
    oneway_ok = (tau_1x <= tau_c(pt_x) * 1000.0
                 and tau_1z <= tau_c(pt_z) * 1000.0)
    lim_ok = (Mux <= balanced_moment(B, d, p)
              and Muz <= balanced_moment(L, d, p))

    # column-base bearing (IS 456 Cl 34.4)
    A1 = min((l + 4 * D) * (b + 4 * D), L * B)
    ratio = min(2.0, math.sqrt(A1 / (l * b)))
    brg_ok = (lf * P1) / (l * b) <= p["base_bearing_ratio"] * p["fck"] * ratio * 1000.0

    # bar development past the column face
    Ld = dev_length_mm(p)
    dev_ok = ((cant_x * 1000.0 - p["cover_m"] * 1000.0) >= Ld
              and (cant_z * 1000.0 - p["cover_m"] * 1000.0) >= Ld)

    bearing_ok = (bp["fraction"] >= p["contact_min"] - 1e-9
                  and bp["qmax"] <= sbc_g + 1e-6)

    n_x, prov_x, spc_x = select_mesh(Ast_x, B, p)
    n_z, prov_z, spc_z = select_mesh(Ast_z, L, p)

    checks = {
        "bearing_contact": bearing_ok,
        "punching": punch_ok,
        "one_way_shear": oneway_ok,
        "flexure_limit": lim_ok,
        "column_bearing": brg_ok,
        "development": dev_ok,
    }
    return {
        "position": pos,
        "L": round(L, 3), "B": round(B, 3), "D": round(D, 3),
        "plan_area_m2": round(L * B, 4),
        "aspect": round(max(L, B) / min(L, B), 3),
        "projections": {k: round(v, 4) for k, v in proj.items()},
        "service": {
            "p_column_kN": round(P1, 3),
            "self_weight_kN": round(Sw, 3),
            "p_total_kN": round(Ptot, 3),
            "e_L_m": round(e_L, 4), "e_B_m": round(e_B, 4),
            "qmax_kpa": round(bp["qmax"], 2), "qmin_kpa": round(bp["qmin"], 2),
            "qavg_kpa": round(bp["qavg"], 2),
            "contact_fraction": round(bp["fraction"], 3),
            "mode": bp["mode"],
            "sbc_gross_kpa": round(sbc_g, 2),
            "utilisation": round(bp["qmax"] / sbc_g, 3) if sbc_g else None,
        },
        "uls": {
            "qu_kpa": round(qu, 2),
            "Mux_kNm": round(Mux, 2), "Muz_kNm": round(Muz, 2),
            "tau_punch_Nmm2": round(tau_p, 3),
            "tau_punch_allow_Nmm2": round(tau_p_all, 3),
            "Mu_lim_B_kNm": round(balanced_moment(B, d, p), 2),
            "Mu_lim_L_kNm": round(balanced_moment(L, d, p), 2),
            "tau_1way_x_Nmm2": round(tau_1x, 3),
            "tau_1way_z_Nmm2": round(tau_1z, 3),
            "col_base_kpa": round((lf * P1) / (l * b), 2),
            "Ld_mm": round(Ld, 1),
        },
        "reinforcement": {
            "Ast_x_mm2": round(Ast_x, 1), "Ast_z_mm2": round(Ast_z, 1),
            "n_bars_x": n_x, "n_bars_z": n_z,
            "spacing_x_mm": round(spc_x, 1), "spacing_z_mm": round(spc_z, 1),
            "bar_dia_mm": round(p["bar_dia_m"] * 1000.0, 1),
        },
        "checks": checks,
        "ok": all(checks.values()),
    }


# ------------------------------------------------------------------- sizing

def _grid(lo: float, hi: float, step: float) -> list:
    n = int(round((hi - lo) / step))
    return [round(lo + i * step, 3) for i in range(max(0, n) + 1)]


def size_isolated(column: dict, load: dict, position: str = "interior",
                  params: dict | None = None) -> dict:
    """Size the smallest constructible pad and return the full check record.

    See :func:`check_isolated` for the returned shape; a ``"note"`` key is added
    when no constructible pad satisfies every check.
    """
    p = {**default_foundation_params(), **(params or {})}
    l = float(column.get("l", 0.30))
    b = float(column.get("b", column.get("l", 0.30)))
    pos = _POS_ALIAS.get(str(position).lower(), str(position).lower())
    cover = p["cover_m"]
    step = p["plan_step_m"]

    Lmin = l + (2 * cover if pos in ("edge_x", "corner") else 0.0) + 0.40
    Bmin = b + (2 * cover if pos in ("edge_z", "corner") else 0.0) + 0.40
    D0 = max(p["min_depth_m"], p["estimate_depth_m"])
    maxp = p["max_plan_m"]

    best = None
    for L in _grid(Lmin, maxp, step):
        for B in _grid(Bmin, maxp, step):
            if max(L, B) / min(L, B) > p["aspect_max"]:
                continue
            rec = check_isolated(L, B, D0, column, load, pos, p)
            svc = rec["service"]
            if svc["contact_fraction"] < p["contact_min"] - 1e-6:
                continue
            if svc["qmax_kpa"] > svc["sbc_gross_kpa"] + 1e-6:
                continue
            if not rec["checks"]["punching"]:
                continue
            key = (round(L * B, 3), round(max(L, B) / min(L, B), 3))
            if best is None or key < best[0]:
                best = (key, L, B)

    if best is None:
        rec = check_isolated(maxp, maxp, D0, column, load, pos, p)
        rec["note"] = ("no constructible isolated pad found within plan/aspect "
                       "limits — consider a combined footing or raft")
        return rec

    L, B = best[1], best[2]
    # Converge upward from the minimum practical depth so the pad is not
    # over-deep: the plan search used D0 only as a conservative bearing
    # estimate, not as the design depth.
    L, B, D = _converge(L, B, p["min_depth_m"], column, load, pos, p)
    rec = check_isolated(L, B, D, column, load, pos, p)
    if not rec["ok"]:
        rec["note"] = ("plan/depth growth hit the practical limit before every "
                       "check passed — review load or consider combined/raft")
    return rec


def _converge(L: float, B: float, D: float, column: dict, load: dict,
              pos: str, p: dict) -> tuple:
    """Grow D, then the governing plan dimension, until every check passes."""
    l = float(column.get("l", 0.30))
    b = float(column.get("b", column.get("l", 0.30)))
    step = p["plan_step_m"]
    dstep = p["depth_step_m"]
    for _ in range(400):
        rec = check_isolated(L, B, D, column, load, pos, p)
        chk = rec["checks"]
        if rec["ok"]:
            return L, B, D
        proj = rec["projections"]
        cant_x = max(proj["xl"], proj["xr"])
        cant_z = max(proj["zb"], proj["zt"])
        if not chk["development"]:
            if cant_x <= cant_z:
                L = round(L + step, 3)
            else:
                B = round(B + step, 3)
        elif not chk["bearing_contact"]:
            if L <= B:
                L = round(L + step, 3)
            else:
                B = round(B + step, 3)
        else:
            # strength / bearing checks -> depth first, then widen
            D = round(D + dstep, 3)
            if D > p["max_depth_m"]:
                D = p["max_depth_m"]
                if cant_x >= cant_z:
                    B = round(B + step, 3)
                else:
                    L = round(L + step, 3)
        if max(L, B) / min(L, B) > p["aspect_max"]:
            if L > B:
                B = round(B + step, 3)
            else:
                L = round(L + step, 3)
        if L > p["max_plan_m"] or B > p["max_plan_m"]:
            return min(L, p["max_plan_m"]), min(B, p["max_plan_m"]), D
    return L, B, D


# -------------------------------------------------------------------------- CLI

_DEMO_ROWS = [
    {"mark": "F-int", "l": 0.30, "b": 0.60, "p": 900.0, "mx": 30.0,
     "mz": 15.0, "position": "interior"},
    {"mark": "F-edge", "l": 0.30, "b": 0.60, "p": 750.0, "mx": 25.0,
     "mz": 18.0, "position": "edge_x"},
    {"mark": "F-corner", "l": 0.30, "b": 0.45, "p": 450.0, "mx": 20.0,
     "mz": 12.0, "position": "corner"},
]


def design_rows(rows: list, params: dict | None = None) -> list:
    """Design every reaction row; returns the records with the ``mark`` added."""
    out = []
    for row in rows:
        col = {"l": row.get("l", 0.30), "b": row.get("b", row.get("l", 0.30))}
        load = {"p": row.get("p", 0.0), "mx": row.get("mx", 0.0),
                "mz": row.get("mz", 0.0)}
        rec = size_isolated(col, load, row.get("position", "interior"), params)
        rec["mark"] = row.get("mark", "")
        out.append(rec)
    return out


def _print_table(records: list) -> None:
    print(f"{'MARK':<10} {'POS':<8} {'L':>7} {'B':>7} {'D':>7} "
          f"{'qmax':>8} {'SBC':>7} {'CONT':>5}  OK")
    for r in records:
        s = r["service"]
        print(f"{r['mark']:<10} {r['position']:<8} {r['L']:>7.3f} {r['B']:>7.3f} "
              f"{r['D']:>7.3f} {s['qmax_kpa']:>8.1f} {s['sbc_gross_kpa']:>7.1f} "
              f"{s['contact_fraction']:>5.2f}  {'OK' if r['ok'] else 'FAIL'}")


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reactions", type=Path,
                    help='JSON {"rows": [...]} of column reactions')
    ap.add_argument("--json", action="store_true", help="emit JSON records")
    args = ap.parse_args(argv)

    rows = _DEMO_ROWS
    if args.reactions:
        data = json.loads(args.reactions.read_text(encoding="utf-8"))
        rows = data["rows"] if isinstance(data, dict) else data

    records = design_rows(rows)
    if args.json:
        print(json.dumps(records, indent=2))
    else:
        _print_table(records)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
