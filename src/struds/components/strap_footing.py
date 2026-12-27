#!/usr/bin/env python3
"""Strap (cantilever) footing designer — IS 456:2000, SI units.

Ported from ``CODE-JUNCTION/strudwin-source/frontend/utils/footing/strap.ts``
so the repo carries the full RCC design, not just the service screen (now the
oracle ``tests/oracles/two_column.py``).

Balanced-pressure statics (textbook strap procedure):

* The exterior column sits eccentric on footing 1 by ``e1`` from its centre
  (property line on the outer side, cover-only overhang). A downward strap
  force ``F`` at the strap section (the footing-1 inner edge, lever arm
  ``d = l1/2 + e1`` from the column centre) makes the pressure under footing 1
  uniform: ``F*d = P1*e1``.
* Footing 1 is designed for ``P1 + F`` at uniform pressure; footing 2 for the
  net ``P2 - F`` (the strap end moment frames into the interior column).
* The strap beam carries constant shear ``F`` and hogging moment growing to
  ``F*lc`` at the interior column face.

Both pads are checked for bearing, biaxial flexure, one-way shear, punching
and column bearing; the beam for flexure, shear and development length.
"""
from __future__ import annotations

import math

from . import contact, is456

_ORDER = ("f1_bearing_ok", "f1_flex_l_ok", "f1_flex_b_ok", "f1_shear_l_ok",
          "f1_shear_b_ok", "f1_punch_ok", "f1_col_bearing_ok",
          "beam_flex_ok", "beam_shear_ok", "beam_dev_ok",
          "f2_net_ok", "f2_bearing_ok", "f2_flex_l_ok", "f2_flex_b_ok",
          "f2_shear_l_ok", "f2_shear_b_ok", "f2_punch_ok", "f2_col_bearing_ok")


def _pad(label, Psvc, Pu, L_mm, B_mm, H_mm, col_l_mm, col_b_mm, off_l_mm,
         fck, fy, cover, dia, sbc):
    """Uniform-pressure pad checks for one strap footing. Returns
    (checks dict, mesh dict, notes list)."""
    L, B = L_mm / 1000.0, B_mm / 1000.0
    off_l = off_l_mm / 1000.0
    d_l = H_mm - cover - dia / 2.0
    d_b = d_l - dia
    svc = contact.build_pressure(Psvc, 0.0, 0.0, L, B)
    fac = contact.build_pressure(Pu, 0.0, 0.0, L, B)
    dem = contact.section_demands(fac, col_l_mm, col_b_mm, off_l, 0.0, d_l, d_b)
    notes: list[str] = []
    checks: dict[str, object] = {}
    prefix = label

    checks[f"{prefix}_bearing_ok"] = svc.q_max <= sbc + 1e-9
    checks[f"{prefix}_q_kpa"] = round(svc.q_max, 1)

    meshes = {}
    for direction, mu, d, b_mm in (("l", dem["Mu_along_l"], d_l, B_mm),
                                  ("b", dem["Mu_along_b"], d_b, L_mm)):
        mu_lim = is456.mu_lim(b_mm, d, fck, fy)
        over = mu > mu_lim + 1e-9
        ast = max(is456.flexure_ast(min(mu, mu_lim * 0.9999), b_mm, d, fck, fy),
                  is456.min_steel_slab(b_mm, H_mm, fy))
        try:
            mesh = is456.choose_bars(ast, b_mm, dia, cover)
        except ValueError as exc:
            mesh = {"dia_mm": dia, "n": 0, "spacing_mm": 0.0, "provided_mm2": 0.0}
            notes.append(f"{label} bars along {direction}: {exc}")
        meshes[direction] = mesh
        checks[f"{prefix}_flex_{direction}_ok"] = (not over) and mesh["provided_mm2"] >= ast - 1e-6
        checks[f"{prefix}_flex_{direction}_mu_knm"] = round(mu, 2)

        vu = dem["Vu_along_l"] if direction == "l" else dem["Vu_along_b"]
        tv = vu * 1000.0 / (b_mm * d)
        pt = 100.0 * mesh["provided_mm2"] / (b_mm * d)
        tc = is456.tau_c(pt, fck)
        checks[f"{prefix}_shear_{direction}_ok"] = tv <= tc
        checks[f"{prefix}_shear_{direction}_tv"] = round(tv, 3)
        checks[f"{prefix}_shear_{direction}_tc"] = round(tc, 3)

    tau_all, per = is456.punch_capacity(col_l_mm / 1000.0, col_b_mm / 1000.0,
                                        d_l / 1000.0, fck)
    vp = dem["Vu_punch"]
    tv_p = vp / (per * (d_l / 1000.0) * 1000.0)
    checks[f"{prefix}_punch_ok"] = tv_p <= tau_all
    checks[f"{prefix}_punch_tv"] = round(tv_p, 3)
    checks[f"{prefix}_punch_tau_all"] = round(tau_all, 3)
    sigma, allow = is456.column_bearing(Pu, col_l_mm, col_b_mm, L * B, fck)
    checks[f"{prefix}_col_bearing_ok"] = sigma <= allow
    checks[f"{prefix}_col_bearing_sig_mpa"] = round(sigma, 2)
    checks[f"{prefix}_col_bearing_all_mpa"] = round(allow, 2)
    if off_l_mm:
        notes.append(f"{label}: column is eccentric by {off_l_mm:.0f} mm along the pad; "
                     "the punching perimeter near the property-line edge may reduce.")
    return checks, meshes, notes


def design(p1_dead_kn=400.0, p1_live_kn=200.0, p2_dead_kn=400.0, p2_live_kn=200.0,
           l1_mm=3200.0, b1_mm=2400.0, h1_mm=700.0,
           col1_l_mm=400.0, col1_b_mm=300.0, e1_mm=550.0,
           l2_mm=2400.0, b2_mm=2400.0, h2_mm=600.0,
           col2_l_mm=400.0, col2_b_mm=300.0,
           strap_b_mm=400.0, strap_h_mm=750.0, strap_span_mm=3600.0,
           sbc_kpa=250.0, fck=20.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
           gamma_d=1.5, gamma_l=1.5):
    """Full strap-footing design; returns the component-designer result dict."""
    p1s = p1_dead_kn + p1_live_kn
    p2s = p2_dead_kn + p2_live_kn
    pu1 = gamma_d * p1_dead_kn + gamma_l * p1_live_kn
    pu2 = gamma_d * p2_dead_kn + gamma_l * p2_live_kn

    l1, e1 = l1_mm / 1000.0, e1_mm / 1000.0
    lever = l1 / 2.0 + e1                 # column centre -> footing-1 inner edge
    f_s = p1s * e1 / lever if lever > 0 else 0.0
    f_u = pu1 * e1 / lever if lever > 0 else 0.0
    clear_span = max(strap_span_mm / 1000.0 - l1 / 2.0 - e1
                     - col2_l_mm / 2000.0, 0.0)

    checks: dict[str, object] = {}
    notes: list[str] = []

    c1, m1, n1 = _pad("f1", p1s + f_s, pu1 + f_u, l1_mm, b1_mm, h1_mm,
                       col1_l_mm, col1_b_mm, e1_mm, fck, fy, cover_mm,
                       bar_dia, sbc_kpa)
    checks.update(c1)
    notes.extend(n1)

    # ---- strap beam ----
    beam_d = strap_h_mm - cover_mm - bar_dia / 2.0
    m_beam = f_u * clear_span                       # hogging at interior column
    width_m = strap_b_mm / 1000.0
    mu_per_m = m_beam / width_m if width_m > 0 else 0.0
    mu_lim_beam = is456.mu_lim(1000.0, beam_d, fck, fy)
    over_beam = mu_per_m > mu_lim_beam + 1e-9
    ast_per_m = is456.flexure_ast(min(mu_per_m, mu_lim_beam * 0.9999),
                                  1000.0, beam_d, fck, fy)
    ast_min = 0.85 * strap_b_mm * beam_d / fy        # IS 456 Cl 26.5.1.1
    ast_need = max(ast_per_m * width_m, ast_min)
    bar_a = is456.bar_area(bar_dia)
    n_top = max(math.ceil(ast_need / bar_a), 2)
    as_prov = n_top * bar_a
    checks["beam_flex_ok"] = (not over_beam) and as_prov >= ast_need - 1e-6
    checks["beam_mu_knm"] = round(m_beam, 2)
    checks["beam_top_bars"] = f"{n_top} x {bar_dia:.0f} mm dia"
    tv_beam = f_u * 1000.0 / (strap_b_mm * beam_d)
    tc_max = is456.tau_c_max(fck)
    checks["beam_shear_ok"] = tv_beam <= tc_max
    checks["beam_shear_tv"] = round(tv_beam, 3)
    checks["beam_shear_tc_max"] = round(tc_max, 3)
    ld = is456.dev_length(fck, fy, bar_dia)
    checks["beam_dev_ok"] = ld <= clear_span * 1000.0
    checks["beam_ld_mm"] = round(ld, 0)
    notes.append("Strap beam: provide stirrups for the full design shear "
                 f"(V = {f_u:.1f} kN factored); nominal links elsewhere.")

    # ---- footing 2 ----
    net_s, net_u = p2s - f_s, pu2 - f_u
    if net_s <= 0 or net_u <= 0:
        checks["f2_net_ok"] = False
        for key in _ORDER:
            if key.startswith("f2_"):
                checks.setdefault(key, key == "f2_net_ok")
        notes.append("Strap uplift exceeds the interior column load: enlarge "
                     "footing 1, reduce e1 or add ballast.")
        mesh2 = {"l": {"dia_mm": bar_dia, "n": 0, "spacing_mm": 0.0,
                       "provided_mm2": 0.0},
                 "b": {"dia_mm": bar_dia, "n": 0, "spacing_mm": 0.0,
                       "provided_mm2": 0.0}}
    else:
        checks["f2_net_ok"] = True
        c2, mesh2, n2 = _pad("f2", net_s, net_u, l2_mm, b2_mm, h2_mm,
                              col2_l_mm, col2_b_mm, 0.0, fck, fy, cover_mm,
                              bar_dia, sbc_kpa)
        checks.update(c2)
        notes.extend(n2)
        notes.append(f"The strap end moment (F*lc = {f_u * clear_span:.1f} kNm "
                     "factored) frames into the interior column — verify the "
                     "column design for it.")
    if f_s <= 0:
        notes.append("No strap force arises with the current eccentricity — "
                     "the strap is nominal.")

    governing = next((k for k in _ORDER if not checks.get(k, True)), None)
    return {
        "type": "strap_footing",
        "geometry": {"l1_mm": l1_mm, "b1_mm": b1_mm, "h1_mm": h1_mm,
                     "l2_mm": l2_mm, "b2_mm": b2_mm, "h2_mm": h2_mm,
                     "e1_mm": e1_mm, "strap_b_mm": strap_b_mm,
                     "strap_h_mm": strap_h_mm,
                     "strap_span_mm": strap_span_mm},
        "loads": {"P1_service_kn": round(p1s, 2), "P2_service_kn": round(p2s, 2),
                  "Pu1_kn": round(pu1, 2), "Pu2_kn": round(pu2, 2),
                  "strap_lever_m": round(lever, 3),
                  "F_service_kn": round(f_s, 2), "F_factored_kn": round(f_u, 2),
                  "f1_total_service_kn": round(p1s + f_s, 2),
                  "f2_net_service_kn": round(net_s, 2),
                  "beam_clear_span_m": round(clear_span, 3)},
        "mesh": {"footing1_along_l": m1["l"], "footing1_along_b": m1["b"],
                 "footing2_along_l": mesh2["l"], "footing2_along_b": mesh2["b"],
                 "beam_top": {"dia_mm": bar_dia, "n": n_top,
                              "provided_mm2": round(as_prov, 0)}},
        "checks": checks,
        "feasible": governing is None,
        "governing": governing,
        "notes": notes,
    }
