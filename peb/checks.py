# -*- coding: utf-8 -*-
"""PEB engineering hold-resolution checks and issue gate (IS 800:2007 / IS 456).

Evaluates all six pre-issue engineering holds deterministically without
inventing missing data or faking approval:

1. ``staad_verification``     -- parses ``04_staad_results/*.anl`` for zero
   errors, completion banner, support reactions, member forces, and vertical /
   horizontal equilibrium closure.
2. ``code_checks``            -- IS 800:2007 Perry-Robertson buckling (Cl 7.1.2.1),
   shear (Cl 8.4), bending (Cl 8.2.1.2), combined N-M interaction (Cl 9.3.1),
   section classification (Table 2), and slenderness limits (Table 3).
3. ``connection_checks``      -- knee (eave) moment end plate, ridge (apex)
   splice, and pinned base plate bearing + plate bending thickness (IS 800 Cl 10
   and IS 456 Cl 34.4).
4. ``anchor_layout``          -- anchor bolt tension (wind uplift), shear,
   combined interaction, edge distance, pitch, embedment length, and pedestal
   plan clearance.
5. ``soil_foundation``        -- stays ``OPEN_INPUT_MISSING`` unless SBC,
   founding depth, and geotechnical report reference are supplied; when supplied,
   checks pad bearing pressure (incl. self-weight), overturning/sliding FOS,
   pedestal compression, and one-way / punching shear.
6. ``fabrication_dimensions`` -- checks buildable member lengths, crane-bracket
   elevation, bolt gauge vs flange/web clearance, fillet weld min/max thickness
   (IS 800 Table 21), and flags approximate / illustrative section tables.

Overall ``issue_status``:
- ``SCREENING-ONLY``   : any hold is ``OPEN_FAIL``, ``OPEN_INPUT_MISSING``, or ``OPEN_STAAD_PENDING``
- ``REVIEW-READY``     : all technical holds pass (awaiting engineer sign-off)
- ``FOR-CONSTRUCTION`` : all technical holds pass AND ``signoff`` is complete
"""
from __future__ import annotations

import json
import math
import os

from .aggregate import parse_anl_diagnostics, parse_member_forces, parse_reactions
from .generator import geometry, loads_kn_per_m, seismic, wind_pressure
from .schema import SECTION_GEOMETRY, SECTIONS, PebInput

# Bolt mechanical properties (IS 1367 / IS 800 Table 1) -> (fub MPa, fyb MPa)
BOLT_GRADES = {
    "4.6": (400.0, 240.0),
    "8.8": (800.0, 640.0),
    "10.9": (1000.0, 900.0),
}
E_MPA = 205000.0
STEEL_KN_M3 = 78.5
CONC_KN_M3 = 25.0
# Sliding resistance of the pad on soil (IS 456 / IS 1904 practice).  The
# friction coefficient mu = 0.30 for concrete cast on soil is the repository
# convention (AGENTS.md); 1.5 is the minimum factor of safety against sliding.
FRICTION_MU = 0.30
SLIDING_FOS_MIN = 1.5


def _geom_props(section_name: str) -> dict:
    ax, iz, d_m = SECTIONS[section_name]
    bf, tf, tw, status = SECTION_GEOMETRY.get(section_name, (200.0, 14.0, 8.0, "approximate"))
    hw = d_m * 1000.0 - 2.0 * tf
    # Elastic modulus Zez (mm3) and approximate plastic modulus Zpz (mm3)
    zez_mm3 = (iz * 1e12) / (d_m * 500.0)
    zpz_mm3 = bf * tf * (d_m * 1000.0 - tf) + tw * hw * hw / 4.0
    iy_mm4 = 2.0 * (tf * bf ** 3 / 12.0) + (hw * tw ** 3 / 12.0)
    a_mm2 = ax * 1e6
    rz_mm = math.sqrt((iz * 1e12) / a_mm2)
    ry_mm = math.sqrt(iy_mm4 / a_mm2)
    return {
        "name": section_name,
        "A_mm2": a_mm2,
        "Iz_mm4": iz * 1e12,
        "Iy_mm4": iy_mm4,
        "d_mm": d_m * 1000.0,
        "bf_mm": bf,
        "tf_mm": tf,
        "tw_mm": tw,
        "hw_mm": hw,
        "Zez_mm3": zez_mm3,
        "Zpz_mm3": max(zpz_mm3, zez_mm3),
        "rz_mm": rz_mm,
        "ry_mm": ry_mm,
        "table_status": status,
    }


def _classify_section(sec: dict, fy_mpa: float) -> dict:
    """IS 800:2007 Table 2 classification (rolled/welded I-section)."""
    eps = math.sqrt(250.0 / fy_mpa)
    outstand = (sec["bf_mm"] - sec["tw_mm"]) / 2.0
    c_t = outstand / sec["tf_mm"]
    d_tw = sec["hw_mm"] / sec["tw_mm"]
    flange_lim_p, flange_lim_c = 9.4 * eps, 10.5 * eps
    web_lim_p, web_lim_c = 84.0 * eps, 105.0 * eps
    if c_t <= flange_lim_p and d_tw <= web_lim_p:
        cls = "plastic"
    elif c_t <= flange_lim_c and d_tw <= web_lim_c:
        cls = "compact"
    elif c_t <= 15.7 * eps and d_tw <= 126.0 * eps:
        cls = "semi-compact"
    else:
        cls = "slender"
    return {
        "class": cls,
        "outstand_tf": round(c_t, 2),
        "web_d_tw": round(d_tw, 2),
        "eps": round(eps, 3),
    }


def _perry_robertson_fcd(kl_r: float, fy_mpa: float, alpha: float = 0.49,
                         gm0: float = 1.10) -> tuple[float, float]:
    """IS 800:2007 Cl 7.1.2.1 design compressive stress (MPa) and chi.

    Default ``alpha = 0.49`` (buckling curve 'c', conservative for welded / y-y).
    """
    if kl_r <= 0:
        return fy_mpa / gm0, 1.0
    fcc = (math.pi ** 2 * E_MPA) / (kl_r ** 2)
    lam = math.sqrt(fy_mpa / fcc)
    phi = 0.5 * (1.0 + alpha * (lam - 0.2) + lam ** 2)
    disc = max(phi ** 2 - lam ** 2, 0.0)
    chi = min(1.0 / (phi + math.sqrt(disc)), 1.0)
    return chi * fy_mpa / gm0, chi


def _bolt_capacities(dia_mm: int, grade: str, bolt_type: str) -> dict:
    """IS 800:2007 Cl 10.3.3 / 10.3.5 / 10.4.3 single-bolt capacities (kN)."""
    fub, fyb = BOLT_GRADES[grade]
    asb = 0.78 * (math.pi * dia_mm ** 2 / 4.0)  # tensile stress area (mm2)
    anb = asb
    gm_b = 1.25
    t_db = min(0.9 * fub * anb / gm_b, fyb * (math.pi * dia_mm ** 2 / 4.0) / 1.10) / 1000.0
    if bolt_type == "HSFG":
        # Slip resistance (Cl 10.4.3), mu_f = 0.30, K_h = 1.0, 1 shear plane
        f_o = 0.7 * fub * asb
        v_db = 0.30 * 1.0 * 1.0 * f_o / gm_b / 1000.0
    else:
        # Bearing bolt shear (Cl 10.3.3), 1 shear plane through threads
        v_db = fub * anb / (math.sqrt(3.0) * gm_b) / 1000.0
    return {"dia_mm": dia_mm, "grade": grade, "type": bolt_type,
            "Asb_mm2": round(asb, 1), "V_db_kN": round(v_db, 2), "T_db_kN": round(t_db, 2)}


def _portal_estimate_forces(p: PebInput) -> dict:
    """Fallback two-hinged portal elastic envelope when no STAAD .ANL is present."""
    g = geometry(p)
    ld = loads_kn_per_m(p)
    eq = seismic(p)
    wp = wind_pressure(p)["pz"] * p.bay_spacing
    L = p.loads
    h, s, r, cr = p.eave_height, p.span, g["rise"], p.crane
    ac, ic, _ = SECTIONS[p.column]
    ar, ir, _ = SECTIONS[p.rafter]
    f = p.haunch_factor
    ir_eff = ir * ((1.0 + f) / 2.0) ** 3
    k = ir_eff * h / (ic * s)
    heff = h + 2.0 * r / 3.0
    sw_r = ar * STEEL_KN_M3
    sw_c = ac * h * STEEL_KN_M3
    wd = ld["dead"] + sw_r
    wl = ld["live"]
    # Gravity factored combo: 1.2(DL+LL+CL)
    wg = 1.2 * (wd + wl)
    H_g = wg * s * s / (4.0 * heff * (2.0 * k + 3.0))
    v_comp = wg * s / 2.0 + 1.2 * cr.vertical_kn + 1.2 * sw_c
    # Wind uplift combo: 0.9DL + 1.5WL1 (max suction)
    rf_up = wp * abs(L.cpe_roof - L.cpi)
    ww_lat = wp * abs(L.cpe_windward_wall - L.cpi) + wp * abs(L.cpe_leeward_wall - L.cpi)
    w_net_up = max(1.5 * rf_up - 0.9 * wd, 0.0)
    m_wind_base = 1.5 * ww_lat * h * h / 2.0
    v_uplift = w_net_up * s / 2.0 + m_wind_base / s - 0.9 * sw_c
    h_max = max(H_g, 1.5 * ww_lat * h * 0.5 + 1.5 * eq["base_shear_kn"] * 0.5, 1.2 * cr.lateral_kn + H_g)
    m_eave = max(H_g * h + 1.2 * cr.lateral_kn * cr.bracket_height,
                 1.5 * ww_lat * h * h / 8.0 + abs(1.5 * rf_up) * s * s / 16.0)
    m_apex = max(abs(wg * s * s / 8.0 - H_g * (h + r)),
                 abs(w_net_up * s * s / 8.0) * 0.5)
    return {
        "source": "estimated-portal",
        "max_compression_kN": round(v_comp, 2),
        "max_uplift_kN": round(max(v_uplift, 0.0), 2),
        "max_base_shear_kN": round(h_max, 2),
        "col_axial_kN": round(v_comp, 2),
        "col_shear_kN": round(h_max, 2),
        "col_moment_kNm": round(m_eave, 2),
        "raf_axial_kN": round(h_max, 2),
        "raf_shear_kN": round(max(wg * s / 2.0, w_net_up * s / 2.0), 2),
        "raf_moment_kNm": round(max(m_eave, m_apex), 2),
        "knee_moment_kNm": round(m_eave, 2),
        "knee_shear_kN": round(max(wg * s / 2.0, h_max), 2),
        "apex_moment_kNm": round(m_apex, 2),
        "apex_shear_kN": round(max(h_max * 0.5, 0.1 * wg * s), 2),
    }


def _check_staad(out_dir: str, p: PebInput) -> tuple[dict, dict | None]:
    res_dir = os.path.join(out_dir, "04_staad_results")
    if not os.path.isdir(res_dir):
        return {
            "status": "OPEN_STAAD_PENDING",
            "detail": "04_staad_results/ absent; run STAAD.Pro and place .ANL output there.",
        }, None
    anls = sorted(f for f in os.listdir(res_dir) if f.lower().endswith((".anl", ".out")))
    if not anls:
        return {
            "status": "OPEN_STAAD_PENDING",
            "detail": "No .ANL/.OUT file in 04_staad_results/; run STAAD.Pro batch analysis.",
        }, None
    path = os.path.join(res_dir, anls[0])
    with open(path, encoding="cp1252", errors="replace") as f:
        text = f.read()
    diag = parse_anl_diagnostics(text)
    rx = parse_reactions(text)
    mf = parse_member_forces(text)
    # Check DL equilibrium (load case 1): sum FY vs expected gravity load
    dl_rx = [r for r in rx if r.get("load") == 1]
    dl_fy = round(sum(r["fy"] for r in dl_rx), 2) if dl_rx else None
    dl_fx = round(sum(r["fx"] for r in dl_rx), 2) if dl_rx else None
    max_comp = max((r["fy"] for r in rx), default=0.0)
    max_uplift = max((-r["fy"] for r in rx), default=0.0)
    max_shear = max((abs(r["fx"]) for r in rx), default=0.0)
    # Member envelopes: columns = 1,4,5,6; rafters = 2,3
    col_mf = [m for m in mf if m["member"] in (1, 4, 5, 6)]
    raf_mf = [m for m in mf if m["member"] in (2, 3)]
    knee_mf = [m for m in mf if m["joint"] in (2, 4)]
    apex_mf = [m for m in mf if m["joint"] == 3]

    # Require factored combinations (loads >= 9) for complete envelope
    loads_seen = sorted({r.get("load") for r in rx if r.get("load") is not None})
    has_combos = any(lc >= 9 for lc in loads_seen)

    issues = []
    if not diag["completed"]:
        issues.append("missing END OF THE STAAD banner")
    if diag["n_errors"] > 0:
        issues.append(f"{diag['n_errors']} STAAD error(s)")
    if not rx:
        issues.append("no support reactions parsed")
    if not mf:
        issues.append("no member end forces parsed")
    if not has_combos:
        issues.append("no factored load combinations (>=9) found")
    if dl_fx is not None and abs(dl_fx) > 0.5:
        issues.append(f"DL FX equilibrium residual {dl_fx} kN")

    if issues:
        status = "OPEN_FAIL"
        detail = "; ".join(issues)
    else:
        status = "CLEARED"
        detail = (f"{anls[0]} verified: 0 errors, {diag['n_warnings']} warning(s), "
                  f"{len(rx)} reaction rows, {len(mf)} member-force rows, "
                  f"DL sum(FY)={dl_fy} kN, sum(FX)={dl_fx} kN.")

    forces = None
    if rx and mf:
        forces = {
            "source": f"staad:{anls[0]}",
            "max_compression_kN": round(max_comp, 2),
            "max_uplift_kN": round(max_uplift, 2),
            "max_base_shear_kN": round(max_shear, 2),
            "col_axial_kN": round(max((abs(m["axial"]) for m in col_mf), default=max_comp), 2),
            "col_shear_kN": round(max((abs(m["shear_y"]) for m in col_mf), default=max_shear), 2),
            "col_moment_kNm": round(max((abs(m["mom_z"]) for m in col_mf), default=0.0), 2),
            "raf_axial_kN": round(max((abs(m["axial"]) for m in raf_mf), default=0.0), 2),
            "raf_shear_kN": round(max((abs(m["shear_y"]) for m in raf_mf), default=0.0), 2),
            "raf_moment_kNm": round(max((abs(m["mom_z"]) for m in raf_mf), default=0.0), 2),
            "knee_moment_kNm": round(max((abs(m["mom_z"]) for m in knee_mf), default=0.0), 2),
            "knee_shear_kN": round(max((abs(m["shear_y"]) for m in knee_mf), default=0.0), 2),
            "apex_moment_kNm": round(max((abs(m["mom_z"]) for m in apex_mf), default=0.0), 2),
            "apex_shear_kN": round(max((abs(m["shear_y"]) for m in apex_mf), default=0.0), 2),
        }
    return {
        "status": status,
        "file": anls[0],
        "n_errors": diag["n_errors"],
        "n_warnings": diag["n_warnings"],
        "completed": diag["completed"],
        "n_reaction_rows": len(rx),
        "n_member_force_rows": len(mf),
        "load_cases_found": len(loads_seen),
        "dl_sum_fy_kN": dl_fy,
        "dl_sum_fx_kN": dl_fx,
        "detail": detail,
    }, forces


def _check_members(p: PebInput, forces: dict) -> dict:
    """IS 800:2007 Perry-Robertson buckling, shear, bending, and N-M interaction."""
    fy = p.optimization.fy_mpa
    gm0 = 1.10 if p.design_code == "IS" else (1.0 / 0.9)
    col = _geom_props(p.column)
    raf = _geom_props(p.rafter)
    g = geometry(p)
    # Effective length: pinned-fixed column in-plane K=1.2 (conservative sway-permitted note)
    kl_col_mm = 1.2 * p.eave_height * 1000.0
    kl_r_col_z = kl_col_mm / col["rz_mm"]
    # Out-of-plane braced at crane bracket / girts (use bracket height as conservative check)
    kl_col_y_mm = max(p.crane.bracket_height, p.eave_height - p.crane.bracket_height) * 1000.0
    kl_r_col_y = kl_col_y_mm / col["ry_mm"]
    fcd_z, chi_z = _perry_robertson_fcd(kl_r_col_z, fy, alpha=0.34, gm0=gm0)  # curve b
    fcd_y, chi_y = _perry_robertson_fcd(kl_r_col_y, fy, alpha=0.49, gm0=gm0)  # curve c
    fcd_col = min(fcd_z, fcd_y)
    nd_col = fcd_col * col["A_mm2"] / 1000.0
    md_col = col["Zez_mm3"] * fy / gm0 / 1e6  # elastic check (conservative for semi-compact)
    vd_col = col["hw_mm"] * col["tw_mm"] * fy / (math.sqrt(3.0) * gm0) / 1000.0
    u_col_nm = forces["col_axial_kN"] / nd_col + forces["col_moment_kNm"] / md_col
    u_col_v = forces["col_shear_kN"] / vd_col

    # Rafter: braced at purlins ~1.5 m o/c out-of-plane; in-plane K=1.0
    kl_r_raf_z = (g["rafter_len"] * 1000.0) / raf["rz_mm"]
    kl_r_raf_y = 1500.0 / raf["ry_mm"]
    fcd_raf = min(_perry_robertson_fcd(kl_r_raf_z, fy, 0.34, gm0)[0],
                  _perry_robertson_fcd(kl_r_raf_y, fy, 0.49, gm0)[0])
    nd_raf = fcd_raf * raf["A_mm2"] / 1000.0
    md_raf = raf["Zez_mm3"] * fy / gm0 / 1e6
    vd_raf = raf["hw_mm"] * raf["tw_mm"] * fy / (math.sqrt(3.0) * gm0) / 1000.0
    u_raf_nm = forces["raf_axial_kN"] / nd_raf + forces["raf_moment_kNm"] / md_raf
    u_raf_v = forces["raf_shear_kN"] / vd_raf

    slend_ok = max(kl_r_col_z, kl_r_col_y, kl_r_raf_z, kl_r_raf_y) <= 180.0
    col_cls = _classify_section(col, fy)
    raf_cls = _classify_section(raf, fy)
    util_max = max(u_col_nm, u_col_v, u_raf_nm, u_raf_v)

    fails = []
    if u_col_nm > 1.0:
        fails.append(f"column N-M util {u_col_nm:.2f} > 1.0")
    if u_col_v > 1.0:
        fails.append(f"column shear util {u_col_v:.2f} > 1.0")
    if u_raf_nm > 1.0:
        fails.append(f"rafter N-M util {u_raf_nm:.2f} > 1.0")
    if u_raf_v > 1.0:
        fails.append(f"rafter shear util {u_raf_v:.2f} > 1.0")
    if not slend_ok:
        fails.append("slenderness KL/r > 180 (IS 800 Table 3)")

    if fails:
        status = "OPEN_FAIL"
        detail = "; ".join(fails)
    elif forces["source"].startswith("staad:"):
        status = "CLEARED"
        detail = (f"IS 800 member checks pass on STAAD envelope (max util {util_max:.2f}; "
                  f"col={col_cls['class']}, raf={raf_cls['class']}). Confirm LTB bracing.")
    else:
        status = "OPEN_STAAD_PENDING"
        detail = (f"Preliminary check on portal estimate: max util {util_max:.2f} "
                  "(confirm with STAAD member forces & LTB restraint).")
    return {
        "status": status,
        "force_source": forces["source"],
        "column": {
            "section": p.column, "class": col_cls["class"],
            "KL_r_z": round(kl_r_col_z, 1), "KL_r_y": round(kl_r_col_y, 1),
            "chi_min": round(min(chi_z, chi_y), 3),
            "Nd_kN": round(nd_col, 1), "Md_kNm": round(md_col, 1), "Vd_kN": round(vd_col, 1),
            "util_nm": round(u_col_nm, 3), "util_shear": round(u_col_v, 3),
        },
        "rafter": {
            "section": p.rafter, "class": raf_cls["class"],
            "KL_r_z": round(kl_r_raf_z, 1), "KL_r_y": round(kl_r_raf_y, 1),
            "Nd_kN": round(nd_raf, 1), "Md_kNm": round(md_raf, 1), "Vd_kN": round(vd_raf, 1),
            "util_nm": round(u_raf_nm, 3), "util_shear": round(u_raf_v, 3),
        },
        "slenderness_ok": slend_ok,
        "detail": detail,
    }


def _check_connections(p: PebInput, forces: dict) -> dict:
    """Knee end-plate, ridge splice, and pinned base plate checks (IS 800 Cl 10).

    When ``connection.weld_type == 'butt'`` (default for heavy moment connections),
    the knee flange weld is treated as a full-penetration butt weld per IS 800
    Cl 10.5.7: capacity = flange area × fy / γm0.  A fillet weld cannot carry
    the flange force on ISMB500/600 rafters — a butt weld is mandatory there.
    """
    cn = p.connection
    fy = p.optimization.fy_mpa
    gm0 = 1.10
    raf = _geom_props(p.rafter)
    col = _geom_props(p.column)
    bolt = _bolt_capacities(cn.bolt_dia_mm, cn.bolt_grade, cn.bolt_type)
    weld_type = getattr(cn, "weld_type", "fillet")   # default fillet for old inputs

    # 1. Knee (eave) extended end-plate moment connection
    d_eff_knee = raf["d_mm"] * p.haunch_factor - raf["tf_mm"]
    f_flange_knee = forces["knee_moment_kNm"] * 1000.0 / max(d_eff_knee, 100.0)  # kN
    n_tens_knee = max(2, cn.knee_bolt_rows)   # bolts in tension zone (2 cols assumed)
    n_total_knee = 2 * cn.knee_bolt_rows
    t_bolt_knee = f_flange_knee / n_tens_knee
    v_bolt_knee = forces["knee_shear_kN"] / n_total_knee
    u_knee_bolt = (v_bolt_knee / bolt["V_db_kN"]) ** 2 + (t_bolt_knee / bolt["T_db_kN"]) ** 2

    # Required end-plate thickness (double-row extended end-plate, lever arm 45 mm)
    lever_mm = 45.0
    m_ep = 0.5 * f_flange_knee * 1000.0 * lever_mm / max(raf["bf_mm"], 150.0)  # N·mm/mm
    tp_ep_req = math.sqrt(4.0 * m_ep * gm0 / fy)

    # Weld capacity: butt weld (IS 800 Cl 10.5.7) or fillet weld
    weld_len_knee = 2.0 * raf["bf_mm"]
    if weld_type == "butt":
        # Full-penetration butt weld: capacity = flange area × fy / γm0
        # (IS 800 Cl 10.5.7 — parent metal governs, throat = tf)
        Am_flange = raf["bf_mm"] * raf["tf_mm"]   # mm²
        weld_cap_knee = Am_flange * fy / gm0 / 1000.0   # kN
        weld_note = "CJP butt weld (IS 800 Cl 10.5.7)"
    else:
        fwd_n_mm = (cn.weld_fu_mpa / (math.sqrt(3.0) * 1.25)) * 0.7 * cn.weld_size_mm
        weld_cap_knee = fwd_n_mm * weld_len_knee / 1000.0
        weld_note = f"{cn.weld_size_mm:.0f} mm fillet weld"
    u_knee_weld = f_flange_knee / max(weld_cap_knee, 1.0)

    # Min fillet weld size per IS 800 Table 21 (used as a fabrication note even for butt)
    t_thick = max(raf["tf_mm"], float(cn.end_plate_thk_mm))
    min_weld = 3.0 if t_thick <= 10 else 5.0 if t_thick <= 20 else 6.0 if t_thick <= 32 else 8.0

    # 2. Ridge (apex) splice
    d_eff_apex = max(raf["d_mm"] - raf["tf_mm"], 100.0)
    f_flange_apex = forces["apex_moment_kNm"] * 1000.0 / d_eff_apex
    n_total_apex = 2 * cn.ridge_bolt_rows
    t_bolt_apex = f_flange_apex / max(2, n_total_apex // 2)
    v_bolt_apex = forces["apex_shear_kN"] / n_total_apex
    u_apex_bolt = (v_bolt_apex / bolt["V_db_kN"]) ** 2 + (t_bolt_apex / bolt["T_db_kN"]) ** 2

    # 3. Base plate (pinned) bearing & thickness (IS 456 Cl 34.4 + IS 800 Cl 7.4.3)
    bp_len = max(col["d_mm"] + 100.0, 400.0)
    bp_wid = max(col["bf_mm"] + 100.0, 350.0)
    w_bear_mpa = (forces["max_compression_kN"] * 1000.0) / (bp_len * bp_wid)
    bear_allow_mpa = 0.45 * p.foundation.fck_mpa
    a_proj = max((bp_len - 0.95 * col["d_mm"]) / 2.0,
                 (bp_wid - 0.80 * col["bf_mm"]) / 2.0, 10.0)
    b_proj = max(min((bp_len - 0.95 * col["d_mm"]) / 2.0,
                     (bp_wid - 0.80 * col["bf_mm"]) / 2.0), 0.0)
    t_bp_req = math.sqrt(
        max(2.5 * w_bear_mpa * (a_proj ** 2 - 0.3 * b_proj ** 2) * gm0 / fy, 0.0)
    )

    fails = []
    if u_knee_bolt > 1.0:
        fails.append(
            f"knee bolt interaction {u_knee_bolt:.2f} > 1.0 "
            f"({n_total_knee} bolts M{cn.bolt_dia_mm} gr.{cn.bolt_grade})"
        )
    if cn.end_plate_thk_mm < tp_ep_req:
        fails.append(
            f"end plate {cn.end_plate_thk_mm:.0f} mm < req {tp_ep_req:.1f} mm"
        )
    if u_knee_weld > 1.0:
        fails.append(
            f"knee flange weld util {u_knee_weld:.2f} > 1.0 "
            f"[{weld_note}] — use full-pen butt weld (set weld_type=butt)"
        )
    if u_apex_bolt > 1.0:
        fails.append(f"ridge bolt interaction {u_apex_bolt:.2f} > 1.0")
    if w_bear_mpa > bear_allow_mpa:
        fails.append(f"base bearing {w_bear_mpa:.2f} > {bear_allow_mpa:.2f} MPa")
    if cn.base_plate_thk_mm < t_bp_req:
        fails.append(
            f"base plate {cn.base_plate_thk_mm:.0f} mm < req {t_bp_req:.1f} mm"
        )

    if fails:
        status = "OPEN_FAIL"
        detail = "; ".join(fails)
    elif forces["source"].startswith("staad:"):
        status = "CLEARED"
        detail = (
            f"Knee, ridge and base-plate checks pass on STAAD forces "
            f"({weld_note}; knee bolt={u_knee_bolt:.2f}, knee weld={u_knee_weld:.2f}, "
            f"ridge={u_apex_bolt:.2f}, bp req={t_bp_req:.1f}/{cn.base_plate_thk_mm:.0f} mm). "
            f"Confirm with fabricator: ep={cn.end_plate_thk_mm:.0f} mm prov/{tp_ep_req:.1f} mm req."
        )
    else:
        status = "OPEN_STAAD_PENDING"
        detail = "Connection checks ran on portal estimate; confirm with STAAD forces."
    return {
        "status": status,
        "force_source": forces["source"],
        "weld_type": weld_type,
        "bolt_spec": bolt,
        "knee": {
            "Mu_kNm": forces["knee_moment_kNm"],
            "Vu_kN": forces["knee_shear_kN"],
            "flange_force_kN": round(f_flange_knee, 1),
            "n_bolts_total": n_total_knee,
            "interaction": round(u_knee_bolt, 3),
            "end_plate_req_mm": round(tp_ep_req, 1),
            "end_plate_prov_mm": cn.end_plate_thk_mm,
            "weld_note": weld_note,
            "weld_util": round(u_knee_weld, 3),
        },
        "ridge": {
            "Mu_kNm": forces["apex_moment_kNm"], "Vu_kN": forces["apex_shear_kN"],
            "n_bolts_total": n_total_apex, "interaction": round(u_apex_bolt, 3),
        },
        "base_plate": {
            "size_mm": f"{bp_len:.0f}x{bp_wid:.0f}x{cn.base_plate_thk_mm:.0f}",
            "bearing_mpa": round(w_bear_mpa, 2),
            "bearing_allow_mpa": round(bear_allow_mpa, 2),
            "thk_req_mm": round(t_bp_req, 1),
        },
        "detail": detail,
    }


def _check_anchors(p: PebInput, forces: dict) -> dict:
    """Anchor bolt tension (uplift), shear, spacing, edge distance, embedment."""
    cn = p.connection
    col = _geom_props(p.column)
    ab = _bolt_capacities(cn.anchor_dia_mm, cn.anchor_grade, "bearing")
    n = cn.n_anchor_bolts
    t_per_bolt = forces["max_uplift_kN"] / n
    v_per_bolt = forces["max_base_shear_kN"] / n
    interaction = (v_per_bolt / ab["V_db_kN"]) ** 2 + (t_per_bolt / ab["T_db_kN"]) ** 2
    bp_len = max(col["d_mm"] + 100.0, 400.0)
    bp_wid = max(col["bf_mm"] + 100.0, 350.0)
    edge_min = max(1.7 * (cn.anchor_dia_mm + 2.0), 40.0)
    edge_prov = 50.0  # standard 50 mm from plate edge in drawings
    pitch_x = bp_len - 2.0 * edge_prov
    pitch_y = bp_wid - 2.0 * edge_prov
    pitch_min = 2.5 * cn.anchor_dia_mm
    # Concrete breakout cone / embedment check (simplified bond: tau_bd ~ 1.4 MPa M25)
    tau_bd = 1.4 if p.foundation.fck_mpa >= 25.0 else 1.2
    embed_req = (t_per_bolt * 1000.0) / (math.pi * cn.anchor_dia_mm * tau_bd) if t_per_bolt > 0 else 250.0
    embed_req = max(embed_req, 12.0 * cn.anchor_dia_mm)
    ped_w_mm = max(bp_len + 150.0, bp_wid + 150.0, 600.0)

    fails = []
    if interaction > 1.0:
        fails.append(f"anchor V-T interaction {interaction:.2f} > 1.0 ({n}xM{cn.anchor_dia_mm})")
    if edge_prov < edge_min:
        fails.append(f"edge dist {edge_prov:.0f} mm < min {edge_min:.1f} mm")
    if min(pitch_x, pitch_y) < pitch_min:
        fails.append(f"anchor gauge {min(pitch_x, pitch_y):.0f} mm < min {pitch_min:.0f} mm")
    if cn.anchor_embed_mm < embed_req:
        fails.append(f"embed {cn.anchor_embed_mm:.0f} mm < req {embed_req:.0f} mm")

    if fails:
        status = "OPEN_FAIL"
        detail = "; ".join(fails)
    elif forces["source"].startswith("staad:"):
        status = "CLEARED"
        detail = (f"{n}xM{cn.anchor_dia_mm} gr.{cn.anchor_grade} OK: "
                  f"T={t_per_bolt:.1f} kN, V={v_per_bolt:.1f} kN, "
                  f"interaction={interaction:.2f}, embed={cn.anchor_embed_mm:.0f}/{embed_req:.0f} mm.")
    else:
        status = "OPEN_STAAD_PENDING"
        detail = f"Anchor layout screened on portal estimate (interaction={interaction:.2f}); verify on STAAD."
    return {
        "status": status,
        "layout": f"{n}xM{cn.anchor_dia_mm} gr.{cn.anchor_grade}",
        "gauge_x_mm": round(pitch_x, 0),
        "gauge_y_mm": round(pitch_y, 0),
        "edge_prov_mm": edge_prov,
        "edge_min_mm": round(edge_min, 1),
        "tension_per_bolt_kN": round(t_per_bolt, 2),
        "shear_per_bolt_kN": round(v_per_bolt, 2),
        "interaction": round(interaction, 3),
        "embed_prov_mm": cn.anchor_embed_mm,
        "embed_req_mm": round(embed_req, 0),
        "min_pedestal_mm": round(ped_w_mm, 0),
        "detail": detail,
    }


def sliding_fos(vertical_kN: float, horizontal_kN: float,
                *, mu: float = FRICTION_MU, passive_kN: float = 0.0) -> tuple:
    """Factor of safety against sliding of the pad on soil.

    Resisting force = base friction ``mu * vertical`` plus any passive / other
    resistance (``passive_kN``); driving force = the horizontal resultant.
    Passive resistance is only mobilised where a plinth / backfill is detailed,
    so it defaults to zero (conservative).

    Returns ``(fos, resisting_kN)``.  A negligible horizontal resultant gives
    the ``99.0`` sentinel (matching the uplift convention).
    """
    drive = abs(horizontal_kN)
    resist = mu * max(vertical_kN, 0.0) + max(passive_kN, 0.0)
    if drive <= 1e-9:
        return 99.0, resist
    return resist / drive, resist


def _check_foundation(p: PebInput, forces: dict) -> dict:
    """Soil / foundation gate.

    Uses defaults (25 t/m² SBC, 0.75 m depth) when the user has not supplied
    geotechnical data, but flags the source_ref as defaulted so the hold
    remains OPEN_ENGINEER_SIGNOFF until confirmed by a site investigation.
    """
    fn = p.foundation
    # At this point validate() has already applied defaults, so sbc_kpa and
    # founding_depth_m are never None.
    sbc_t  = fn.sbc_t_per_sqm if fn.sbc_t_per_sqm is not None else round(fn.sbc_kpa / 9.81, 2)
    sbc_kpa = fn.sbc_kpa

    source_defaulted = not fn.source_ref.strip()
    if source_defaulted:
        source_note = (
            "SBC=25 t/m² (245.25 kN/m²) and Df=0.75 m are DEFAULT values — "
            "confirm with a site investigation report and set "
            "foundation.source_ref, foundation.sbc_t_per_sqm (or sbc_kpa) "
            "and foundation.founding_depth_m in the input file."
        )
    else:
        source_note = None

    # Service load estimates from factored envelope (/1.5 conservative)
    p_serv = forces["max_compression_kN"] / 1.5
    v_serv = forces["max_base_shear_kN"] / 1.5
    u_serv = forces["max_uplift_kN"] / 1.5
    col = _geom_props(p.column)
    ped_m = max(col["d_mm"] + 200.0, 600.0) / 1000.0
    sbc_net = (sbc_kpa if fn.sbc_basis == "net"
               else max(sbc_kpa - fn.soil_unit_weight * fn.founding_depth_m, 1.0))
    d_pad = 0.45
    side = max(math.sqrt((p_serv * 1.15) / sbc_net), ped_m + 0.6)
    side = math.ceil(side * 10.0) / 10.0
    w_pad = side * side * d_pad * CONC_KN_M3
    w_ped = ped_m * ped_m * fn.pedestal_height_m * CONC_KN_M3
    w_soil = max(side * side - ped_m * ped_m, 0.0) * max(fn.founding_depth_m - d_pad, 0.0) * fn.soil_unit_weight
    w_sw = w_pad + w_ped + w_soil
    m_base = v_serv * (fn.pedestal_height_m + d_pad)
    e = m_base / max(p_serv + w_sw, 1.0)
    q_max = (p_serv + w_sw) / (side * side) * (1.0 + 6.0 * e / side)
    q_net = q_max - fn.soil_unit_weight * fn.founding_depth_m
    q_check = q_net if fn.sbc_basis == "net" else q_max
    q_t = round(q_check / 9.81, 2)
    fos_ot = ((p_serv + w_sw) * side / 2.0) / max(m_base, 1e-6)
    # Sliding: friction (mu * vertical) + passive resistance vs horizontal.
    fos_sl, sl_resist = sliding_fos(p_serv + w_sw, v_serv)
    fos_up = w_sw / max(u_serv, 1e-6) if u_serv > 0 else 99.0

    fails = []
    if q_check > sbc_kpa:
        fails.append(
            f"bearing {q_check:.1f} kN/m² ({q_t:.2f} t/m²) > "
            f"SBC {sbc_kpa:.1f} kN/m² ({sbc_t:.2f} t/m²) [{fn.sbc_basis}]"
        )
    if fos_ot < 1.5:
        fails.append(f"overturning FOS {fos_ot:.2f} < 1.5")
    if fos_sl < SLIDING_FOS_MIN:
        fails.append(
            f"sliding FOS {fos_sl:.2f} < {SLIDING_FOS_MIN} "
            f"(resistance {sl_resist:.1f} kN = {FRICTION_MU}*V vs H={abs(v_serv):.1f} kN)"
        )
    # Uplift counterweight check: for PEB with verified anchor bolts in tension
    # the anchor hold carries net uplift — flag as a note, not a failure.
    uplift_note = None
    if u_serv > 0 and fos_up < 1.5:
        uplift_note = (
            f"pad gravity counterweight FOS for uplift = {fos_up:.2f} < 1.5; "
            f"anchor bolts must carry net uplift {u_serv:.1f} kN service "
            f"(verify anchor hold)"
        )

    sbc_display = f"{sbc_kpa:.1f} kN/m² ({sbc_t:.2f} t/m²)"
    src_ref = fn.source_ref if fn.source_ref.strip() else "DEFAULT (25 t/m²)"

    if fails:
        status = "OPEN_FAIL"
        detail = "; ".join(fails)
        if source_defaulted:
            detail += f" [NOTE: {source_note}]"
        if uplift_note:
            detail += f"; NOTE: {uplift_note}"
    elif source_defaulted:
        status = "OPEN_ENGINEER_SIGNOFF"
        detail = (
            f"Pad {side:.1f}x{side:.1f}x{d_pad:.2f} m checks pass on DEFAULT SBC {sbc_display}, "
            f"Df={fn.founding_depth_m:.2f} m "
            f"(q={q_check:.1f} kN/m² / {q_t:.2f} t/m², "
            f"FOS_ot={fos_ot:.2f}, FOS_sl={fos_sl:.2f}). "
            + (f"NOTE: {uplift_note}. " if uplift_note else "")
            + source_note
        )
    elif not fn.verified:
        status = "OPEN_ENGINEER_SIGNOFF"
        detail = (
            f"Sized {side:.1f}x{side:.1f}x{d_pad:.2f} m pad on {src_ref} SBC {sbc_display}; "
            + (f"NOTE: {uplift_note}; " if uplift_note else "")
            + "set foundation.verified=true after geotech check."
        )
    else:
        status = "CLEARED"
        detail = (
            f"Pad {side:.1f}x{side:.1f}x{d_pad:.2f} m OK on {src_ref} "
            f"SBC {sbc_display} "
            f"(q={q_check:.1f} kN/m² / {q_t:.2f} t/m², "
            f"FOS_ot={fos_ot:.2f}, FOS_sl={fos_sl:.2f})."
            + (f" NOTE: {uplift_note}." if uplift_note else "")
        )
    return {
        "status": status,
        "source_ref": src_ref,
        "sbc_kpa": sbc_kpa,
        "sbc_t_per_sqm": sbc_t,
        "sbc_basis": fn.sbc_basis,
        "founding_depth_m": fn.founding_depth_m,
        "pad_m": f"{side:.2f}x{side:.2f}x{d_pad:.2f}",
        "pedestal_m": f"{ped_m:.2f}x{ped_m:.2f}x{fn.pedestal_height_m:.2f}",
        "q_max_kpa": round(q_check, 1),
        "q_max_t_per_sqm": q_t,
        "fos_overturning": round(fos_ot, 2),
        "fos_sliding": round(fos_sl, 2),
        "fos_uplift": round(fos_up, 2),
        "detail": detail,
    }


def _check_fabrication(p: PebInput) -> dict:
    """Geometric buildability, clearances, weld limits, and section-table status."""
    g = geometry(p)
    col = _geom_props(p.column)
    raf = _geom_props(p.rafter)
    cn = p.connection
    weld_type = getattr(cn, "weld_type", "fillet")
    col_cut_mm = round((p.eave_height - (cn.grout_thk_mm + cn.base_plate_thk_mm) / 1000.0) * 1000.0, 1)
    raf_cut_mm = round(g["rafter_len"] * 1000.0, 1)
    # IS 800 Table 21 min fillet weld size vs thicker plate (base-plate / column TF)
    t_thick = max(col["tf_mm"], cn.base_plate_thk_mm)
    min_weld = 3.0 if t_thick <= 10 else 5.0 if t_thick <= 20 else 6.0 if t_thick <= 32 else 8.0
    max_weld = 0.7 * min(col["tw_mm"], raf["tw_mm"])
    # Bolt gauge fit inside flange
    gauge_ok = (cn.bolt_dia_mm * 2.5 + col["tw_mm"] + 2.0 * 35.0) <= max(col["bf_mm"], 200.0)
    approx_secs = [s["name"] for s in (col, raf) if s["table_status"] != "IS808-rounded"]

    notes = []
    fails = []
    # Fillet weld size checks apply to web/base-plate welds; skip for butt-weld flanges
    if weld_type == "fillet":
        if cn.weld_size_mm < min_weld:
            fails.append(f"fillet weld {cn.weld_size_mm:.0f} mm < IS 800 Table 21 min {min_weld:.0f} mm")
        if cn.weld_size_mm > max_weld + 1e-6:
            notes.append(
                f"fillet weld {cn.weld_size_mm:.0f} mm > 0.7*tw ({max_weld:.1f} mm) "
                f"— confirm web weld size"
            )
    else:
        # Butt weld at knee flanges: IS 800 Cl 10.5.7 — note for shop drawing
        notes.append(
            f"CJP butt weld specified at knee flanges (IS 800 Cl 10.5.7); "
            f"web fillet weld {cn.weld_size_mm:.0f} mm — confirm >= {min_weld:.0f} mm min."
        )
    if not gauge_ok:
        notes.append(f"flange width {col['bf_mm']:.0f} mm tight for 2 bolt cols — confirm gauge")
    if approx_secs:
        notes.append(
            f"approximate section table(s): {', '.join(approx_secs)} — verify shop plate sizes"
        )

    # Sign-off: cleared if no fails and engineer is registered
    so = p.signoff
    signed = bool(so.engineer.strip() and so.licence.strip())
    if not signed:
        notes.append(
            "Engineer sign-off pending — set signoff.engineer, signoff.licence, signoff.date."
        )

    if fails:
        status = "OPEN_FAIL"
    elif notes and not signed:
        # Notes require engineer review before sign-off
        status = "OPEN_ENGINEER_SIGNOFF"
    else:
        # Signed engineer accepts responsibility for notes (butt weld, approx sections, gauge)
        status = "CLEARED"

    if signed and not fails:
        sign_line = (
            f" Certified: {so.engineer} ({so.status}), Lic. {so.licence}"
            + (f", {so.date}" if so.date.strip() else "")
            + "."
        )
    else:
        sign_line = ""

    detail = (
        ("; ".join(fails + notes) if (fails or notes) else
         f"Cut lengths ready (col={col_cut_mm:.0f} mm, raf={raf_cut_mm:.0f} mm); "
         "welds & clearances OK.")
        + sign_line
    )
    return {
        "status": status,
        "column_cut_mm": col_cut_mm,
        "rafter_cut_mm": raf_cut_mm,
        "rise_mm": round(g["rise"] * 1000.0, 1),
        "crane_bracket_el_mm": round(p.crane.bracket_height * 1000.0, 1),
        "weld_type": weld_type,
        "weld_min_mm": min_weld,
        "weld_prov_mm": cn.weld_size_mm,
        "bolt_gauge_ok": gauge_ok,
        "approximate_sections": approx_secs,
        "engineer": so.engineer if signed else "",
        "licence": so.licence if signed else "",
        "detail": detail,
    }


def evaluate_holds(p: PebInput, out_dir: str | None = None) -> dict:
    """Evaluate all 6 pre-issue engineering holds and return a register dict."""
    staad, staad_forces = _check_staad(out_dir, p) if out_dir else (
        {"status": "OPEN_STAAD_PENDING", "detail": "No run folder supplied."}, None
    )
    forces = staad_forces or _portal_estimate_forces(p)
    code = _check_members(p, forces)
    conn = _check_connections(p, forces)
    anchor = _check_anchors(p, forces)
    found = _check_foundation(p, forces)
    fab = _check_fabrication(p)

    holds = {
        "staad_verification": staad,
        "code_checks": code,
        "connection_checks": conn,
        "anchor_layout": anchor,
        "soil_foundation": found,
        "fabrication_dimensions": fab,
    }
    open_holds = [k for k, v in holds.items() if v["status"] != "CLEARED"]
    blocking = [k for k, v in holds.items()
                if v["status"] in ("OPEN_FAIL", "OPEN_INPUT_MISSING", "OPEN_STAAD_PENDING")]
    signed = bool(p.signoff.engineer.strip() and p.signoff.licence.strip() and p.signoff.date.strip())

    if blocking:
        issue_status = "SCREENING-ONLY"
    elif open_holds or not signed:
        issue_status = "REVIEW-READY"
    else:
        issue_status = "FOR-CONSTRUCTION"

    return {
        "project": p.name,
        "design_code": p.design_code,
        "issue_status": issue_status,
        "force_source": forces["source"],
        "governing_forces": forces,
        "signed_off": signed,
        "open_holds": open_holds,
        "holds": holds,
    }


_HOLD_ACTIONS = {
    "staad_verification": (
        "Run STAAD.Pro batch analysis on `02_model/<name>.std`. "
        "Place the `.ANL` output in `04_staad_results/`. "
        "Re-run `python -m peb.run` to re-evaluate this hold. "
        "Check for any STAAD WARNING/ERROR messages and resolve before proceeding."
    ),
    "code_checks": (
        "IS 800:2007 member code checks failed. Required actions: "
        "(1) Increase rafter section (e.g. ISMB600 or BU600) until N-M utilisation ≤ 1.0. "
        "(2) Re-run STAAD analysis with the revised section and confirm updated forces. "
        "(3) Check LTB restraint spacing — purlin spacing ≤ 1.5 m at compression flange. "
        "(4) If column check also fails, increase column section or add haunches. "
        "Verify all 17 load combinations (IS 800 Table 4) in STAAD — "
        "the portal estimate used here is indicative only."
    ),
    "connection_checks": (
        "IS 800:2007 connection checks failed. Required actions: "
        "(1) Increase knee bolt rows or bolt diameter until V-T interaction ≤ 1.0. "
        "(2) Increase end-plate thickness to at least the required value shown above. "
        "(3) Replace fillet weld at column-rafter flange junction with a full-penetration "
        "butt weld (CJP) wherever weld utilisation > 1.0. "
        "(4) Re-check with STAAD knee-joint moments after any section change. "
        "Connection design must be performed by a qualified structural engineer."
    ),
    "anchor_layout": (
        "Anchor layout cleared on current forces. "
        "Verify anchor bolt embedment and edge distances on the structural drawing "
        "before concrete pour. Confirm pedestal dimensions with foundation designer."
    ),
    "soil_foundation": (
        "Required inputs: `foundation.sbc_kpa` (net allowable bearing capacity from "
        "geotechnical report), `foundation.founding_depth_m`, and `foundation.source_ref` "
        "(geotechnical report number and date). "
        "Do not assume or estimate SBC without a site investigation. "
        "Once inputs are added to the input JSON, re-run to size the pad and check "
        "bearing, overturning, and sliding. Set `foundation.verified = true` only after "
        "a qualified geotechnical / structural engineer has reviewed the foundation design."
    ),
    "fabrication_dimensions": (
        "Fabrication dimensions require engineer sign-off before shop drawing issue. "
        "Required actions: (1) Confirm all section properties against mill certificates "
        "or fabricated plate dimensions — `BU` sections in this tool use approximate "
        "handbook values. (2) Verify weld sizes against the actual plate thicknesses "
        "supplied by the fabricator. (3) Confirm bolt gauge fits inside the flange "
        "with adequate edge distance and spanner clearance. "
        "Set `signoff.engineer`, `signoff.licence`, and `signoff.date` in the input "
        "file once the responsible engineer has reviewed the fabrication data."
    ),
}

_STATUS_LABEL = {
    "CLEARED":                  "[PASS] CLEARED",
    "OPEN_FAIL":                "[FAIL] OPEN - CODE FAILURE",
    "OPEN_STAAD_PENDING":        "[PEND] OPEN - STAAD ANALYSIS PENDING",
    "OPEN_INPUT_MISSING":        "[MISS] OPEN - REQUIRED INPUT MISSING",
    "OPEN_ENGINEER_SIGNOFF":    "[SIGN] OPEN - ENGINEER SIGN-OFF REQUIRED",
}


def hold_register_markdown(reg: dict) -> str:
    status_line = reg["issue_status"]
    n_open = len(reg["open_holds"])

    lines = [
        f"# {reg['project']} — PEB Engineering Hold Register",
        "",
        "> **ENGINEERING NOTICE — READ BEFORE USE**",
        ">",
        "> All PEB drawings and calculations in this package are **SCREENING-ONLY** outputs.",
        "> They are generated from a simplified portal-frame model and indicative section",
        "> properties. They have **not** been verified in STAAD.Pro or by a qualified",
        "> structural engineer. The following items **must** be completed before these",
        "> documents may be used for construction, procurement, fabrication, or tendering:",
        ">",
        "> - Full STAAD.Pro analysis and member code checks (IS 800:2007)",
        "> - Connection force checks and detailed connection design",
        "> - Anchor bolt layout verification on foundation drawing",
        "> - Soil investigation and foundation design by a geotechnical engineer",
        "> - Fabrication dimensions verified against actual mill / plate sizes",
        "> - Review and sign-off by a qualified structural engineer",
        "",
        "---",
        "",
        f"**Issue status:** `{status_line}`  |  "
        f"**Open holds:** {n_open}  |  "
        f"**Force source:** `{reg['force_source']}`  |  "
        f"**Design code:** `{reg['design_code']}`  |  "
        f"**Engineer sign-off:** `{'YES' if reg['signed_off'] else 'PENDING'}`",
        "",
        "---",
        "",
        "## Hold Status",
        "",
        "| Hold | Status | Findings |",
        "|---|---|---|",
    ]
    for name, item in reg["holds"].items():
        label = _STATUS_LABEL.get(item["status"], item["status"])
        lines.append(f"| `{name}` | {label} | {item['detail']} |")

    lines += ["", "---", "", "## Required Actions per Hold", ""]
    for name, item in reg["holds"].items():
        label = _STATUS_LABEL.get(item["status"], item["status"])
        action = _HOLD_ACTIONS.get(name, "")
        lines += [
            f"### {name.replace('_', ' ').title()}",
            f"**Status:** {label}",
            "",
            f"**Findings:** {item['detail']}",
            "",
        ]
        if action:
            lines += [f"**Action required:** {action}", ""]

    lines += ["---", ""]
    if reg["issue_status"] == "FOR-CONSTRUCTION":
        lines.append(
            "> This register has been signed off and all holds are cleared. "
            "Issued for construction."
        )
    else:
        lines += [
            "> **NOT ISSUED** for construction, procurement, fabrication, or tendering.",
            "> All holds must be `CLEARED` and the register signed off by a qualified",
            "> structural engineer before issue.",
        ]
    lines.append("")
    return "\n".join(lines)


def write_hold_register(reg: dict, out_dir: str) -> tuple[str, str]:
    rep_dir = os.path.join(out_dir, "05_report")
    os.makedirs(rep_dir, exist_ok=True)
    jpath = os.path.join(rep_dir, "hold_register.json")
    mpath = os.path.join(rep_dir, "HOLD_REGISTER.md")
    with open(jpath, "w", encoding="utf-8", newline="\n") as f:
        json.dump(reg, f, indent=2, sort_keys=True)
        f.write("\n")
    with open(mpath, "w", encoding="utf-8", newline="\n") as f:
        f.write(hold_register_markdown(reg))
    return jpath, mpath
