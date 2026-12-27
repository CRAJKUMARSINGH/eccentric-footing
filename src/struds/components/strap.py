#!/usr/bin/env python3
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
#: Floor for a PINNED depth. An explicit depth has no growth loop behind it, so
#: it is judged against the stiffness a strap beam needs rather than the sizing
#: floor a searched section is allowed to start from.
STRAP_PINNED_DEPTH_RATIO = 6.0
BEAM_MIN_WIDTH_MM = 300.0
MIN_BEAM_CLEAR_MM = 150.0
BEAM_GROW_MM = 25.0
MAX_BEAM_DEPTH_MM = 2400.0
#: Below this the spacing is legal but cramped; reported, not enforced, because
#: a shallow pinned beam can rarely reach it.
MIN_PRACTICAL_STIRRUP_MM = 75.0
MIN_GAP_MM = 900.0
REAR_GROW_MM = 50.0


def needs_strap(result) -> bool:
    """True when a solved pad is a strap candidate rather than a setback pad.

    Reads a result dict, not the inputs, so it answers "is THIS pad's shape
    acceptable" rather than "might it be". A pad that fails is still judged —
    it is the pad the strap has to rescue, so the failure must not hide the
    overhang that caused it.

    A pad that has failed development is not a pad either, whatever its aspect —
    the free side is short, which is the same plot finding in a different
    costume.
    """
    geom = result.get("geometry") or {}
    if geom.get("position") not in ("edge_x", "edge_y"):
        return False
    length = geom.get("length_mm")
    width = geom.get("width_mm")
    if not length or not width:
        return False
    overhang = geom.get("outer_overhang_mm") or 0.0
    span = max(length, width)
    aspect = span / min(length, width)
    dev_ok = (result.get("checks") or {}).get("dev_ok", True)
    return (overhang > STRAP_TRIGGER_OVERHANG_MM
            or aspect > STRAP_TRIGGER_ASPECT
            or dev_ok is False)


TARGET_MU_RATIO = 0.75
#: d'/d past which the bottom steel is too close to the top to earn its place.
LEVER_MAX = 0.20


def _beam_depth(mu_kNm, b_mm, fck, fy, cover_mm, bar_dia, span_m):
    """Beam depth (mm) for the couple, with margin, raised to the stiffness rule.

    Sized to ``TARGET_MU_RATIO`` of Mu,lim so the section lands singly
    reinforced with headroom instead of exactly at the limit. The limit
    coefficient comes from the grade through ``is456.mu_lim``, not a 415
    constant: R falls with fy (0.138 at 415, 0.125 at 600), so a hardcoded 0.138
    sizes a 600-grade beam shallow and every such beam arrives doubly
    reinforced by accident.

    Returned unclamped so the caller can report it: past ``MAX_BEAM_DEPTH_MM``
    the section is out of working range and every number downstream of it is
    being read through a beam that will not behave.
    """
    r_lim = is456.mu_lim(1000.0, 1000.0, fck, fy) / (fck * 1000.0)
    d_req = math.sqrt(max(mu_kNm, 1e-9) * 1e6
                      / (TARGET_MU_RATIO * r_lim * fck * b_mm))
    depth = d_req + cover_mm + bar_dia / 2.0
    depth = max(depth, span_m * 1000.0 / STRAP_DEPTH_RATIO)
    # Keep the cover fraction inside LEVER_MAX, or a lightly loaded beam is born
    # already past the lever limit and refuses before it has done anything. A
    # pinned depth still has the ratio checked against it directly.
    depth = max(depth, (cover_mm + bar_dia / 2.0) * (1.0 + 1.0 / LEVER_MAX))
    return math.ceil(depth / BEAM_GROW_MM) * BEAM_GROW_MM

BEAM_MAX_WIDTH_RATIO = 0.6


def _beam_section(vu_kN, mu_kNm, seed_mm, max_mm, fck, fy, cover_mm, bar_dia,
                  span_m, fixed_depth_mm=None):
    """(width, depth, ast_top, asc, lever, fits, tv, tc) — the narrowest section
    at or above the seed that spaces its steel and holds its shear.

    The seed (column + 100) is a floor, not the answer. Width grows until the
    tension steel fits and the shear is within capacity, capped at ``max_mm``
    — the clear width the caller allows on the pad. ``fixed_depth_mm`` pins the
    depth and varies the width alone.

    Returns the last attempt when nothing fits, so the caller reports rather
    than loops forever.
    """
    width = max(seed_mm, BEAM_MIN_WIDTH_MM)
    last = None
    while True:
        depth = (fixed_depth_mm if fixed_depth_mm is not None else
                 _beam_depth(mu_kNm, width, fck, fy, cover_mm, bar_dia, span_m))
        d = depth - cover_mm - bar_dia / 2.0
        mu_lim = is456.mu_lim(width, d, fck, fy)
        ast, asc, _ratio, lever_ok = _ef._doubly(mu_kNm, width, d, cover_mm,
                                                bar_dia, fck, fy, mu_lim)
        ratio = (cover_mm + bar_dia / 2.0) / d if d > 0 else 0.0
        lever_ok = lever_ok and ratio <= LEVER_MAX
        ast = max(ast, is456.min_steel_beam(width, d, fy))
        try:
            is456.choose_bars(ast, width, bar_dia, cover_mm, max_spc=200.0, min_spc=25.0)
            fits = True
        except ValueError:
            fits = False
        tv = vu_kN * 1000.0 / (width * d)
        tc = is456.tau_c(ast / (width * d) * 100.0, fck)
        last = (width, depth, ast, asc, ratio, lever_ok, fits, tv, tc)
        if (fits and tv <= is456.tau_c_max(fck)) or width >= max_mm:
            return last
        width += BEAM_GROW_MM


REAR_MIN_MM = 300.0


def _rear_limit(front_m, gap_mm, rear_boundary_mm, max_dimension_mm):
    """Largest rear pad the plot and the cap allow (mm).

    The rear pad's far face sits ``front + gap + side`` from the front pad's
    outer face, so ``rear_boundary_mm`` is a hard ceiling on ``side``, not a
    hint. ``None`` leaves the plot unbounded and only the cap applies.
    """
    limit = float(max_dimension_mm)
    if rear_boundary_mm is not None:
        limit = min(limit, rear_boundary_mm - front_m * 1000.0 - gap_mm)
    return limit


def _rear_passes(start_mm, limit_mm):
    """Growth passes for the rear pad to reach the dimension cap, plus one so
    the final size is tested before the loop is abandoned.

    Derived, not fixed: 60 passes from a 1000 mm start tops out at 4000 mm,
    which is not the cap the uplift message quotes.
    """
    return math.ceil(max(limit_mm - start_mm, 0.0) / REAR_GROW_MM) + 1


def design_strap(P_kN, P2_kN=0.0, Mx_kNm=0.0, My_kNm=0.0,
                 col_x_mm=230.0, col_y_mm=300.0,
                 setback_mm=50.0, gap_mm=1500.0,
                 length_mm=2000.0, width_mm=2000.0, depth_mm=600.0,
                 net_sbc_kpa=None, sbc_gross_kpa=None, df_mm=1800.0,
                 fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=20.0,
                 beam_width_mm=None, beam_depth_mm=None,
                 gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
                 pcc_thk_mm=100.0, pcc_ext_mm=150.0, position="edge_y",
                 rear_boundary_mm=None, max_depth_mm=2000.0,
                 max_dimension_mm=_ef.MAX_DIMENSION_MM):
    """Design a strap footing: front pad, beam, rear pad, and the uplift check.

    ``setback_mm`` is the cover-only overhang the plot allows; ``gap_mm`` is the
    clear distance between the pads and must clear the beam. ``length_mm`` /
    ``width_mm`` / ``depth_mm`` are the front pad's starting size and are grown
    from there; for an ``edge_y`` strap ``width_mm`` runs along the strap. Raises
    ``CodeViolation`` with the last attempt in ``.result`` when the rear pad
    cannot hold the couple down inside the caps — that is a plot finding, not a
    code one, and the message says so.

    Past Mu,lim the beam goes doubly reinforced rather than being refused; the
    only flexure verdict is the lever arm, which is the point at which doubling
    up stops working and the beam has to deepen.

    Verdict order is rear fit, width, transverse, depth, lever, pinned depth,
    bar fit, shear, uplift, anchorage, front patch, rear pad.
    """
    if position not in ("edge_x", "edge_y"):
        raise InputError(f"a strap needs an edge position, got {position!r}",
                         field="position")
    if not isinstance(setback_mm, (int, float)) or isinstance(setback_mm, bool):
        raise InputError(f"setback_mm must be a number, got {setback_mm!r}",
                         field="setback_mm")
    if setback_mm <= 0.0:
        raise GeometryError(
            f"setback {setback_mm:g} mm is not positive — a strap needs a clear "
            f"distance from the column face to the plot", field="setback_mm")
    if rear_boundary_mm is not None and rear_boundary_mm <= 0.0:
        raise GeometryError(f"rear_boundary_mm {rear_boundary_mm:g} is not positive",
                            field="rear_boundary_mm")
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

    try:
        front = _ef._design_impl(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm,
                           length_mm=length_mm, width_mm=width_mm,
                           depth_mm=depth_mm,
                           net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa,
                           df_mm=df_mm, fck=fck, fy=fy, cover_mm=cover_mm,
                           bar_dia=bar_dia, gamma_concrete=gamma_concrete,
                           gamma_soil=gamma_soil, gamma_pcc=gamma_pcc,
                           pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm,
                           position=position, outer_overhang_mm=setback_mm,
                           held=True, max_depth_mm=max_depth_mm,
                           max_dimension_mm=max_dimension_mm)
    except CodeViolation as exc:
        # The front pad is a pad like any other and fails like one; report it as
        # a strap verdict with its own result rather than letting the exception
        # take the strap's findings with it.
        return {"type": "strap_footing", "position": position,
                "setback_mm": setback_mm, "gap_mm": gap_mm,
                "front": exc.result, "rear": None, "beam": None,
                "feasible": False, "governing": "front_pad",
                "infeasible_reason": f"front pad: {exc}"}
    fg = front["geometry"]
    L_f = (fg["width_mm"] if long_axis else fg["length_mm"]) / 1000.0
    _B_f = (fg["length_mm"] if long_axis else fg["width_mm"]) / 1000.0
    # Beam width is transverse to the strap, so it is compared with the pad
    # dimension it crosses.
    width_span = fg["length_mm"] if long_axis else fg["width_mm"]

    # Arm from the front pad centroid to the COLUMN CENTRE. ``setback_mm`` is a
    # clear face-to-face distance, so half the column comes off as well;
    # omitting it overstates the couple by col_span/2 (150 mm at a 300 column)
    # and sizes the beam and rear pad for a moment the footing never sees.
    e = L_f / 2.0 - setback_mm / 1000.0 - col_span / 2000.0
    if e <= 0.0:
        raise GeometryError(
            f"setback {setback_mm:.0f} mm plus half column {col_span / 2.0:.0f} mm "
            f"is past the front pad centroid at {L_f * 1000.0 / 2.0:.0f} mm — the "
            f"couple reverses and the beam would be in the wrong direction",
            field="setback_mm")
    g = is456.GAMMA_F
    mu_beam = g * P_kN * e
    span_m = e + gap_mm / 1000.0
    # Strap beam shear is the beam-end reaction from carrying the couple, not the
    # full column load. The column load goes into the front pad's soil; only the
    # couple reaction flows through the beam: Vu = Mu / (0.7 × l_eff) where
    # l_eff = e + gap (centre-to-centre of pads). Factor 0.7 is the standard
    # simply-supported effective span coefficient (IS 456 Cl 22.2(a)).
    # The generator's strap_design() uses the same formula.
    vu = mu_beam / (0.7 * span_m) if span_m > 0 else 0.0
    seed_b = max(BEAM_MIN_WIDTH_MM, col_span + 100.0)
    # The beam must leave a transverse cantilever each side, or the pad stops
    # behaving as a pad. The pad's bars sit BELOW the beam, so their development
    # is not shortened by it — the clear is for the cantilever, not the bars.
    width_cap = width_span - 2.0 * MIN_BEAM_CLEAR_MM
    if beam_width_mm is not None:
        # An explicit width is a decision, not a seed: hold it and let the
        # verdicts below say whether the pad can carry it.
        seed_b = beam_cap = float(beam_width_mm)
    else:
        beam_cap = min(width_span, width_cap)
    beam_b, depth, ast_top, asc_bot, lever_ratio, lever_ok, fits, tv, tc = _beam_section(
        vu, mu_beam, seed_b, beam_cap, fck, fy, cover_mm,
        bar_dia, span_m, fixed_depth_mm=beam_depth_mm)
    d_beam = depth - cover_mm - bar_dia / 2.0
    if d_beam <= 0:
        raise GeometryError(f"beam depth {depth:.0f} mm leaves no effective depth",
                            field="beam_depth_mm")
    depth_rule_ok = depth >= span_m * 1000.0 / STRAP_DEPTH_RATIO
    depth_max_ok = depth <= MAX_BEAM_DEPTH_MM
    mu_lim_beam = is456.mu_lim(beam_b, d_beam, fck, fy)
    # Past Mu,lim the excess goes into bottom steel at d' with the neutral axis
    # at xu,max (Annex G-1.2), the same construction the pad uses. Tension is at
    # the TOP of a hogging strap beam, so the compression steel is the bottom
    # layer — which is why the nominal bottom bars are the ones that become
    # real. ast_top already includes asc.
    doubly = asc_bot > 0.0
    # The top layer IS the couple and the bottom layer is nominal, so the top
    # must be the heavier of the two. Hold the bottom at its floor and keep a
    # clear step above it, or a lightly loaded strap reports two equal meshes
    # and the drawing cannot tell which face is the tension face.
    min_steel = is456.min_steel_beam(beam_b, d_beam, fy)
    ast_bottom = max(asc_bot, min_steel)
    ast_top = max(ast_top, ast_bottom * 1.25)
    # Shear capacity moves with the steel actually provided, so re-read it at
    # the final Ast rather than the section loop's.
    tv = vu * 1000.0 / (beam_b * d_beam)
    tc = is456.tau_c(ast_top / (beam_b * d_beam) * 100.0, fck)
    def _bars(ast, label):
        """(mesh, error). An unfittable layer is a verdict, not an exception —
        the same rule the pad uses, so the beam reports rather than escaping."""
        try:
            return (is456.choose_bars(ast, beam_b, bar_dia, cover_mm,
                                      max_spc=200.0, min_spc=25.0), None)
        except ValueError as exc:
            return dict(_ef._BLANK_MESH, dia_mm=bar_dia), f"{label} steel: {exc}"

    top, top_err = _bars(ast_top, "top")
    bottom, bottom_err = _bars(ast_bottom, "bottom")
    fit_ok = fits and top_err is None and bottom_err is None
    ld_top = is456.dev_length(fck, fy, bar_dia)
    bend = 8.0 * bar_dia
    # Shear reinforcement. tc is concrete alone; the excess goes into stirrups
    # (IS 456 Cl 40.4) rather than into a wider beam, which is what a strap beam
    # across a 1.5 m gap actually does — growing it instead produced 1.7 m wide
    # "beams" that then could not develop their top bars. tv past tau_c,max is
    # the only section failure left: no spacing recovers a section that small.
    #
    # Stirrup search: start at 2-legged T8 and step up diameter (T8→T10→T12→T16)
    # then legs (2→3→4) until the spacing meets the IS 456 limits.
    # IS 456 Cl 26.5.1.5: sv ≤ 0.75d  and sv ≤ 300 mm.
    # IS 456 Cl 40.4:     Asv/sv ≥ (tv - tc) × bw / (0.87 fy)
    # Minimum stirrup: Asv/(bw·sv) ≥ 0.4/(0.87·fy)  [Cl 26.5.1.6]
    _STIRRUP_DIAS = (8.0, 10.0, 12.0, 16.0)
    _STIRRUP_LEGS = (2, 3, 4)
    SV_MIN = 50.0

    stirrup_dia = 8.0
    stirrup_legs = 2
    asv = stirrup_legs * math.pi / 4.0 * stirrup_dia ** 2
    sv = SV_MIN
    stirrup_ok = False

    for _sdia in _STIRRUP_DIAS:
        for _slegs in _STIRRUP_LEGS:
            _asv = _slegs * math.pi / 4.0 * _sdia ** 2
            vs_kN_trial = max(tv - tc, 0.0) * beam_b * d_beam / 1000.0
            # Required spacing from shear demand
            if vs_kN_trial > 0.0:
                sv_trial = 0.87 * fy * _asv * d_beam / (vs_kN_trial * 1000.0)
            else:
                sv_trial = 0.75 * d_beam
            # Cap to code limits
            sv_trial = min(sv_trial, 0.75 * d_beam, 300.0)
            # Minimum from Cl 26.5.1.6
            sv_min_cl = 0.87 * fy * _asv / (0.4 * beam_b)
            sv_trial = min(sv_trial, sv_min_cl)
            # Round down to nearest 25 mm, floor at SV_MIN
            sv_trial = max(math.floor(sv_trial / 25.0) * 25.0, SV_MIN)
            # Accept this combination if spacing is achievable and within limits
            if sv_trial >= SV_MIN and sv_trial <= 0.75 * d_beam and tv <= is456.tau_c_max(fck):
                stirrup_dia = _sdia
                stirrup_legs = _slegs
                asv = _asv
                sv = sv_trial
                stirrup_ok = True
                break
        if stirrup_ok:
            break

    # If no combination worked (tv > tau_c,max), mark failed with last values
    if not stirrup_ok:
        # Keep best (largest dia + legs) for the report
        stirrup_dia = _STIRRUP_DIAS[-1]
        stirrup_legs = _STIRRUP_LEGS[-1]
        asv = stirrup_legs * math.pi / 4.0 * stirrup_dia ** 2
        vs_kN_trial = max(tv - tc, 0.0) * beam_b * d_beam / 1000.0
        sv = max(math.floor(
            (0.87 * fy * asv * d_beam / (vs_kN_trial * 1000.0)
             if vs_kN_trial > 0.0 else 0.75 * d_beam) / 25.0) * 25.0, SV_MIN)

    vs_kN = max(tv - tc, 0.0) * beam_b * d_beam / 1000.0
    sv_practical_ok = sv >= MIN_PRACTICAL_STIRRUP_MM
    beam_ok = stirrup_ok

    # Re-check the front pad against the BEAM as its loaded patch. The pad was
    # designed on the column patch, which is conservative, so this does not
    # usually fail — but the reported pad should describe the load path it has,
    # not one it does not.
    try:
        front = _ef._check_impl(
            P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm,
            length_mm=fg["length_mm"], width_mm=fg["width_mm"],
            depth_mm=fg["depth_mm"], net_sbc_kpa=net_sbc_kpa,
            sbc_gross_kpa=sbc_gross_kpa, df_mm=df_mm, fck=fck, fy=fy,
            cover_mm=cover_mm, bar_dia=bar_dia, gamma_concrete=gamma_concrete,
            gamma_soil=gamma_soil, gamma_pcc=gamma_pcc, pcc_thk_mm=pcc_thk_mm,
            pcc_ext_mm=pcc_ext_mm, position=position,
            outer_overhang_mm=setback_mm, held=True,
            patch_x_mm=beam_b,
            patch_y_mm=fg["width_mm"] - setback_mm - col_y_mm,
            patch_off_y_mm=(setback_mm + col_y_mm
                            + (fg["width_mm"] - setback_mm - col_y_mm) / 2.0
                            - fg["width_mm"] / 2.0))
    except GeometryError as exc:
        front = dict(front, feasible=False, governing="front_patch",
                     infeasible_reason=f"front pad: {exc}")

    # Rear pad: carries P2, its own weight, and the couple reaction, and must
    # stay in net compression. Grown in plan until it does.
    gc, gs, gp = gamma_concrete, gamma_soil, gamma_pcc
    rear = None
    limit_mm = _rear_limit(L_f, gap_mm, rear_boundary_mm, max_dimension_mm)
    # Start the rear pad at the size the TOP BARS need, not at the front pad's:
    # the couple is anchored into it, so a pad sized for compression alone
    # leaves the top steel short of its Ld and the beam cannot be built. Growth
    # below is then for hold-down alone; the rear boundary caps both.
    min_rear_mm = 2.0 * (ld_top + bend + cover_mm + beam_b / 2.0)
    side = min(max(L_f, 1.0, min_rear_mm / 1000.0), limit_mm / 1000.0)
    passes = (_rear_passes(side * 1000.0, limit_mm)
              if limit_mm >= REAR_MIN_MM else 0)
    for _ in range(passes):
        d_cc = L_f / 2.0 + gap_mm / 1000.0 + side / 2.0
        hold = P_kN * e / d_cc
        # The rear pad has no column: the beam bears on it, over beam_b square.
        # Passing the column dimensions instead understates the punching
        # perimeter and the bearing patch on the pad the couple lands on.
        try:
            rear = _ef._design_impl(P2_kN + hold, 0.0, 0.0, beam_b, beam_b,
                              length_mm=side * 1000.0, width_mm=side * 1000.0,
                              patch_x_mm=beam_b, patch_y_mm=side * 1000.0,
                              net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa,
                              df_mm=df_mm, fck=fck, fy=fy, cover_mm=cover_mm,
                              bar_dia=bar_dia, gamma_concrete=gc, gamma_soil=gs,
                              gamma_pcc=gp, pcc_thk_mm=pcc_thk_mm,
                              pcc_ext_mm=pcc_ext_mm, position="center",
                              max_depth_mm=max_depth_mm)
        except (CodeViolation, GeometryError):
            rear = None
        if rear and rear["loads"]["net_kN"] > 0.0:
            break
        if side * 1000.0 >= limit_mm:
            break
        rear = None
        side = min(side + REAR_GROW_MM / 1000.0, limit_mm / 1000.0)

    # The beam runs on the width axis for an edge_y strap and the length axis
    # for edge_x, so the rear pad is measured the same way.
    rear_span_dim = (rear["geometry"]["width_mm" if long_axis else "length_mm"]
                     if rear else 0.0)
    # Measured from the beam FACE, where the bars leave the beam, not from the
    # rear pad centroid — the centroid overstates the embedment by beam_b/2.
    # The centroid figure is kept alongside for the rear pad's own bar note.
    avail_anchor = (max(rear_span_dim / 2.0 - beam_b / 2.0 - cover_mm, 0.0)
                    if rear else 0.0)
    avail_anchor_centroid = (max(rear_span_dim / 2.0 - cover_mm, 0.0)
                             if rear else 0.0)
    top_anchored = bool(rear) and ld_top <= avail_anchor + bend

    result = {
        "type": "strap_footing",
        "position": position,
        "e_mm": round(e * 1000.0),
        "setback_mm": setback_mm, "gap_mm": gap_mm,
        "beam": {"width_mm": beam_b, "depth_mm": depth,
                 "depth_rule_mm": round(span_m * 1000.0 / STRAP_DEPTH_RATIO),
                 "depth_rule_ok": depth_rule_ok,
                 "depth_max_ok": depth_max_ok,
                 "Mu_kNm": round(mu_beam, 1), "Vu_kN": round(vu, 1),
                 "Mu_lim_kNm": round(mu_lim_beam, 1),
                 "flexure_ok": lever_ok, "doubly": doubly,
                 "asc_mm2": round(asc_bot, 0), "lever": round(lever_ratio, 3),
                 "tv": round(tv, 3), "tc": round(tc, 3),
                 "stirrup_dia_mm": stirrup_dia, "stirrup_legs": stirrup_legs,
                 "asv_mm2": round(asv, 0),
                 "vs_kN": round(vs_kN, 1), "sv_mm": round(sv, 0),
                 "stirrup_ok": stirrup_ok, "sv_practical_ok": sv_practical_ok,
                 "ld_top_mm": round(ld_top, 0), "avail_anchor_mm": round(avail_anchor, 0),
                 "avail_anchor_centroid_mm": round(avail_anchor_centroid, 0),
                 "bend_mm": round(bend, 0), "top_anchored": top_anchored,
                 "top": top, "bottom": bottom,
                 "fit_ok": fit_ok,
                 "ok": beam_ok and top_anchored and lever_ok and fit_ok},
        "front": front, "rear": rear,
        "feasible": False, "governing": None, "infeasible_reason": None,
    }
    # Advisory, not a verdict: the design is valid either way, but below the
    # trigger the plain pad is the cheaper instrument and the caller should be
    # told to check it before adopting this.
    if setback_mm < STRAP_TRIGGER_OVERHANG_MM:
        result["advisory"] = (
            f"setback {setback_mm:.0f} mm is under the "
            f"{STRAP_TRIGGER_OVERHANG_MM:.0f} mm trigger — eccentric_footing.design "
            f"may solve this as a plain setback pad for less; only the strap "
            f"carries the couple")
    if limit_mm < REAR_MIN_MM:
        result["governing"] = "rear_fit"
        result["infeasible_reason"] = (
            f"{limit_mm:.0f} mm left behind the {gap_mm:.0f} mm gap for a rear pad "
            f"(minimum {REAR_MIN_MM:.0f} mm) — move the strap forward, widen the "
            f"gap, or shorten the front pad")
        return result
    if beam_b > width_span:
        result["governing"] = "beam_width"
        result["infeasible_reason"] = (
            f"beam {beam_b:.0f} mm is wider than the {width_span:.0f} mm pad it "
            f"bears on — the seed is column {col_span:.0f} + 100, so the column "
            f"is too wide for this pad; widen the pad or state beam_width_mm")
        return result
    if width_cap < BEAM_MIN_WIDTH_MM:
        result["governing"] = "beam_transverse"
        result["infeasible_reason"] = (
            f"{width_span:.0f} mm pad leaves {width_cap:.0f} mm for a beam after "
            f"2 x {MIN_BEAM_CLEAR_MM:.0f} mm transverse clear (minimum "
            f"{BEAM_MIN_WIDTH_MM:.0f} mm) — lengthen the pad across the strap")
        return result
    if not depth_max_ok:
        result["governing"] = "beam_depth"
        result["infeasible_reason"] = (
            f"beam depth {depth:.0f} mm is past the {MAX_BEAM_DEPTH_MM:.0f} mm "
            f"working maximum at a {span_m * 1000.0:.0f} mm span — shorten the "
            f"span or split the strap")
        return result
    if not depth_rule_ok:
        result["governing"] = "beam_depth"
        result["infeasible_reason"] = (
            f"beam depth {depth:.0f} mm is under the {span_m * 1000.0 / STRAP_DEPTH_RATIO:.0f} "
            f"mm stiffness rule at a {span_m * 1000.0:.0f} mm span — the front pad "
            f"rotates and the concentric assumption stops holding")
        return result
    if not lever_ok:
        result["governing"] = "beam_flexure"
        result["infeasible_reason"] = (
            f"d'/d {lever_ratio:.3f} is past {LEVER_MAX:.2f} at {depth:.0f} mm — the bottom "
            f"steel sits too close to the top steel to earn its place, so the "
            f"section cannot go doubly and the beam must deepen")
        return result
    if (beam_depth_mm is not None
            and depth < span_m * 1000.0 / STRAP_PINNED_DEPTH_RATIO):
        result["governing"] = "beam_depth"
        result["infeasible_reason"] = (
            f"pinned beam depth {depth:.0f} mm is under the span/"
            f"{STRAP_PINNED_DEPTH_RATIO:.0f} floor at a {span_m * 1000.0:.0f} mm "
            f"span — deepen it or let the beam size itself")
        return result
    if not fit_ok:
        result["governing"] = "beam_fit"
        result["infeasible_reason"] = (
            f"{top_err or bottom_err} — the steel will not space in "
            f"{beam_b:.0f} mm, so widen the beam or drop the bar size")
        return result
    # Fit outranks shear: tau_c is read from the steel, so a section whose bars
    # cannot be placed has no shear capacity to report.
    if not beam_ok:
        result["governing"] = "beam_shear"
        result["infeasible_reason"] = (
            f"beam shear {tv:.2f} > {is456.tau_c_max(fck):.2f} N/mm2 at "
            f"{depth:.0f} x {beam_b:.0f} mm — too small for stirrups to recover")
        return result
    if rear is None or rear["loads"]["net_kN"] <= 0.0:
        result["governing"] = "rear_uplift"
        result["infeasible_reason"] = (
            f"couple {P_kN * e:.0f} kNm over {gap_mm:.0f} mm lifts the rear pad: "
            f"hold-down short at the {limit_mm:.0f} mm rear limit — widen the gap "
            f"or the plot")
        raise CodeViolation(result["infeasible_reason"],
                            field="gap_mm", result=result)
    if not top_anchored:
        result["governing"] = "beam_anchorage"
        result["infeasible_reason"] = (
            f"top Ld {ld_top:.0f} mm over {avail_anchor:.0f} mm into the rear pad "
            f"plus the {bend:.0f} mm bend")
        return result
    if not front["feasible"]:
        result["governing"] = "front_patch"
        result["infeasible_reason"] = (
            f"front pad under the {beam_b:.0f} mm beam: "
            f"{front['infeasible_reason']}")
        return result
    if not rear["feasible"]:
        result["governing"] = "rear_pad"
        result["infeasible_reason"] = f"rear pad: {rear['infeasible_reason']}"
        return result
    result["feasible"] = True
    return result
