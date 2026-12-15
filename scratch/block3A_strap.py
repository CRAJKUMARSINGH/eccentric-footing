#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Strap (cantilever) footing for an edge pad the plot will not set back.

A setback pad is pinned by its own compressed strip: under partial contact
Lc = 3*(xl + cx/2) does not contain the pad, so q_max tends to
2P/(Lc*Bc) + 2*gamma*D however large the pad grows. Past roughly 600 mm of
setback the pad stops being the cheaper answer and the plot is the problem.

A strap unpins the strip. The front pad is sized as a concentric pad under P1
and held in uniform contact by a beam carrying the couple P1*e to a rear pad,
where e is the distance from the front pad centroid to the column. The rear pad
carries P2 plus the couple reaction, and its net compression must stay positive
or the rear pad lifts off — the check a strap lives or dies on.

The front pad is PLACED at the setback and marked ``held``: the pressure solve
drops the placement eccentricity so the strip is not pinned, while the real
overhangs still govern development, punching and flexure. Delegating it as a
centred pad instead would report a symmetric overhang the pad has not got.
"""
from __future__ import annotations

import math

from ..errors import CodeViolation, GeometryError, InputError
from . import eccentric_footing as _ef
from . import is456

#: Setback past which a plain pad is no longer the answer.
STRAP_TRIGGER_OVERHANG_MM = 600.0
#: Aspect past which a plain pad is no longer the answer.
STRAP_TRIGGER_ASPECT = 3.0
#: Beam depth as a fraction of its span. Below this the front pad rotates and
#: the concentric assumption stops holding.
STRAP_DEPTH_RATIO = 10.0
BEAM_MIN_WIDTH_MM = 300.0
BEAM_GROW_MM = 25.0
MAX_BEAM_DEPTH_MM = 2400.0
MIN_GAP_MM = 900.0
REAR_GROW_MM = 50.0


def needs_strap(result) -> bool:
    """True when a solved pad is a strap candidate rather than a setback pad.

    Reads a result dict, not the inputs, so it answers "is THIS pad's shape
    acceptable" rather than "might it be". An infeasible pad is not a candidate:
    the search never got far enough to have a shape to judge.

    A pad that has failed development is not a pad either, whatever its aspect —
    the free side is short, which is the same plot finding in a different
    costume.
    """
    if not result["feasible"]:
        return False
    geom = result["geometry"]
    if geom["position"] not in ("edge_x", "edge_y"):
        return False
    overhang = geom["outer_overhang_mm"] or 0.0
    span = max(geom["length_mm"], geom["width_mm"])
    aspect = span / min(geom["length_mm"], geom["width_mm"])
    return (overhang > STRAP_TRIGGER_OVERHANG_MM
            or aspect > STRAP_TRIGGER_ASPECT
            or result["checks"]["dev_ok"] is False)


def _beam_depth(mu_kNm, b_mm, fck, fy, cover_mm, bar_dia, span_m):
    """Beam depth (mm) for the couple, raised to the stiffness rule.

    Not clamped: past ``MAX_BEAM_DEPTH_MM`` the caller is told, because a beam
    under the stiffness rule has stopped holding the front pad concentric and
    every number downstream of it is being read through a broken assumption.
    """
    d_req = math.sqrt(max(mu_kNm, 1e-9) * 1e6 / (0.138 * fck * b_mm))
    depth = d_req + cover_mm + bar_dia / 2.0
    depth = max(depth, span_m * 1000.0 / STRAP_DEPTH_RATIO)
    return math.ceil(depth / BEAM_GROW_MM) * BEAM_GROW_MM


def design_strap(P_kN, P2_kN=0.0, Mx_kNm=0.0, My_kNm=0.0,
                 col_x_mm=230.0, col_y_mm=300.0,
                 setback_mm=50.0, gap_mm=1500.0,
                 net_sbc_kpa=None, sbc_gross_kpa=None, df_mm=1800.0,
                 fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
                 beam_width_mm=None, beam_depth_mm=None,
                 gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
                 pcc_thk_mm=100.0, pcc_ext_mm=150.0, position="edge_y",
                 max_depth_mm=2000.0):
    """Design a strap footing: front pad, beam, rear pad, and the uplift check.

    ``setback_mm`` is the cover-only overhang the plot allows; ``gap_mm`` is the
    clear distance between the pads and must clear the beam. The beam width
    defaults to the column plus 100 mm. Raises ``CodeViolation`` with the last
    attempt in ``.result`` when the rear pad cannot hold the couple down inside
    the caps — that is a plot finding, not a code one, and the message says so.

    Verdict order is depth, shear, flexure, uplift, anchorage, rear section.
    Uplift sits ahead of anchorage because an uplifted rear pad is the plot's
    answer and the bar length is downstream of it.
    """
    if position not in ("edge_x", "edge_y"):
        raise InputError(f"a strap needs an edge position, got {position!r}",
                         field="position")
    if gap_mm < MIN_GAP_MM:
        raise GeometryError(f"gap {gap_mm:.0f} mm is under the {MIN_GAP_MM:.0f} mm "
                            f"beam minimum", field="gap_mm")
    for name, value in (("beam_width_mm", beam_width_mm),
                        ("beam_depth_mm", beam_depth_mm)):
        if value is not None and (not isinstance(value, (int, float))
                                  or isinstance(value, bool) or value <= 0):
            raise InputError(f"{name} must be positive, got {value!r}", field=name)
    long_axis = position == "edge_y"
    col_span = col_y_mm if long_axis else col_x_mm
    beam_b = beam_width_mm if beam_width_mm is not None else max(
        BEAM_MIN_WIDTH_MM, col_span + 100.0)

    front = _ef.design(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm,
                       net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa,
                       df_mm=df_mm, fck=fck, fy=fy, cover_mm=cover_mm,
                       bar_dia=bar_dia, gamma_concrete=gamma_concrete,
                       gamma_soil=gamma_soil, gamma_pcc=gamma_pcc,
                       pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm,
                       position=position, outer_overhang_mm=setback_mm,
                       held=True, max_depth_mm=max_depth_mm)
    fg = front["geometry"]
    L_f = (fg["width_mm"] if long_axis else fg["length_mm"]) / 1000.0
    B_f = (fg["length_mm"] if long_axis else fg["width_mm"]) / 1000.0

    e = L_f / 2.0 - setback_mm / 1000.0          # centroid behind the column
    g = is456.GAMMA_F
    mu_beam = g * P_kN * e
    span_m = e + gap_mm / 1000.0

    depth = beam_depth_mm if beam_depth_mm is not None else _beam_depth(
        mu_beam, beam_b, fck, fy, cover_mm, bar_dia, span_m)
    d_beam = depth - cover_mm - bar_dia / 2.0
    if d_beam <= 0:
        raise GeometryError(f"beam depth {depth:.0f} mm leaves no effective depth",
                            field="beam_depth_mm")
    depth_rule_ok = depth >= span_m * 1000.0 / STRAP_DEPTH_RATIO
    mu_lim_beam = is456.mu_lim(beam_b, d_beam, fck, fy)
    beam_flexure_ok = mu_beam <= mu_lim_beam
    ast_top = max(is456.flexure_ast(mu_beam, beam_b, d_beam, fck, fy),
                  is456.min_steel_beam(beam_b, d_beam, fy))
    ast_bottom = max(ast_top / 3.0, is456.min_steel_beam(beam_b, d_beam, fy))
    top = is456.choose_bars(ast_top, beam_b, bar_dia, cover_mm, max_spc=200.0)
    bottom = is456.choose_bars(ast_bottom, beam_b, bar_dia, cover_mm, max_spc=200.0)
    # The top bars are the tension steel and must develop into the rear pad.
    ld_top = is456.dev_length(fck, fy, bar_dia)
    bend = 8.0 * bar_dia
    vu = g * P_kN
    tv = vu * 1000.0 / (beam_b * d_beam)
    tc = is456.tau_c(ast_top / (beam_b * d_beam) * 100.0, fck)
    beam_ok = tv <= tc and tv <= is456.tau_c_max(fck)

    # Rear pad: carries P2, its own weight, and the couple reaction, and must
    # stay in net compression. Grown in plan until it does.
    gc, gs, gp = gamma_concrete, gamma_soil, gamma_pcc
    rear = None
    side = max(L_f, 1.0)
    for _ in range(60):
        d_cc = L_f / 2.0 + gap_mm / 1000.0 + side / 2.0
        hold = P_kN * e / d_cc
        try:
            rear = _ef.design(P2_kN + hold, 0.0, 0.0, col_x_mm, col_y_mm,
                              length_mm=side * 1000.0, width_mm=side * 1000.0,
                              net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa,
                              df_mm=df_mm, fck=fck, fy=fy, cover_mm=cover_mm,
                              bar_dia=bar_dia, gamma_concrete=gc, gamma_soil=gs,
                              gamma_pcc=gp, pcc_thk_mm=pcc_thk_mm,
                              pcc_ext_mm=pcc_ext_mm, position="center",
                              max_depth_mm=max_depth_mm)
        except CodeViolation:
            rear = None
        if rear and rear["loads"]["net_kN"] > 0.0:
            break
        if side * 1000.0 >= _ef.MAX_DIMENSION_MM:
            break
        rear = None
        side = side + REAR_GROW_MM / 1000.0

    # The beam runs on the width axis for an edge_y strap and the length axis
    # for edge_x, so the rear pad is measured the same way.
    rear_span_dim = (rear["geometry"]["width_mm" if long_axis else "length_mm"]
                     if rear else 0.0)
    avail_anchor = max(rear_span_dim / 2.0 - cover_mm, 0.0) if rear else 0.0
    top_anchored = bool(rear) and ld_top <= avail_anchor + bend

    result = {
        "type": "strap_footing",
        "position": position,
        "e_mm": round(e * 1000.0),
        "setback_mm": setback_mm, "gap_mm": gap_mm,
        "beam": {"width_mm": beam_b, "depth_mm": depth,
                 "depth_rule_mm": round(span_m * 1000.0 / STRAP_DEPTH_RATIO),
                 "depth_rule_ok": depth_rule_ok,
                 "Mu_kNm": round(mu_beam, 1), "Vu_kN": round(vu, 1),
                 "Mu_lim_kNm": round(mu_lim_beam, 1),
                 "flexure_ok": beam_flexure_ok,
                 "tv": round(tv, 3), "tc": round(tc, 3),
                 "ld_top_mm": round(ld_top, 0), "avail_anchor_mm": round(avail_anchor, 0),
                 "bend_mm": round(bend, 0), "top_anchored": top_anchored,
                 "top": top, "bottom": bottom,
                 "ok": beam_ok and top_anchored and beam_flexure_ok},
        "front": front, "rear": rear,
        "feasible": False, "governing": None, "infeasible_reason": None,
    }
    if not depth_rule_ok:
        result["governing"] = "beam_depth"
        result["infeasible_reason"] = (
            f"beam depth {depth:.0f} mm is under the {span_m * 1000.0 / STRAP_DEPTH_RATIO:.0f} "
            f"mm stiffness rule at a {span_m * 1000.0:.0f} mm span — the front pad "
            f"rotates and the concentric assumption stops holding")
        return result
    if not beam_ok:
        result["governing"] = "beam_shear"
        result["infeasible_reason"] = (
            f"beam shear {tv:.2f} > {tc:.2f} N/mm2 at {depth:.0f} x {beam_b:.0f} mm")
        return result
    if not beam_flexure_ok:
        result["governing"] = "beam_flexure"
        result["infeasible_reason"] = (
            f"beam Mu {mu_beam:.0f} > Mu,lim {mu_lim_beam:.0f} kNm at "
            f"{depth:.0f} x {beam_b:.0f} mm — deepen the beam")
        return result
    if rear is None or rear["loads"]["net_kN"] <= 0.0:
        result["governing"] = "rear_uplift"
        result["infeasible_reason"] = (
            f"couple {P_kN * e:.0f} kNm over {gap_mm:.0f} mm lifts the rear pad: "
            f"hold-down short at {_ef.MAX_DIMENSION_MM:.0f} mm — widen the gap "
            f"or the plot")
        return result
    if not top_anchored:
        result["governing"] = "beam_anchorage"
        result["infeasible_reason"] = (
            f"top Ld {ld_top:.0f} mm over {avail_anchor:.0f} mm into the rear pad "
            f"plus the {bend:.0f} mm bend")
        return result
    if not rear["feasible"]:
        result["governing"] = "rear_pad"
        result["infeasible_reason"] = f"rear pad: {rear['infeasible_reason']}"
        return result
    result["feasible"] = True
    return result
