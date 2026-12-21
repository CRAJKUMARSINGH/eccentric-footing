# -*- coding: utf-8 -*-
"""One-click optimisation: lightest candidate passing a SIMPLIFIED strength/deflection check.

!! The closed-form checks below are a screening aid for choosing candidates when STAAD is
!! not available. They are NOT a code-compliant design. Verify the winner in STAAD
!! (and add real IS 800 / AISC member checks) before use.

Model: two-hinged portal, uniform gravity load on rafter, thrust
H = w L^2 / (4 h_eff (2k+3)), k = Ir h / (Ic L), h_eff = h + 2/3 rise.
Haunch factor f scales eave rafter depth; rafter inertia is taken as Ir*((1+f)/2)^3.
Capacity: elastic Z*fy/gamma_m0 on the rolled section (haunch does not raise
capacity here -- conservative at midspan, ignored at eave). Axial: 0.6*A*fy/gamma_m0
(flat buckling placeholder, NOT IS 800 cl 7.1.2). Interaction: N/Nd + M/Md <= limit.
"""
from __future__ import annotations
import csv, hashlib, itertools, json, math, os
from dataclasses import replace
from .schema import PebInput, SECTIONS, to_dict
from .generator import build_std, geometry, wind_pressure

STEEL_KN_M3 = 78.5
E_KN_M2 = 2.05e8
DISCLAIMER = ("SIMPLIFIED screening checks (not IS 800 / AISC member design). "
              "Verify the selected candidate in STAAD before use.")


def evaluate(p: PebInput) -> dict:
    o, L, cr = p.optimization, p.span, p.crane
    h, g = p.eave_height, geometry(p)
    ac, ic, _ = SECTIONS[p.column]
    ar, ir, dr = SECTIONS[p.rafter]
    f = p.haunch_factor
    gm = (1 / 0.9) if p.design_code == "ASCE" else o.gamma_m0
    fd, fl, fw = (1.2, 1.6, 1.0) if p.design_code == "ASCE" else (1.5, 1.5, 1.2)
    b = p.bay_spacing
    sw_r = ar * STEEL_KN_M3                                    # kN/m rafter self weight
    wd = p.loads.dead * b + sw_r
    wl = p.loads.live * b
    q = wind_pressure(p)["pz"] * b
    cpw = abs(p.loads.cpe_windward_wall - p.loads.cpi) + abs(p.loads.cpe_leeward_wall - p.loads.cpi)
    w_lat = q * cpw                                            # kN/m total on both walls
    ir_eff = ir * ((1 + f) / 2) ** 3
    k = ir_eff * h / (ic * L)
    heff = h + 2 * g["rise"] / 3
    def thrust(w): return w * L * L / (4 * heff * (2 * k + 3))
    zc = ic / (SECTIONS[p.column][2] / 2)
    zr = ir / (dr / 2)
    fy = o.fy_mpa * 1e3                                        # kN/m2
    md_c, md_r = zc * fy / gm, zr * fy / gm
    nd_c = 0.6 * ac * fy / gm

    def combo(wg, crane_f, wind_f):
        H = thrust(wg)
        v = wg * L / 2 + crane_f * (cr.vertical_kn + cr.min_vertical_kn) / 2 + fd * ac * h * STEEL_KN_M3
        m_eave = H * h + crane_f * cr.lateral_kn * cr.bracket_height + wind_f * w_lat * h * h / 8
        m_apex = abs(wg * L * L / 8 - H * (h + g["rise"]))
        return (v / nd_c + m_eave / md_c, m_apex / md_r, m_eave / md_r)

    combos = [combo(fd * wd + fl * wl, fl, 0.0), combo(fd * wd + fl * 0.8 * wl, fl * 0.8, fw)]
    u_col = max(c[0] for c in combos)
    u_raf = max(max(c[1], c[2]) for c in combos)
    # serviceability (unfactored)
    ws = wd + wl
    H_s = thrust(ws)
    d_raf = 5 * ws * L ** 4 / (384 * E_KN_M2 * ir_eff) * max(0.2, 1 - 0.5 * H_s * h / (ws * L * L / 8))
    f_lat = w_lat * h * 0.5 + cr.lateral_kn
    d_sway = (f_lat / 2) * h ** 3 / (3 * E_KN_M2 * ic)
    u_def = d_raf / (L / o.deflection_limit_ratio)
    u_sway = d_sway / (h / o.sway_limit_ratio)
    util = max(u_col, u_raf, u_def, u_sway)
    rafter_len = g["rafter_len"]
    haunch_extra = 2 * 0.1 * L * (f - 1) * 0.5 * ar if f > 1 else 0.0   # m3 steel per frame (approx)
    frame_kn = (2 * h * ac + 2 * rafter_len * ar + haunch_extra) * STEEL_KN_M3
    n_frames = p.n_bays + 1
    return {"util_column": round(u_col, 3), "util_rafter": round(u_raf, 3),
            "util_deflection": round(u_def, 3), "util_sway": round(u_sway, 3),
            "utilization": round(util, 3), "passed": util <= o.utilization_limit,
            "steel_kg": round(frame_kn * n_frames / 9.80665 * 1000, 1)}


def optimize(p: PebInput) -> dict:
    o = p.optimization
    total_len = p.bay_spacing * p.n_bays
    rows = []
    for col, raf, hf, sp in itertools.product(o.columns, o.rafters, o.haunch_factors, o.bay_spacings):
        n_bays = max(1, round(total_len / sp))
        c = replace(p, column=col, rafter=raf, haunch_factor=float(hf), bay_spacing=float(sp), n_bays=n_bays,
                    name=f"{p.name}_{col}_{raf}_h{hf}_s{sp}".replace(".", "p"))
        r = evaluate(c)
        std = build_std(c)  # a model is generated for every candidate
        r.update({"name": c.name, "column": col, "rafter": raf, "haunch_factor": float(hf),
                  "bay_spacing": float(sp), "n_bays": n_bays,
                  "building_length_m": round(sp * n_bays, 3),
                  "std_sha1": hashlib.sha1(std.encode()).hexdigest()[:10]})
        r["_p"] = c
        rows.append(r)
    passing = sorted((r for r in rows if r["passed"]), key=lambda r: (r["steel_kg"], r["utilization"], r["name"]))
    failing = sorted((r for r in rows if not r["passed"]), key=lambda r: (r["utilization"], r["steel_kg"], r["name"]))
    ranked = passing + failing
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return {"best": ranked[0], "ranked": ranked, "n_candidates": len(rows), "n_passing": len(passing),
            "disclaimer": DISCLAIMER, "base": p}


COLS = ["rank", "name", "passed", "steel_kg", "utilization", "util_column", "util_rafter",
        "util_deflection", "util_sway", "column", "rafter", "haunch_factor", "bay_spacing",
        "n_bays", "building_length_m", "std_sha1"]


def write_outputs(res: dict, folder: str) -> None:
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "candidates_ranked.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLS)
        for r in res["ranked"]:
            w.writerow([r[c] for c in COLS])
    best = {k: v for k, v in res["best"].items() if k != "_p"}
    best.update({"disclaimer": res["disclaimer"], "n_candidates": res["n_candidates"],
                 "n_passing": res["n_passing"], "design_code": res["base"].design_code,
                 "utilization_limit": res["base"].optimization.utilization_limit,
                 "input": to_dict(res["best"]["_p"])})
    with open(os.path.join(folder, "best.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(best, f, indent=2, sort_keys=True)
        f.write("\n")
    with open(os.path.join(folder, f"best_{res['best']['name']}.std"), "w", encoding="utf-8", newline="\n") as f:
        f.write(build_std(res["best"]["_p"]))
