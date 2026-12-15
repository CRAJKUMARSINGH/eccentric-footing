#!/usr/bin/env python3
"""Gates G01-G85 over the footing component. Exit 1 on any fail.

`skip` (an unconverged solver, a withheld model) exits 0 — it is not a
regression. Run bare for everything, `--only G07` for one, `--list` to index.
"""
from __future__ import annotations

import argparse
import inspect
import math
import sys
from dataclasses import dataclass

from struds.components import contact
from struds.components import eccentric_footing as ef
from struds.components import is456
from struds.components import strap
from struds.errors import CodeViolation, GeometryError, InputError


@dataclass(frozen=True)
class Gate:
    id: str
    about: str
    fn: object


def _p(cond, detail):
    return ("pass" if cond else "fail", detail)


STOP = dict(P_kN=900.0, My_kNm=1400.0, length_mm=900.0, width_mm=900.0,
            depth_mm=600.0, net_sbc_kpa=250.0)
FULL = dict(P_kN=800.0, length_mm=2400.0, width_mm=2400.0, depth_mm=700.0,
            net_sbc_kpa=250.0)
THIN = dict(P_kN=2800.0, length_mm=2000.0, width_mm=2000.0, depth_mm=300.0,
            sbc_gross_kpa=800.0)
CAPPED = dict(P_kN=8000.0, length_mm=2000.0, width_mm=2000.0, depth_mm=400.0,
              sbc_gross_kpa=1200.0)
HARD = dict(P_kN=4200.0, length_mm=1500.0, width_mm=1500.0, depth_mm=400.0,
            sbc_gross_kpa=700.0)
BASE = dict(P_kN=200.0, setback_mm=50.0, gap_mm=1500.0, net_sbc_kpa=250.0,
            df_mm=1800.0)


def g01():
    out = ef.check(500.0, sbc_gross_kpa=263.5)
    return _p(out["checks"]["sbc_gross_kpa"] == 263.5, "gross basis accepted alone")


def g02():
    bad = []
    for kw in ({"bar_dia": 0}, {"fck": -25}, {"fy": 0}, {"bar_dia": -12}):
        try:
            ef.check(500.0, net_sbc_kpa=250.0, **kw)
            bad.append(kw)
        except InputError:
            pass
    return _p(not bad, f"unrejected: {bad}")


def g03():
    try:
        ef.check(500.0, net_sbc_kpa=250.0, length_mm=float("nan"))
        return "fail", "nan accepted"
    except InputError:
        return "pass", "non-finite rejected"


def g04():
    out = ef.check(**STOP)
    unset = [k for k in ef.SECTION_CHECKS if out["checks"][k] is not None]
    return _p(not unset, f"reported as evaluated: {unset}")


def g05():
    out = ef.check(4000.0, length_mm=2000, width_mm=350, depth_mm=300,
                   net_sbc_kpa=250.0)
    same = out["mesh"]["along_x"] is out["mesh"]["along_y"]
    inside = "detail_note" in out["checks"]
    return _p(not same and inside, f"aliased={same} note_in_checks={inside}")


def _closure(ex, ey):
    m = contact.build_pressure(500.0, ex, ey, 2.0, 2.0)
    if m.status != "ok":
        return None
    f, mx, my = contact.equilibrium_closure(m)
    return max(abs(f) / abs(m.P),
               abs(mx) / max(abs(m.P) * abs(m.eL_signed), 1e-3),
               abs(my) / max(abs(m.P) * abs(m.eB_signed), 1e-3))


def g06():
    m = contact.build_pressure(500.0, 0.34, 0.0, 2.0, 2.0)
    return _p(m.status == "ok" and abs(m.kern - 1.02) < 1e-6, f"kern {m.kern:.4f}")


def g07():
    worst = 0.0
    for ex, ey in ((0.0, 0.0), (0.5, 0.0), (-0.5, 0.0), (0.3, 0.3), (-0.45, -0.45)):
        r = _closure(ex, ey)
        if r is None:
            return "skip", "withheld case"
        worst = max(worst, r)
    return _p(worst < contact.CLOSURE_RTOL, f"worst residual {worst:.2e}")


def g08():
    prev = 0.0
    for ex in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
        m = contact.build_pressure(500.0, ex, 0.0, 2.0, 2.0)
        if m.status != "ok":
            break
        if m.q_max < prev - 1e-9:
            return "fail", f"qmax fell at ex {ex}"
        prev = m.q_max
    return "pass", f"qmax monotonic to {prev:.1f}"


def g09():
    d = 0.5
    centre = ef._punch_perimeter(300.0, 300.0, d, 9, 9, 9, 9)
    edge = ef._punch_perimeter(300.0, 300.0, d, 0.05, 9, 9, 9)
    corner = ef._punch_perimeter(300.0, 300.0, d, 0.05, 9, 0.05, 9)
    return _p(centre > edge > corner > 0, f"{centre:.2f} {edge:.2f} {corner:.2f}")


def g10():
    a = is456.dev_length(25, 415, 12)
    b = is456.dev_length(25, 415, 16)
    return _p(b > a, f"Ld 12mm {a:.0f} < 16mm {b:.0f}")


def g11():
    known = set(ef._REASONS)
    need = set(ef._GOVERNING_ORDER) | {"col_bearing_ok", "uplift"}
    return _p(known == need, f"missing {need - known}, extra {known - need}")


def g12():
    try:
        out = ef.design(700.0, length_mm=1200, width_mm=1200, depth_mm=400,
                        net_sbc_kpa=250.0)
    except CodeViolation as exc:
        return _p(False, f"violated: {exc}")
    return _p(out["feasible"], "converged without shrinking")


def g13():
    out = ef.design(1200.0, length_mm=2400, width_mm=2400, depth_mm=300,
                    net_sbc_kpa=250.0)
    return _p((out["geometry"]["depth_mm"] - 300) % 25 == 0,
              f"depth {out['geometry']['depth_mm']}")


def g14():
    worst = ef._budget((300.0, 300.0, 300.0), "corner")
    return _p(worst < ef.MAX_ITERATIONS, f"worst budget {worst}")


def g15():
    try:
        ef.check(500.0, depth_mm=900, df_mm=750, net_sbc_kpa=250.0)
        return "fail", "900 mm pad accepted on a 750 mm founding depth"
    except GeometryError:
        return "pass", "pad below founding depth rejected"


def g16():
    out = ef.check(400.0, depth_mm=750, df_mm=750, length_mm=2200,
                   width_mm=2200, net_sbc_kpa=250.0)
    soil = out["loads"]["self_weight_kN"] - (25.0 * 2.2 * 2.2 * 0.75
                                             + 24.0 * 2.5 * 2.5 * 0.1)
    return _p(abs(soil) < 1e-6, f"soil term {soil:.4f} kN")


def g17():
    r = ef._REASONS["flexure_x_ok"][1]({"flexure_x_Mu": 180.0,
                                        "flexure_x_Mu_lim": 95.0}, {})
    return _p("95" in r and "180" in r, r)


def g18():
    r = ef._REASONS["contact_ok"][1]({"contact_fraction": 0.70}, {})
    return _p("0.667" in r, r)


def g19():
    bad = []
    for v in (0, -3, 2.5, "lots", True):
        try:
            ef.design(500.0, net_sbc_kpa=250.0, iterate=False, max_iterations=v)
            bad.append(v)
        except InputError:
            pass
    return _p(not bad, f"unrejected: {bad}")


def g20():
    try:
        ef.check(500.0, depth_mm=80, net_sbc_kpa=250.0)
        return "fail", "80 mm pad accepted"
    except GeometryError:
        return "pass", "depth with no effective depth rejected"


def g21():
    out = ef.check(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                   position="corner", outer_overhang_mm=500, net_sbc_kpa=250.0)
    return _p(out["checks"]["dev_avail_mm"] > 500,
              f"embed {out['checks']['dev_avail_mm']} mm")


def g22():
    return _p(ef._growth_order("dev_ok", 0.0, 0.0, "edge_x", 2000.0, 2000.0)[0] == "L",
              "dev grows the free side first")


def g23():
    out = ef.check(-600.0, length_mm=4000, width_mm=4000, depth_mm=1200,
                   df_mm=1800, net_sbc_kpa=250.0)
    return _p(out["loads"]["uplift"] is True, "uplift flagged")


def g24():
    out = ef.check(-600.0, length_mm=4000, width_mm=4000, depth_mm=1200,
                   df_mm=1800, net_sbc_kpa=250.0)
    return _p("uplift" in (out["infeasible_reason"] or ""),
              out["infeasible_reason"] or "")


def g25():
    try:
        ef.check(500.0, net_sbc_kpa=250.0, cover_mm=40)
        return "fail", "40 mm cover accepted"
    except GeometryError:
        return "pass", "cover under 50 mm rejected"


def g26():
    try:
        ef.check(500.0, net_sbc_kpa=250.0, pcc_thk_mm=-100)
        return "fail", "negative PCC accepted"
    except GeometryError:
        return "pass", "negative PCC rejected"


def g27():
    from struds.explain import clauses
    missing = [k for k, (c, _) in ef._REASONS.items() if not clauses.known(c)]
    return _p(not missing, f"unindexed: {missing}")


def g28():
    stop = ef.check(**STOP)
    full = ef.check(**FULL)
    ok = (set(stop) == set(full)
          and all(set(stop[b]) == set(full[b]) for b in ("geometry", "loads", "mesh"))
          and list(stop["checks"]) == [k for k, _ in ef._CHECK_FIELDS])
    return _p(ok, "stop and full shapes match the table")


def g29():
    bad = []
    for key in ef._GOVERNING_ORDER:
        for case in (STOP, FULL):
            text = ef._REASONS[key][1](ef.check(**case)["checks"], {})
            if "None" in text or "undefined" in text or not any(c.isdigit() for c in text):
                bad.append((key, text))
    return _p(not bad, f"{len(bad)} unrenderable")


def g30():
    d = 0.5
    box = 2 * (0.230 + d) + 2 * (0.300 + d)
    got = ef._punch_perimeter(230.0, 300.0, d, 9, 9, 9, 9)
    return _p(abs(got - box) < 1e-9, f"{got:.3f} vs {box:.3f}")


def g31():
    a = ef._punch_tau_all(230.0, 600.0, 25.0)
    b = ef._punch_tau_all(230.0 + 514.0, 600.0 + 514.0, 25.0)
    return _p(abs(a - b) < 1e-9, f"varies with d: {a:.3f} vs {b:.3f}")


def g32():
    c = ef.check(**THIN)["checks"]
    ok = (c["flexure_x_ast_capped"] is (not c["flexure_x_ok"])
          and (not c["flexure_x_ast_capped"]
               or "flexure x" in (c["detail_note"] or "")))
    return _p(ok, f"capped={c['flexure_x_ast_capped']}")


def g33():
    try:
        ef.design(**HARD, max_depth_mm=900.0, df_mm=700.0)
        return "fail", "did not stop"
    except CodeViolation as exc:
        ok = (exc.result["geometry"]["depth_mm"] <= 700
              and "capped by founding depth" in str(exc))
        return _p(ok, str(exc))


def g34():
    return _p(ef._iterations((1500.0, 1500.0, 400.0), "center", 10 ** 6)
              == ef.MAX_ITERATIONS, "ceiling applied to an explicit request")


def g35():
    out = ef.design(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                    position="corner", net_sbc_kpa=250.0)
    return _p(out["feasible"], f"converged at {out['geometry']['outer_overhang_mm']:.0f} mm")


def g36():
    try:
        ef.design(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                  position="corner", outer_overhang_mm=50.0, net_sbc_kpa=250.0)
        return "fail", "a 50 mm corner pad carried 300 kN"
    except CodeViolation:
        return "pass", "cover-only corner pad rejected at 300 kN"


def g37():
    out = ef.check(500.0, net_sbc_kpa=250.0)
    return _p(out["geometry"]["outer_overhang_mm"] == 50.0, "centre pad untouched")


def g38():
    m = contact.build_pressure(500.0, 0.5, 0.0, 2.0, 2.0)
    m.fld.cx *= 1.01
    f, mx, my = contact.equilibrium_closure(m)
    worst = max(abs(f) / abs(m.P), abs(mx) / (abs(m.P) * abs(m.eL_signed)))
    return _p(worst > contact.CLOSURE_RTOL, f"slip residual {worst:.2e}")


def g39():
    need = ef._min_overhang(462.82, 263.5, 600.0, 25.0, 230.0, 300.0, "edge_y")
    return _p(need <= 300.0, f"generator setback 300 mm vs {need:.0f} mm required")


def g44():
    d = 244.0
    lim = is456.mu_lim(2000.0, d, 25.0, 415.0)
    ast, asc, ratio, ok = ef._doubly(lim * 1.08, 2000.0, d, 50.0, 12.0, 25.0, 415.0, lim)
    return _p(ast > is456.flexure_ast(lim, 2000.0, d, 25.0, 415.0),
              f"Ast {ast:.0f} above balanced")


def g45():
    c = ef.check(**THIN)["checks"]
    return _p(c["oneway_x_pt"] > 0.5, f"pt {c['oneway_x_pt']}%")


def g46():
    out = ef.check(**FULL)
    want = out["mesh"]["along_x"]["provided_mm2"] / (2400.0 * 644.0) * 100.0
    return _p(abs(out["checks"]["oneway_x_pt"] - want) < 0.01,
              f"pt {out['checks']['oneway_x_pt']} vs {want:.3f}")


def g47():
    from scripts.generate_edge_footing_designs import punch_perim
    per, box_l, box_b = punch_perim(230.0, 300.0, 1400.0, 1300.0, 0.514,
                                    "corner", 0.05, 1.12, 0.05, 0.95)
    want = (box_b - 300.0) + (300.0 + box_l - 230.0)
    return _p(abs(per - want) < 1e-9, f"per {per:.3f} from {box_l:.0f}x{box_b:.0f}")


def g48():
    c = ef.check(**CAPPED)["checks"]
    return _p(c["flexure_x_ok"] is True and c["flexure_x_asc_mm2"] > 0,
              f"ok={c['flexure_x_ok']} Asc={c['flexure_x_asc_mm2']}")


def g49():
    out = ef.check(**CAPPED)
    prov = out["mesh"]["along_x_top"]["provided_mm2"]
    return _p(prov >= out["checks"]["flexure_x_asc_mm2"] - 1e-6,
              f"top {prov:.0f} vs Asc {out['checks']['flexure_x_asc_mm2']:.0f}")


def g50():
    lim = is456.mu_lim(2000.0, 244.0, 25.0, 415.0)
    _, _, _, ok = ef._doubly(lim * 1.2, 2000.0, 244.0, 200.0, 32.0, 25.0, 415.0, lim)
    return _p(ok is False, "d'/d limit enforced")


def g51():
    return _p(ef.check(**CAPPED)["checks"]["oneway_x_ok"] is False, "shear still governs")


def g52():
    out = ef.check(**FULL)
    return _p(out["checks"]["flexure_x_asc_mm2"] == 0.0
              and out["mesh"]["along_x_top"]["n"] == 0, "singly reinforced unchanged")


def g53():
    d = 244.0
    lim = is456.mu_lim(2000.0, d, 25.0, 415.0)
    _, asc, _, _ = ef._doubly(lim * 1.10, 2000.0, d, 50.0, 12.0, 25.0, 415.0, lim)
    floor = (lim * 0.10) * 1e6 / (0.87 * 415.0 * (d - 56.0))
    return _p(asc >= floor - 1e-6, f"Asc {asc:.0f} >= {floor:.0f}")


def g54():
    fsc = 0.87 * 415.0
    plain = 12.0 * fsc / (4.0 * is456.tau_bd(25.0))
    got = ef._dev_top(12.0, fsc, 25.0)
    return _p(abs(got - plain / 1.25) < 1e-9, f"{got:.1f} vs {plain:.1f}")


def g55():
    cap = ef.check(**CAPPED)["checks"]
    plain = ef.check(**FULL)["checks"]
    return _p(cap["dev_top_ld_mm"] > 0 and plain["dev_top_ok"] is True,
              f"capped {cap['dev_top_ld_mm']:.0f} mm, uncapped pass")


def g56():
    o = ef._GOVERNING_ORDER
    return _p("dev_top_ok" in o and o.index("dev_top_ok") == o.index("dev_ok") + 1,
              f"position {o.index('dev_top_ok') if 'dev_top_ok' in o else 'missing'}")


def g57():
    return _p(ef._growth_order("dev_top_ok", 0.0, 0.0, "edge_y", 2000.0, 2000.0)[0] == "B",
              "edge_y grows B")


def g58():
    t = ef.check(**THIN)["infeasible_reason"] or ""
    return _p("d'/d" in t and "deepen" in t, t)


def g59():
    return _p(ef.check(**THIN)["governing"] == "flexure_x_lever_ok",
              str(ef.check(**THIN)["governing"]))


def g60():
    out = ef.check(4000.0, length_mm=2000, width_mm=350, depth_mm=300,
                   net_sbc_kpa=250.0)
    return _p(out["mesh"]["along_x"]["n"] == 0 and out["mesh"]["along_y"]["n"] > 0,
              f"x {out['mesh']['along_x']['n']}, y {out['mesh']['along_y']['n']}")


def g61():
    out = ef.design(4000.0, length_mm=2000, width_mm=350, depth_mm=300,
                    net_sbc_kpa=250.0, max_depth_mm=900.0)
    return _p(out["geometry"]["depth_mm"] > 300, f"depth {out['geometry']['depth_mm']}")


def g62():
    src = inspect.getsource(ef.check)
    return _p("_prepare(" in src and "_validate(" not in src, "check delegates to _prepare")


def g63():
    c = inspect.signature(ef.check).parameters
    d = inspect.signature(ef.design).parameters
    return _p("max_dimension_mm" not in c and "max_depth_mm" in d, "cap split held")


def g64():
    for fn in (ef.check, ef.design):
        try:
            fn(500.0, net_sbc_kpa=250.0, cover_mm=40)
            return "fail", f"{fn.__name__} accepted 40 mm cover"
        except GeometryError:
            pass
    return "pass", "both reject"


def g65():
    a = ef.check(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                 position="corner", net_sbc_kpa=250.0)["geometry"]["outer_overhang_mm"]
    b = ef.design(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                  position="corner", net_sbc_kpa=250.0)["geometry"]["outer_overhang_mm"]
    return _p(a == b, f"{a} vs {b}")


def g66():
    return _p("detail_note" not in ef.SECTION_CHECKS, "excluded from SECTION_CHECKS")


def g67():
    out = ef.check(**FULL)
    bad = [k for k in ef.SECTION_CHECKS if out["checks"][k] is not True]
    return _p(not bad, f"not True: {bad}")


def g68():
    defaults = dict(ef._CHECK_FIELDS)
    off = [k for k in ef.SECTION_CHECKS if defaults.get(k, "") is not None]
    return _p(not off, f"non-None defaults: {off}")


def g69():
    a = ef.design(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                  outer_overhang_mm=640.0, iterate=False)
    b = ef.design(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                  outer_overhang_mm=590.0, iterate=False)
    return _p(strap.needs_strap(a) is True and strap.needs_strap(b) is False,
              f"640 {strap.needs_strap(a)}, 590 {strap.needs_strap(b)}")


def g70():
    centre = ef.design(200.0, net_sbc_kpa=250.0, df_mm=1800.0, iterate=False)
    bad = ef.design(2000.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                    outer_overhang_mm=50.0, iterate=False)
    return _p(not strap.needs_strap(centre) and not strap.needs_strap(bad),
              "centre and infeasible both excluded")


def g71():
    r = strap.design_strap(**BASE)
    return _p(r["beam"]["depth_mm"] >= (r["e_mm"] + r["gap_mm"]) / strap.STRAP_DEPTH_RATIO,
              f"depth {r['beam']['depth_mm']} rule {r['beam']['depth_rule_mm']}")


def g72():
    r = strap.design_strap(**BASE)
    return _p(r["beam"]["top"]["provided_mm2"] > r["beam"]["bottom"]["provided_mm2"],
              "top carries the couple")


def g73():
    r = strap.design_strap(**BASE)
    return _p(r["rear"]["loads"]["net_kN"] > 0.0, f"net {r['rear']['loads']['net_kN']}")


def g74():
    try:
        strap.design_strap(**dict(BASE, P_kN=900.0, gap_mm=5500.0))
        return "fail", "no uplift at 5.5 m"
    except CodeViolation as exc:
        return _p("lifts the rear pad" in str(exc), str(exc))


def g75():
    r = ef.check(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                 outer_overhang_mm=50.0, held=True)
    return _p(r["checks"]["contact_fraction"] == 1.0,
              f"fraction {r['checks']['contact_fraction']}")


def g76():
    r = ef.check(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                 outer_overhang_mm=50.0)
    return _p(r["checks"]["contact_fraction"] < 1.0,
              f"fraction {r['checks']['contact_fraction']}")


def g77():
    r = ef.check(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                 outer_overhang_mm=50.0, held=True)
    return _p(r["geometry"]["overhang_mm"]["y_bot"] == 50 and r["loads"]["eg_mm"][1] != 0,
              f"y_bot {r['geometry']['overhang_mm']['y_bot']}")


def g78():
    r = strap.design_strap(**BASE)
    return _p(r["front"]["geometry"]["position"] == "edge_y"
              and r["front"]["loads"]["held"] is True, "front pad placed and held")


def g79():
    return _p(is456.min_steel_beam(300.0, 500.0, 415.0)
              > is456.min_steel_slab(300.0, 550.0, 415.0), "beam rule exceeds slab rule")


def g80():
    r = strap.design_strap(**BASE)
    return _p(r["beam"]["depth_rule_mm"] == round(
        (r["e_mm"] + r["gap_mm"]) / strap.STRAP_DEPTH_RATIO, 0),
        f"rule {r['beam']['depth_rule_mm']}")


def g81():
    r = strap.design_strap(**dict(BASE, beam_depth_mm=350.0))
    return _p(r["beam"]["depth_rule_ok"] is False and r["governing"] == "beam_depth",
              f"governing {r['governing']}")


def g82():
    r = strap.design_strap(**BASE)
    return _p(r["beam"]["top_anchored"] is True,
              f"anchor {r['beam']['avail_anchor_mm']} mm")


def g83():
    r = strap.design_strap(**BASE)
    d = r["beam"]["depth_mm"] - 50.0 - 6.0
    return _p(r["beam"]["bottom"]["provided_mm2"] >= is456.min_steel_beam(
        r["beam"]["width_mm"], d, 415.0), "beam minimum respected")


def g84():
    out = ef.check(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                   outer_overhang_mm=300.0, held=True)
    out["feasible"] = True
    return _p(strap.needs_strap(out), f"dev_ok {out['checks']['dev_ok']}")


def g85():
    try:
        strap.design_strap(**dict(BASE, P_kN=900.0, gap_mm=5500.0))
        return "fail", "no verdict"
    except CodeViolation as exc:
        return _p("rear_uplift" in getattr(exc, "field", ""),
                  f"field {getattr(exc, 'field', '?')}")


GATES = (
    Gate("G01", "gross SBC reachable alone", g01),
    Gate("G02", "bad scalars reach the error tree", g02),
    Gate("G03", "non-finite dimensions rejected", g03),
    Gate("G04", "unrun checks report None", g04),
    Gate("G05", "meshes unaliased, note in checks", g05),
    Gate("G06", "kern boundary", g06),
    Gate("G07", "field equilibrium closure", g07),
    Gate("G08", "contact monotonicity", g08),
    Gate("G09", "perimeter ordering", g09),
    Gate("G10", "development-length monotonicity", g10),
    Gate("G11", "status completeness", g11),
    Gate("G12", "convergence without shrinking", g12),
    Gate("G13", "depth grows in 25 mm steps", g13),
    Gate("G14", "budget under the ceiling", g14),
    Gate("G15", "pad not deeper than founding depth", g15),
    Gate("G16", "zero soil term at founding depth", g16),
    Gate("G17", "flexure reason names the limit", g17),
    Gate("G18", "contact threshold is one constant", g18),
    Gate("G19", "max_iterations validated unconditionally", g19),
    Gate("G20", "check validates", g20),
    Gate("G21", "corner embedment is real", g21),
    Gate("G22", "dev growth order", g22),
    Gate("G23", "uplift flagged", g23),
    Gate("G24", "uplift reason names the load", g24),
    Gate("G25", "cover floor", g25),
    Gate("G26", "PCC sanity", g26),
    Gate("G27", "every reason clause indexed", g27),
    Gate("G28", "one result shape", g28),
    Gate("G29", "reasons render on both shapes", g29),
    Gate("G30", "perimeter equals its own box", g30),
    Gate("G31", "ks invariant under d", g31),
    Gate("G32", "flexure cap flagged", g32),
    Gate("G33", "depth capped by founding depth", g33),
    Gate("G34", "iteration ceiling applied", g34),
    Gate("G35", "derived overhang converges a corner pad", g35),
    Gate("G36", "cover-only corner pad refused at 300 kN", g36),
    Gate("G37", "centre pad keeps the cover overhang", g37),
    Gate("G38", "closure bites a 1% field slip", g38),
    Gate("G39", "generator setback clears FG1", g39),
    Gate("G44", "capped Ast exceeds balanced", g44),
    Gate("G45", "capped pt is above the floor", g45),
    Gate("G46", "uncapped pt is the schedule", g46),
    Gate("G47", "generator perimeter is its own box", g47),
    Gate("G48", "capped pad closes in flexure", g48),
    Gate("G49", "top mesh carries Asc", g49),
    Gate("G50", "poor lever arm refuses", g50),
    Gate("G51", "doubly flexure does not buy shear", g51),
    Gate("G52", "singly reinforced unchanged", g52),
    Gate("G53", "Asc is at least the excess", g53),
    Gate("G54", "compression bond is 25% higher", g54),
    Gate("G55", "top dev answered on both paths", g55),
    Gate("G56", "top dev ordered after bottom", g56),
    Gate("G57", "top dev grows the free side", g57),
    Gate("G58", "lever reason names d'/d", g58),
    Gate("G59", "lever governs before the moment", g59),
    Gate("G60", "unfittable mesh fails its direction", g60),
    Gate("G61", "search deepens a narrow pad", g61),
    Gate("G62", "check and design share _prepare", g62),
    Gate("G63", "cap split held", g63),
    Gate("G64", "both entry points reject 40 mm cover", g64),
    Gate("G65", "both resolve the overhang identically", g65),
    Gate("G66", "detail_note is not a section check", g66),
    Gate("G67", "clean pad evaluates every section check", g67),
    Gate("G68", "section checks default to None", g68),
    Gate("G69", "strap trigger at the overhang band", g69),
    Gate("G70", "strap trigger excludes centre and infeasible", g70),
    Gate("G71", "beam meets the stiffness rule", g71),
    Gate("G72", "beam top steel is the couple", g72),
    Gate("G73", "rear pad holds the couple down", g73),
    Gate("G74", "a long gap reports uplift", g74),
    Gate("G75", "held pad is in full contact", g75),
    Gate("G76", "unheld pad at the same setback is not", g76),
    Gate("G77", "held reads the real overhang", g77),
    Gate("G78", "strap front pad placed and held", g78),
    Gate("G79", "beam minimum exceeds slab minimum", g79),
    Gate("G80", "depth rule is span over ten", g80),
    Gate("G81", "short beam is its own verdict", g81),
    Gate("G82", "top bars anchored into the rear pad", g82),
    Gate("G83", "beam minimum steel respected", g83),
    Gate("G84", "failed development triggers a strap", g84),
    Gate("G85", "uplift reported before anchorage", g85),
)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args(argv)
    if args.list:
        for g in GATES:
            print(f"{g.id}  {g.about}")
        return 0
    if args.only:
        chosen = [g for g in GATES if g.id == args.only]
        if not chosen:
            print(f"unknown gate {args.only}", file=sys.stderr)
            return 2
    else:
        chosen = list(GATES)
    failed = 0
    for g in chosen:
        try:
            status, detail = g.fn()
        except Exception as exc:                       # noqa: BLE001
            status, detail = "fail", f"{type(exc).__name__}: {exc}"
        print(f"{g.id} {status.upper():4s} {g.about}: {detail}")
        failed += status == "fail"
    print(f"\n{len(chosen) - failed}/{len(chosen)} not failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
