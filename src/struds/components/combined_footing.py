#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Combined (two-column) rectangular footing designer — IS 456:2000, SI units.

Ported from ``CODE-JUNCTION/strudwin-source/frontend/utils/footing/
combined.ts``; the repo previously had only the service screen
(``two_column.combined``).

Rigid footing on a linear pressure field: both column loads (plus their
longitudinal moments) collapse into one resultant and the bearing diagram —
trapezoidal or partial contact — comes from the shared contact solver. The
longitudinal shear/moment diagram is integrated with the column point loads
applied at their stations (closure at the free ends is asserted in the tests);
the transverse cantilever under each column, punching at each column, column
bearing and end development length are then designed to IS 456.
"""
from __future__ import annotations

from . import contact, is456

_ORDER = ("bearing_ok", "flex_bot_ok", "flex_top_ok", "shear_long_ok",
          "flex_t1_ok", "shear_t1_ok", "flex_t2_ok", "shear_t2_ok",
          "punch1_ok", "punch2_ok", "bearing_col1_ok", "bearing_col2_ok",
          "dev_ok")


def _diagram(model, L, B, cols, n=400):
    """Longitudinal V/M diagram (m, kN/m, kN, kN*m) for the factored loading.
    Trapezoidal integration with the column point loads applied at stations."""
    xs = [i * L / n for i in range(n + 1)]

    def w_at(x):
        return model.q_at(x - L / 2.0, 0.0) * B

    def loads_left_of(x):
        return sum(p for cx, p in cols if cx < x - 1e-9)

    def loads_at(x):
        return sum(p for cx, p in cols if abs(cx - x) <= 1e-9)

    pts = []
    moment = 0.0
    press_acc = 0.0
    v_prev_plus = 0.0
    peak_hog = {"x": 0.0, "M": 0.0}
    peak_sag = {"x": 0.0, "M": 0.0}
    for i, x in enumerate(xs):
        if i:
            dx = x - xs[i - 1]
            press_acc += (w_at(xs[i - 1]) + w_at(x)) / 2.0 * dx
        v_minus = press_acc - loads_left_of(x)
        v_plus = v_minus - loads_at(x)
        if i:
            moment += (v_prev_plus + v_minus) / 2.0 * (x - xs[i - 1])
        pts.append({"x": round(x, 4), "w": round(w_at(x), 2),
                    "V": round(v_minus, 2), "M": round(moment, 2)})
        if moment < peak_hog["M"]:
            peak_hog = {"x": round(x, 3), "M": round(moment, 2)}
        if moment > peak_sag["M"]:
            peak_sag = {"x": round(x, 3), "M": round(moment, 2)}
        v_prev_plus = v_plus
    return pts, peak_hog, peak_sag


def design(p1_dead_kn=400.0, p1_live_kn=200.0, p2_dead_kn=400.0,
           p2_live_kn=200.0, m1_knm=0.0, m2_knm=0.0,
           length_mm=5000.0, width_mm=2400.0, depth_mm=600.0,
           col1_x_mm=1000.0, col1_l_mm=400.0, col1_b_mm=300.0,
           col2_x_mm=4000.0, col2_l_mm=400.0, col2_b_mm=300.0,
           sbc_kpa=250.0, fck=20.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
           gamma_d=1.5, gamma_l=1.5):
    """Full combined-footing design; returns the component-designer result dict.

    ``col*_x_mm`` are the column-centre stations from the LEFT edge;
    ``col*_l_mm`` the column size along the footing length and ``col*_b_mm``
    across the width. ``m*_knm`` are service longitudinal moments."""
    L, B = length_mm / 1000.0, width_mm / 1000.0
    d_l = depth_mm - cover_mm - bar_dia / 2.0
    d_b = d_l - bar_dia
    notes: list[str] = []
    checks: dict[str, object] = {}

    p1s, p2s = p1_dead_kn + p1_live_kn, p2_dead_kn + p2_live_kn
    ps = p1s + p2s
    pu1 = gamma_d * p1_dead_kn + gamma_l * p1_live_kn
    pu2 = gamma_d * p2_dead_kn + gamma_l * p2_live_kn
    pu = pu1 + pu2
    amp = pu / ps if ps > 0 else 1.0

    x1, x2 = col1_x_mm / 1000.0, col2_x_mm / 1000.0
    x_rs = ((p1s * x1 + p2s * x2) + m1_knm + m2_knm) / ps if ps > 0 else L / 2.0
    e_s = x_rs - L / 2.0
    x_ru = ((pu1 * x1 + pu2 * x2) + amp * (m1_knm + m2_knm)) / pu if pu > 0 else L / 2.0
    e_u = x_ru - L / 2.0

    service = contact.build_pressure(ps, e_s, 0.0, L, B)
    factored = contact.build_pressure(pu, e_u, 0.0, L, B)
    pts, peak_hog, peak_sag = _diagram(factored, L, B, [(x1, pu1), (x2, pu2)])

    if service.status != "ok":
        checks["bearing_ok"] = False
        notes.append(f"Bearing withheld: {service.reason}.")
    else:
        checks["bearing_ok"] = service.q_max <= sbc_kpa + 1e-9
        checks["qmax_kpa"] = round(service.q_max, 1)
        if not service.full_contact:
            notes.append("Partial contact under service loads — confirm the "
                         "pressure regime is acceptable for the founding stratum.")

    min_as_per_m = is456.min_steel_slab(1000.0, depth_mm, fy)

    def long_steel(mu_per_m, key):
        mu_lim = is456.mu_lim(1000.0, d_l, fck, fy)
        over = mu_per_m > mu_lim + 1e-9
        ast = max(is456.flexure_ast(min(mu_per_m, mu_lim * 0.9999), 1000.0,
                                    d_l, fck, fy), min_as_per_m)
        total = ast * width_mm / 1000.0
        try:
            mesh = is456.choose_bars(total, width_mm, bar_dia, cover_mm)
        except ValueError as exc:
            mesh = {"dia_mm": bar_dia, "n": 0, "spacing_mm": 0.0,
                    "provided_mm2": 0.0}
            notes.append(f"Longitudinal {key} bars: {exc}")
        checks[f"{key}_ok"] = (not over) and mesh["provided_mm2"] >= total - 1e-6
        checks[f"{key}_mu_knm_per_m"] = round(mu_per_m, 2)
        return mesh

    mesh_bot = long_steel(max(peak_sag["M"], 0.0) / B, "flex_bot")
    mesh_top = long_steel(abs(min(peak_hog["M"], 0.0)) / B, "flex_top")

    # Longitudinal one-way shear: |V| at d from each column face.
    def v_crit(col_x, col_len):
        worst = 0.0
        for face in (col_x - col_len / 2000.0, col_x + col_len / 2000.0):
            for station in (face - d_l / 1000.0, face + d_l / 1000.0):
                sect = min(max(station, 0.0), L)
                for p in pts:
                    if p["x"] >= sect - 1e-9:
                        worst = max(worst, abs(p["V"]))
                        break
        return worst

    v_long = max(v_crit(x1, col1_l_mm), v_crit(x2, col2_l_mm))
    pt_long = 100.0 * mesh_bot["provided_mm2"] / (width_mm * d_l)
    tv_long = v_long * 1000.0 / (width_mm * d_l)
    tc_long = is456.tau_c(pt_long, fck)
    checks["shear_long_ok"] = tv_long <= tc_long
    checks["shear_long_tv"] = round(tv_long, 3)
    checks["shear_long_tc"] = round(tc_long, 3)

    # Transverse cantilever design under each column.
    def transverse(col_x, col_b, col_l, tag):
        q_sum = 0.0
        ns = 5
        for i in range(ns):
            for j in range(ns):
                q_sum += factored.q_at(
                    col_x - L / 2.0 - col_l / 2000.0 + (col_l / 1000.0 * (i + 0.5)) / ns,
                    -B / 2.0 + (B * (j + 0.5)) / ns)
        q_avg = q_sum / (ns * ns)
        c = (B - col_b / 1000.0) / 2.0
        mu_t = q_avg * c * c / 2.0                       # kN*m per metre
        mu_lim = is456.mu_lim(1000.0, d_b, fck, fy)
        over = mu_t > mu_lim + 1e-9
        ast = max(is456.flexure_ast(min(mu_t, mu_lim * 0.9999), 1000.0,
                                    d_b, fck, fy), min_as_per_m)
        total = ast * length_mm / 1000.0
        try:
            mesh = is456.choose_bars(total, length_mm, bar_dia, cover_mm)
        except ValueError as exc:
            mesh = {"dia_mm": bar_dia, "n": 0, "spacing_mm": 0.0,
                    "provided_mm2": 0.0}
            notes.append(f"Transverse {tag} bars: {exc}")
        checks[f"flex_{tag}_ok"] = (not over) and mesh["provided_mm2"] >= total - 1e-6
        checks[f"flex_{tag}_mu_knm_per_m"] = round(mu_t, 2)
        vu_t = q_avg * max(c - d_b / 1000.0, 0.0)         # kN per metre
        tv_t = vu_t / d_b
        tc_t = is456.tau_c(100.0 * mesh["provided_mm2"] / (length_mm * d_b), fck)
        checks[f"shear_{tag}_ok"] = tv_t <= tc_t
        checks[f"shear_{tag}_tv"] = round(tv_t, 3)
        checks[f"shear_{tag}_tc"] = round(tc_t, 3)
        return mesh

    mesh_t1 = transverse(x1, col1_b_mm, col1_l_mm, "t1")
    mesh_t2 = transverse(x2, col2_b_mm, col2_l_mm, "t2")

    # Punching at each column.
    def punch(col_x, col_l, col_b, tag):
        dem = contact.section_demands(factored, col_l, col_b,
                                      col_x - L / 2.0, 0.0, d_l, d_b)
        tau_all, per = is456.punch_capacity(col_l / 1000.0, col_b / 1000.0,
                                            d_l / 1000.0, fck)
        tv = dem["Vu_punch"] / (per * (d_l / 1000.0) * 1000.0)
        checks[f"{tag}_ok"] = tv <= tau_all
        checks[f"{tag}_tv"] = round(tv, 3)
        checks[f"{tag}_tau_all"] = round(tau_all, 3)

    punch(x1, col1_l_mm, col1_b_mm, "punch1")
    punch(x2, col2_l_mm, col2_b_mm, "punch2")

    for tag, col_l, col_b, p_u in (("bearing_col1", col1_l_mm, col1_b_mm, pu1),
                                    ("bearing_col2", col2_l_mm, col2_b_mm, pu2)):
        sigma, allow = is456.column_bearing(p_u, col_l, col_b, L * B, fck)
        checks[f"{tag}_ok"] = sigma <= allow
        checks[f"{tag}_sig_mpa"] = round(sigma, 2)
        checks[f"{tag}_all_mpa"] = round(allow, 2)

    ld = is456.dev_length(fck, fy, bar_dia)
    end_avail = min(col1_x_mm / 1000.0 - col1_l_mm / 2000.0,
                   (L - col2_x_mm / 1000.0) - col2_l_mm / 2000.0) * 1000.0 - cover_mm
    checks["dev_ok"] = ld <= end_avail
    checks["dev_ld_mm"] = round(ld, 0)
    checks["dev_avail_mm"] = round(end_avail, 0)

    if abs(e_s) > 0.05 * L:
        notes.append(f"Resultant sits {e_s:.3f} m off the pad centre; for "
                     f"near-uniform pressure use length ~ {2 * x_rs + 0.2:.2f} m "
                     "with the columns as placed.")
    if x2 - x1 < 0.75:
        notes.append("Columns are very close — confirm the spacing matches the "
                     "framing drawings.")

    governing = next((k for k in _ORDER if not checks.get(k, True)), None)
    return {
        "type": "combined_footing",
        "geometry": {"length_mm": length_mm, "width_mm": width_mm,
                     "depth_mm": depth_mm, "col1_x_mm": col1_x_mm,
                     "col2_x_mm": col2_x_mm, "col1_l_mm": col1_l_mm,
                     "col1_b_mm": col1_b_mm, "col2_l_mm": col2_l_mm,
                     "col2_b_mm": col2_b_mm},
        "loads": {"P_service_kn": round(ps, 2), "Pu_kn": round(pu, 2),
                  "resultant_from_left_m": round(x_rs, 3),
                  "e_service_m": round(e_s, 3), "regime": service.regime,
                  "contact_fraction": round(service.area_ratio, 3)},
        "mesh": {"bottom_along_l": mesh_bot, "top_along_l": mesh_top,
                 "transverse_col1": mesh_t1, "transverse_col2": mesh_t2},
        "checks": checks,
        "feasible": governing is None,
        "governing": governing,
        "diagram": {"peak_hogging": peak_hog, "peak_sagging": peak_sag,
                    "samples": pts[::20] + [pts[-1]]},
        "notes": notes,
    }
