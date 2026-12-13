#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dog-legged RCC staircase designer — IS 456:2000.

One flight is a one-way waist slab spanning between the floor beam and the
mid-landing beam (monolithic with the landings → treated as end-restrained for
the Cl 23.2.1 span/depth rule). The landing is a simply-supported slab spanning
between the stair walls / stringers. Loads are taken per square metre of
horizontal projection, IS 875 Part 2 (residential LL = 3.0 kN/m²).
"""
from __future__ import annotations

import math

from . import is456

RCC = 25.0  # kN/m³


def design(floor_to_floor_m=3.30, riser_mm=150.0, tread_mm=300.0,
           flight_width_m=1.20, waist_mm=150.0, landing_thk_mm=150.0,
           fck=25.0, fy=415.0, cover_mm=20.0,
           live_kNm2=3.0, finish_kNm2=0.6, main_dia=12.0, dist_dia=8.0):
    """Design the stair; returns a dict of geometry, loads, sections and checks."""
    if tread_mm <= 0 or riser_mm <= 0:
        raise ValueError("Riser and tread must be positive")
    # 2R + T ≈ 600–640 (ergonomic) — soft informational check only.
    ergonomic = 2 * riser_mm + tread_mm

    total_risers = int(round(floor_to_floor_m * 1000 / riser_mm))
    if total_risers % 2:
        total_risers += 1
    rise_mm = floor_to_floor_m * 1000 / total_risers
    risers_per_flight = total_risers // 2
    treads_per_flight = risers_per_flight - 1
    going_mm = treads_per_flight * tread_mm          # horizontal going of a flight

    theta = math.atan2(rise_mm, tread_mm)
    sec = 1.0 / math.cos(theta)
    tan = rise_mm / tread_mm

    # ── Flight loads (per m² of horizontal projection) ────────────────────────
    waist_sw = (waist_mm / 1000.0) * RCC * sec
    step_sw = (rise_mm / 1000.0) / 2.0 * RCC
    dl = waist_sw + step_sw + finish_kNm2
    ll = live_kNm2
    w_service = dl + ll                                # kN/m² horizontal
    w_u = is456.GAMMA_F * w_service                    # kN/m² horizontal

    # ── Waist slab: deepen until Mu ≤ Mu,lim and L/d ≤ 26 (end-restrained) ────
    waist = waist_mm
    for _ in range(40):
        d = waist - cover_mm - main_dia / 2.0
        L = going_mm + d                               # IS 456 Cl 22.2(b)
        Mu = w_u * (L / 1000.0) ** 2 / 8.0             # kN·m per m width
        mu_lim = is456.mu_lim(1000.0, d, fck, fy)
        defl_ok, _basic = is456.span_depth_ok(L, d, "continuous", fy)
        if Mu <= mu_lim and defl_ok:
            break
        waist += 25.0

    d = waist - cover_mm - main_dia / 2.0
    L = going_mm + d
    Mu = w_u * (L / 1000.0) ** 2 / 8.0
    mu_lim = is456.mu_lim(1000.0, d, fck, fy)
    ast_req = max(is456.flexure_ast(Mu, 1000.0, d, fck, fy),
                  is456.min_steel_slab(1000.0, waist, fy))
    main = is456.choose_bars(ast_req, 1000.0, main_dia, cover_mm, max_spc=200.0)
    pt_main = main["provided_mm2"] / (1000.0 * d) * 100.0
    dist = is456.choose_bars(is456.min_steel_slab(1000.0, waist, fy), 1000.0,
                             dist_dia, cover_mm, max_spc=min(5 * d, 450.0))

    vu = w_u * (L / 1000.0) / 2.0                       # kN per m width
    tv = vu * 1000.0 / (1000.0 * d)
    tc = is456.tau_c(pt_main, fck)
    tc_max = is456.tau_c_max(fck)

    # ── Landing slab (simply supported across the flight width) ───────────────
    ld = landing_thk_mm - cover_mm - dist_dia / 2.0
    w_land = (landing_thk_mm / 1000.0) * RCC + finish_kNm2 + ll
    wu_land = is456.GAMMA_F * w_land
    Mu_land = wu_land * flight_width_m ** 2 / 8.0
    ast_land = max(is456.flexure_ast(Mu_land, 1000.0, ld, fck, fy),
                   is456.min_steel_slab(1000.0, landing_thk_mm, fy))
    land_main = is456.choose_bars(ast_land, 1000.0, main_dia, cover_mm, max_spc=200.0)

    checks = {
        "ergonomic_2R+T": ergonomic,
        "ergonomic_ok": 580.0 <= ergonomic <= 650.0,
        "flight_Mu": round(Mu, 2), "flight_Mu_lim": round(mu_lim, 2),
        "flight_flexure_ok": Mu <= mu_lim,
        "flight_span_depth": round(L / d, 2), "flight_span_depth_ok": L / d <= 26.0,
        "flight_shear_tv": round(tv, 3), "flight_shear_tc": round(tc, 3),
        "flight_shear_ok": tv <= tc <= tc_max,
        "landing_Mu": round(Mu_land, 2),
        "landing_flexure_ok": Mu_land <= is456.mu_lim(1000.0, ld, fck, fy),
    }
    feasible = all(checks[k] for k in
                   ("flight_flexure_ok", "flight_span_depth_ok", "flight_shear_ok",
                    "landing_flexure_ok"))

    return {
        "type": "dog-legged",
        "geometry": {
            "floor_to_floor_mm": round(floor_to_floor_m * 1000, 0),
            "total_risers": total_risers, "risers_per_flight": risers_per_flight,
            "treads_per_flight": treads_per_flight, "rise_mm": round(rise_mm, 1),
            "tread_mm": tread_mm, "going_mm": round(going_mm, 0),
            "flight_width_mm": round(flight_width_m * 1000, 0),
            "waist_mm": round(waist, 0), "landing_thk_mm": landing_thk_mm,
            "incline_deg": round(math.degrees(theta), 2),
        },
        "loads": {"waist_sw": round(waist_sw, 2), "step_sw": round(step_sw, 2),
                  "finish": finish_kNm2, "dl": round(dl, 2), "ll": ll,
                  "service_kNm2": round(w_service, 2), "ultimate_kNm2": round(w_u, 2)},
        "flight": {"L_eff_mm": round(L, 0), "d_mm": round(d, 0), "Mu_kNm": round(Mu, 2),
                   "Ast_req_mm2": round(ast_req, 0), "main": main,
                   "pt_main": round(pt_main, 3), "dist": dist,
                   "Vu_kN": round(vu, 2), "tau_v": round(tv, 3), "tau_c": round(tc, 3)},
        "landing": {"d_mm": round(ld, 0), "Mu_kNm": round(Mu_land, 2),
                    "Ast_req_mm2": round(ast_land, 0), "main": land_main},
        "checks": checks,
        "feasible": feasible,
    }
