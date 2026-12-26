#!/usr/bin/env python3
"""Rectangular pad-footing designer for axial load + biaxial moment.

Bearing is evaluated on a rigid pad with the exact partial-contact biaxial
pressure solver (ported from ``src/calculate.js``): trapezoidal pressure while
the resultant stays inside the kern, a triangular / partial-contact zone once it
leaves it (the soil cannot pull, IS 1904:2021 Cl 15). Boundary ("edge_x",
"edge_y", "corner") pads place the overhang on the constrained side(s), so the
column load is genuinely eccentric about the pad centroid. The overhang is
derived from the bearing requirement when the caller leaves it out: under
partial contact the compressed strip is pinned by the overhang and never by the
pad, so sizing alone cannot relieve bearing.

The section is then verified at ULS: one-way shear, punching (critical section at
d/2, clipped to the pad) and flexure in both directions, with the minimum slab
steel of IS 456 Cl 26.5.2.1. ULS demands are integrated from the solved pressure
field, not a uniform q_max surrogate. Flexure past Mu,lim goes doubly reinforced
(Annex G-1.2) rather than being floored, and the top steel gets its own
anchorage check.

``held`` marks a pad a strap is holding down: the placement eccentricity is
dropped from the bearing solve so the pressure stays uniform, while the real
per-side overhangs still govern development, punching and flexure.
"""
from __future__ import annotations

import dataclasses
import math
import numbers
import warnings
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum, auto

from ..errors import CodeViolation, GeometryError, InputError
from . import contact as _contact
from . import is456

_CORNERS = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))


def _qty_to_float(val, unit: str):
    """Coerce a ``Qty`` into the parameter's working unit, or pass through.

    ``design()`` and ``check()`` accept bare floats (the CLI path) and also
    ``Qty`` values (the IR/typed path — W1 fix). A ``Qty`` is converted to the
    unit the parameter is named for (``P_kN`` works in kN, ``length_mm`` in
    mm), so ``kN(500)`` yields 500.0 and ``m(2.2)`` handed to a ``*_mm``
    parameter yields 2200.0; dimension clashes raise the ``Qty`` unit error.
    Anything that is neither a number nor a ``Qty`` falls through for
    ``_validate`` to reject with its normal message.
    """
    try:
        from ..units.qty import Qty
    except ImportError:
        return val
    if isinstance(val, Qty):
        return val.value if val.unit == unit else val.to(unit).value
    return val

_CONTACT_OK = ("full_contact", "partial_contact")
CONTACT_MIN = 2.0 / 3.0   # IS 1904:2021 Cl 15, partial contact
_GOVERNING_ORDER = ("bearing_ok", "contact_ok",
                    "flexure_x_lever_ok", "flexure_y_lever_ok",
                    "punch_ok",
                    "oneway_x_ok", "oneway_y_ok",
                    "flexure_x_ok",
                    "flexure_y_ok",
                    "dev_ok", "dev_top_ok")
# col_bearing_ok is a reported check but NOT a growth governor — overstress is
# resolved via dowels (IS 456 Cl 34.4), not by resizing the pad.
_BLANK_MESH = {"dia_mm": 0.0, "n": 0, "spacing_mm": 0.0, "provided_mm2": 0.0}

#: status -> governing key, for the statuses that stop before the section checks
_STOP = {"no_net_compression": "bearing_ok",
         "resultant_at_or_beyond_edge": "bearing_ok",
         "pressure_solver_did_not_converge": "bearing_ok"}

GROW_PLAN_MM = 50.0
GROW_DEPTH_MM = 25.0
MIN_DEPTH_MM = 300.0
MAX_DIMENSION_MM = 6000.0
MAX_DEPTH_MM = 2000.0
# Hard ceiling on search passes. _budget() is the working limit and stays well
# under this; the ceiling only catches a pathological budget or an over-large
# caller request.
MAX_ITERATIONS = 200

#: Aspect cap used when deriving an overhang for an edge pad.
ASPECT_MAX_OVERHANG = 2.0

GAMMA_BANDS = {"gamma_concrete": (22.0, 26.0),
               "gamma_soil": (14.0, 22.0),
               "gamma_pcc": (20.0, 26.0)}


def bearing_pressure(P, length, width, ex=0.0, ey=0.0):
    """Rigid-pad service bearing pressures under axial load ``P`` (kN) and
    biaxial resultant eccentricities ``ex`` (along ``length``) / ``ey`` (along
    ``width``), all in metres.

    Delegates to the field-capable solver in :mod:`struds.components.contact`
    (closed-form kern plane, shrink-on-tension iteration, deterministic
    far-corner fallback) and additionally exposes the solved field as
    ``model`` so the ULS section checks can integrate the actual pressure
    diagram instead of a uniform ``q_max`` surrogate.
    """
    m = _contact.build_pressure(P, ex, ey, length, width)
    mean = P / (length * width) if length * width > 0.0 else 0.0
    # Four corner pressures, clockwise from the high corner: every status
    # carries the same shape so a schedule row never loses columns when the
    # solver withholds (pinned by test_every_status_has_the_same_keys).
    corners = [m.q_max, m.q_max, m.q_min, m.q_min]
    base = {"qmax": m.q_max, "qmin": m.q_min, "kern": m.kern, "mean": mean,
            "pressures": corners, "model": m}
    if m.status != "ok":
        status = {"no_vertical_load": "no_net_compression",
                  "resultant_at_or_beyond_edge": "resultant_at_or_beyond_edge",
                  "unconverged": "pressure_solver_did_not_converge"}.get(
                      m.reason, "pressure_solver_did_not_converge")
        reason = {"no_vertical_load": "net compression is zero",
                  "resultant_at_or_beyond_edge": (
                      f"resultant outside the pad: ex {ex * 1000:.0f} mm, "
                      f"ey {ey * 1000:.0f} mm on {length * 1000:.0f} x "
                      f"{width * 1000:.0f} mm"),
                  "unconverged": (
                      f"solver stalled at ex {ex * 1000:.0f} mm, "
                      f"ey {ey * 1000:.0f} mm")}.get(m.reason, m.reason)
        return dict(base, status=status, reason=reason, qmax=0.0, qmin=0.0,
                    pressures=[0.0, 0.0, 0.0, 0.0], mean=0.0,
                    contact_fraction=0.0)
    return dict(base, status="full_contact" if m.full_contact else "partial_contact",
                reason=None, contact_fraction=m.area_ratio)


# Ordered (key, default) table for the `checks` block. The default is the value a
# check carries before anything evaluates it; None marks it as unevaluated, so
# SECTION_CHECKS is derived from this table rather than kept beside it. Booleans
# default to False only where "not capped"/"not bent" is a true statement on a
# path that never evaluated anything.
_CHECK_FIELDS = (
    ("bearing_ok", None), ("qmax_kpa", 0.0), ("qmin_kpa", 0.0),
    ("sbc_gross_kpa", 0.0), ("contact_fraction", 0.0), ("contact_ok", None),
    ("oneway_x_tv", 0.0), ("oneway_x_tc", 0.0), ("oneway_x_pt", 0.0),
    ("oneway_x_ok", None),
    ("oneway_y_tv", 0.0), ("oneway_y_tc", 0.0), ("oneway_y_pt", 0.0),
    ("oneway_y_ok", None),
    ("punch_perimeter_m", 0.0), ("punch_tv", 0.0), ("punch_tau_all", 0.0),
    ("punch_ok", None),
    ("flexure_x_Mu", 0.0), ("flexure_y_Mu", 0.0),
    ("flexure_x_Mu_lim", 0.0), ("flexure_y_Mu_lim", 0.0),
    ("flexure_x_lever", 0.0), ("flexure_y_lever", 0.0),
    ("flexure_x_lever_ok", None), ("flexure_y_lever_ok", None),
    ("flexure_x_ok", None), ("flexure_y_ok", None),
    ("flexure_x_ast_capped", False), ("flexure_y_ast_capped", False),
    ("flexure_x_asc_mm2", 0.0), ("flexure_y_asc_mm2", 0.0),
    ("dev_ld_mm", 0.0), ("dev_avail_mm", 0.0), ("dev_bend_mm", 0.0),
    ("dev_mode", ""), ("dev_ok", None),
    ("dev_top_ld_mm", 0.0), ("dev_top_ok", None), ("dev_top_mode", ""),
    ("col_bearing_sig_mpa", 0.0), ("col_bearing_all_mpa", 0.0),
    ("col_bearing_ok", None),
    # A note, not a verdict: "" keeps it out of SECTION_CHECKS.
    ("detail_note", ""),
)
SECTION_CHECKS = frozenset(
    key for key, default in _CHECK_FIELDS
    if default is None and key not in {"bearing_ok", "contact_ok"}
)


@dataclass(frozen=True, slots=True)
class _Attempt:
    """One geometry at one load. Everything `_check` needs, in caller units."""

    P_kN: float
    Mx_kNm: float
    My_kNm: float
    length_mm: float
    width_mm: float
    depth_mm: float
    col_x_mm: float
    col_y_mm: float
    patch_x_mm: float                # loaded patch; the column unless overridden
    patch_y_mm: float
    patch_off_x_mm: float | None     # patch centre from the pad centre; the
    patch_off_y_mm: float | None     # column's own offset when None
    position: str
    outer_overhang_mm: float
    net_sbc_kpa: float | None
    sbc_gross_kpa: float | None
    df_mm: float
    fck: float
    fy: float
    cover_mm: float
    bar_dia: float
    gamma_concrete: float
    gamma_soil: float
    gamma_pcc: float
    pcc_thk_mm: float
    pcc_ext_mm: float
    held: bool

    @classmethod
    def of(cls, **kw) -> _Attempt:
        return cls(**kw)

    def sized(self, length_mm, width_mm, depth_mm) -> _Attempt:
        return dataclasses.replace(self, length_mm=length_mm, width_mm=width_mm,
                                   depth_mm=depth_mm)

    @property
    def geom(self) -> tuple[float, float, float]:
        return (self.length_mm, self.width_mm, self.depth_mm)

    def solved(self) -> _Solved:
        L, B, D = self.length_mm / 1000.0, self.width_mm / 1000.0, self.depth_mm / 1000.0
        cx, cy = self.col_x_mm / 1000.0, self.col_y_mm / 1000.0
        d = (self.depth_mm - self.cover_mm - self.bar_dia / 2.0) / 1000.0
        outer = self.outer_overhang_mm / 1000.0
        sbc_gross = (self.sbc_gross_kpa if self.sbc_gross_kpa is not None
                     else self.net_sbc_kpa + self.gamma_soil * (self.df_mm / 1000.0))
        sw = (self.gamma_concrete * L * B * D
              + self.gamma_pcc * (L + 2 * self.pcc_ext_mm / 1000.0)
              * (B + 2 * self.pcc_ext_mm / 1000.0) * (self.pcc_thk_mm / 1000.0)
              + self.gamma_soil * L * B * max(0.0, self.df_mm / 1000.0 - D))
        Ptot = self.P_kN + sw
        xl, xr, yb, yt, eg_x, eg_y = _projections(L, B, cx, cy, self.position, outer)
        uplift = self.P_kN < 0.0
        if uplift:
            ex = ey = 0.0
        else:
            # `held` drops the PLACEMENT eccentricity only. The applied moment
            # still reaches the soil: the strap holds the pad concentric, not
            # moment-free.
            ex = (0.0 if self.held else eg_x) + self.My_kNm / Ptot
            ey = (0.0 if self.held else eg_y) + self.Mx_kNm / Ptot
        return _Solved(L=L, B=B, D=D, cx=cx, cy=cy, d=d, outer=outer, ex=ex, ey=ey,
                       sbc_gross=sbc_gross, xl=xl, xr=xr, yb=yb, yt=yt, sw=sw,
                       Ptot=Ptot, uplift=uplift, eg_x=eg_x, eg_y=eg_y, held=self.held)


@dataclass(frozen=True, slots=True)
class _Solved:
    """The derived scalars for one attempt: SI where it divides, plan geometry."""

    L: float
    B: float
    D: float
    cx: float
    cy: float
    d: float
    outer: float
    ex: float
    ey: float
    sbc_gross: float
    xl: float
    xr: float
    yb: float
    yt: float
    sw: float
    Ptot: float
    uplift: bool
    eg_x: float
    eg_y: float
    held: bool


def _projections(length, width, col_x, col_y, position, outer):
    """Per-side overhangs and geometric eccentricities (m) for a pad position."""
    if position in ("edge_x", "corner"):
        xl, xr = outer, length - outer - col_x
    else:
        xl = xr = (length - col_x) / 2.0
    if position in ("edge_y", "corner"):
        yb, yt = outer, width - outer - col_y
    else:
        yb = yt = (width - col_y) / 2.0
    return xl, xr, yb, yt, (xl - xr) / 2.0, (yb - yt) / 2.0


def _envelope(attempt, k, bp):
    """Result skeleton shared by the stop path and the section path.

    Every key either path can emit is created here, so the two shapes cannot
    drift and the JSON key order stays stable for review. Defaults in
    _CHECK_FIELDS are all immutable scalars; a dict default must be copied.
    """
    return {
        "type": "pad_footing",
        "geometry": {"length_mm": attempt.length_mm, "width_mm": attempt.width_mm,
                     "depth_mm": attempt.depth_mm,
                     "col_x_mm": attempt.col_x_mm, "col_y_mm": attempt.col_y_mm,
                     "patch_mm": [round(attempt.patch_x_mm),
                                  round(attempt.patch_y_mm)],
                     "d_mm": round(k.d * 1000.0),
                     "position": attempt.position,
                     "outer_overhang_mm": attempt.outer_overhang_mm,
                     "overhang_mm": {"x_left": round(k.xl * 1000), "x_right": round(k.xr * 1000),
                                     "y_bot": round(k.yb * 1000), "y_top": round(k.yt * 1000)}},
        "loads": {"P_kN": attempt.P_kN, "Mx_kNm": attempt.Mx_kNm,
                  "My_kNm": attempt.My_kNm,
                  "self_weight_kN": round(k.sw, 2), "P_total_kN": round(k.Ptot, 2),
                  "net_kN": round(k.Ptot - k.sw, 2), "uplift": k.uplift,
                  "held": k.held, "eg_mm": [round(k.eg_x * 1000), round(k.eg_y * 1000)],
                  "ex_mm": round(k.ex * 1000), "ey_mm": round(k.ey * 1000),
                  "kern_m": round(bp.get("kern", 0.0), 3), "mode": bp["status"]},
        "mesh": {"along_x": dict(_BLANK_MESH), "along_y": dict(_BLANK_MESH),
                 "along_x_top": dict(_BLANK_MESH), "along_y_top": dict(_BLANK_MESH)},
        "checks": {key: default for key, default in _CHECK_FIELDS},
        "feasible": False,
        "governing": None,
        "unevaluated": [],
        "infeasible_reason": None,
    }


def _stop(out, bp, k):
    """Fill the verdict and the two checks a bearing stop can still answer."""
    fraction = round(bp.get("contact_fraction", 0.0), 3)
    out["checks"].update({
        "bearing_ok": False,
        "sbc_gross_kpa": round(k.sbc_gross, 1),
        "contact_fraction": fraction,
        "contact_ok": fraction >= CONTACT_MIN - 1e-6,
    })
    out["governing"] = _STOP.get(bp["status"], "bearing_ok")
    out["unevaluated"] = sorted(SECTION_CHECKS)
    out["infeasible_reason"] = (
        f"net uplift: applied {k.Ptot - k.sw:.1f} kN is held by "
        f"{k.sw:.1f} kN self-weight" if k.uplift
        else bp.get("reason") or bp["status"])
    return out


def _bearing_only(attempt, bp):
    """Result dict for a pad that never reached the section checks."""
    k = attempt.solved()
    return _stop(_envelope(attempt, k, bp), bp, k)


# col_bearing_ok and uplift sit in _REASONS without being governing keys:
# the first is advisory (dowels, Cl 34.4) and the second is reached from
# _stop. Pinned by test_reason_table_covers_the_order.
_REASONS: dict[str, tuple[str, object]] = {
    "bearing_ok": ("34.1", lambda c, bp: (
        f"qmax {c['qmax_kpa']} > SBC {c['sbc_gross_kpa']} kPa")),
    "contact_ok": ("34.1", lambda c, bp: (
        f"contact {c['contact_fraction']:.2f} < {CONTACT_MIN:.3f}")),
    "punch_ok": ("31.6.3", lambda c, bp: (
        f"punching {c['punch_tv']} > {c['punch_tau_all']} N/mm2")),
    "oneway_x_ok": ("34.2.4", lambda c, bp: (
        f"one-way shear x {c['oneway_x_tv']} > {c['oneway_x_tc']} N/mm2")),
    "oneway_y_ok": ("34.2.4", lambda c, bp: (
        f"one-way shear y {c['oneway_y_tv']} > {c['oneway_y_tc']} N/mm2")),
    "flexure_x_lever_ok": ("38.1", lambda c, bp: (
        f"d'/d {c['flexure_x_lever']:.3f} > 0.20 — compression steel too "
        f"close to the tension steel, deepen")),
    "flexure_y_lever_ok": ("38.1", lambda c, bp: (
        f"d'/d {c['flexure_y_lever']:.3f} > 0.20 — compression steel too "
        f"close to the tension steel, deepen")),
    "flexure_x_ok": ("38.1", lambda c, bp: (
        f"Mu,x {c['flexure_x_Mu']} > Mu,lim {c['flexure_x_Mu_lim']} kNm")),
    "flexure_y_ok": ("38.1", lambda c, bp: (
        f"Mu,y {c['flexure_y_Mu']} > Mu,lim {c['flexure_y_Mu_lim']} kNm")),
    "dev_ok": ("26.2.1", lambda c, bp: (
        f"Ld {c['dev_ld_mm']} mm over {c['dev_avail_mm']} mm embed")),
    "dev_top_ok": ("26.2.1", lambda c, bp: (
        f"top Ld {c['dev_top_ld_mm']} mm over {c['dev_avail_mm']} mm embed")),
    "col_bearing_ok": ("34.4", lambda c, bp: (
        f"column bearing {c['col_bearing_sig_mpa']} > {c['col_bearing_all_mpa']} MPa")),
    "uplift": ("34.1", lambda c, bp: (
        f"net uplift: P_total {c['P_total_kN']} kN below the footing self-weight")),
}


def _punch_perimeter(col_x, col_y, d, xl, xr, yb, yt,
                     patch_x=None, patch_y=None, off_x=None, off_y=None):
    """Punching perimeter (m) at d/2 from the loaded face, clipped to the pad.

    ``col_x``/``col_y`` are millimetres; ``d`` and the four overhangs are
    metres, matching the mixed units both call sites already carry (the gate
    harness pins this contract). The perimeter is returned in metres.

    The clipped arms are taken from the PAD-FACE CLEARANCE of the loaded patch,
    not from the pad's own overhangs alone: a patch wider than the column, or
    moved off-centre toward an edge, brings its faces nearer that edge, so the
    critical section on that side runs at the patch face (IS 456 Cl 31.6.2).
    A side lying on the pad face is not counted, which is what makes an edge
    patch 3-sided and a corner patch 2-sided.
    """
    cx_m, cy_m = col_x / 1000.0, col_y / 1000.0
    px = cx_m if patch_x is None else patch_x / 1000.0
    py = cy_m if patch_y is None else patch_y / 1000.0
    # Patch centre from the pad centre along each axis (m). The default places
    # the column against the (xl, yb) corner, exactly as _check derives it.
    half = d / 2.0
    # Pad spans along each axis (m), from the overhangs and the column.
    span_x = xl + cx_m + xr
    span_y = yb + cy_m + yt
    if off_x is None:
        off_x = (xl + cx_m / 2.0) - span_x / 2.0
    if off_y is None:
        off_y = (yb + cy_m / 2.0) - span_y / 2.0
    # Face clearance per side: pad face to the nearer PATCH face (m). With the
    # patch equal to the column these reduce exactly to xl/xr/yb/yt, so the
    # column-only call sites keep their historical numbers; a wider or shifted
    # patch eats into the clearance on the side it moves toward, which is the
    # clipping Cl 31.6.2 asks for.
    cl_x = max(0.0, span_x / 2.0 + off_x - px / 2.0)
    cr_x = max(0.0, span_x / 2.0 - off_x - px / 2.0)
    cb_y = max(0.0, span_y / 2.0 + off_y - py / 2.0)
    ct_y = max(0.0, span_y / 2.0 - off_y - py / 2.0)
    ax = (min(half, cl_x), min(half, cr_x))
    ay = (min(half, cb_y), min(half, ct_y))
    n_x = (cl_x >= half) + (cr_x >= half)
    n_y = (cb_y >= half) + (ct_y >= half)
    return n_x * (cy_m + ay[0] + ay[1]) + n_y * (cx_m + ax[0] + ax[1])


def _punch_tau_all(col_x, col_y, fck):
    """Two-way shear capacity (N/mm2) with the IS 456 Cl 31.6.3.1 ks factor.

    beta_c is the short-over-long side of the COLUMN section, not of the column
    plus d; taking it from the latter pulls the ratio toward 1 and trips the ks
    cap on every slender column.

    ks is derived for a 4-sided critical section and is kept on clipped ones
    too. On a corner pad that is conservative — IS 456 does not give a
    perimeter-reduction factor, and dropping ks would raise capacity on the
    shape least able to justify it.
    """
    beta_c = min(col_x, col_y) / max(col_x, col_y)
    ks = min(1.0, 0.5 + beta_c)
    return ks * min(0.25 * math.sqrt(fck), is456.tau_c_max(fck))


def _steel_stress(eps, fy):
    """Compression-steel stress (N/mm2) at strain ``eps``, IS 456 Fig 23 held
    elastic to 0.87 fy. Above that the curve rises to fy; holding it is the
    conservative branch."""
    return min(0.87 * fy, max(eps, 0.0) * 2.0e5)


def _fsc(d_mm, cover_mm, bar_dia, fy):
    """Compression-steel stress (N/mm2) at d', neutral axis at xu,max."""
    xu_max = is456.xu_max_ratio(fy) * d_mm
    return _steel_stress(0.0035 * (1.0 - (cover_mm + bar_dia / 2.0) / xu_max), fy)


def _tension_steel(M_kNm, b_mm, d_mm, fck, fy, cover_mm, bar_dia, mu_lim):
    """Tension steel the moment actually needs, singly below Mu,lim and Ast
    including the Asc share above it — the number tau_c must be read at."""
    return _doubly(M_kNm, b_mm, d_mm, cover_mm, bar_dia, fck, fy, mu_lim)[0]


def _doubly(M_kNm, b_mm, d_mm, cover_mm, bar_dia, fck, fy, mu_lim):
    """(Ast, Asc, d'/d, lever_ok) — singly while it can, doubly past Mu,lim.

    Past Mu,lim the excess is carried by compression steel at d' with the
    neutral axis at xu,max (Annex G-1.2), so the section stops being a note and
    becomes a design. ``lever_ok`` is False when the lever arm has gone: at
    d'/d above 0.20 the compression steel is too close to the tension steel to
    earn its place, and the pad must deepen. That is reported as its own verdict
    so the reason names the lever arm rather than the moment.

    Ast already includes Asc — the code adds the same excess to both faces —
    so the caller reads tau_c at the returned Ast.
    """
    if M_kNm <= mu_lim:
        return is456.flexure_ast(M_kNm, b_mm, d_mm, fck, fy), 0.0, 0.0, True
    ast_lim = is456.flexure_ast(mu_lim, b_mm, d_mm, fck, fy)
    d_prime = cover_mm + bar_dia / 2.0
    fsc = _fsc(d_mm, cover_mm, bar_dia, fy)
    lever = d_mm - d_prime
    ratio = d_prime / d_mm
    if fsc <= 1e-9 or lever <= 0.0:
        return ast_lim, 0.0, ratio, False
    asc = (M_kNm - mu_lim) * 1e6 / (fsc * lever)
    return ast_lim + asc, asc, ratio, ratio <= 0.20


def _dev_top(bar_dia, fsc, fck):
    """Compression development length (mm). Bond is raised 25% for compression
    bars (IS 456 Cl 26.2.1) and the stress is fsc, not 0.87 fy."""
    return bar_dia * fsc / (4.0 * 1.25 * is456.tau_bd(fck))


def _growth_order(governing, ex_mm, ey_mm, position, L, B):
    """Axes to grow, in priority order, for the governing failure.

    Bearing failures want a bigger plan area, and on a boundary pad only the
    free side can move. Section failures want depth, which also relieves
    bearing, so the pad is the fallback once depth is capped. Development length
    is the exception: it needs plan on the free side and depth is inert.
    """
    if governing in ("dev_ok", "dev_top_ok"):
        if position == "edge_x":
            return ("L", "B", "D")
        if position == "edge_y":
            return ("B", "L", "D")
        return ("L", "B", "D") if abs(ex_mm) * B >= abs(ey_mm) * L else ("B", "L", "D")
    if governing in ("bearing_ok", "contact_ok"):
        if position == "edge_x":
            return ("L", "D", "B")
        if position == "edge_y":
            return ("B", "D", "L")
        if position == "corner":
            # Both axes are free but eccentricity grows with the span. Grow the
            # axis whose eccentricity is further from its kern limit first, so
            # the two reach the partial-contact band together instead of one
            # axis running off to the cap while the other stays small.
            rx = 6.0 * abs(ex_mm) / L if L > 0.0 else 0.0
            ry = 6.0 * abs(ey_mm) / B if B > 0.0 else 0.0
            return ("B", "L", "D") if ry < rx else ("L", "B", "D")
        return ("L", "B", "D") if abs(ex_mm) * B >= abs(ey_mm) * L else ("B", "L", "D")
    return ("D", "L", "B")


def _budget(geom, position):
    """Passes needed to walk every axis to its cap, plus a margin for oscillation."""
    length_mm, width_mm, depth_mm = geom
    return (math.ceil(max(MAX_DEPTH_MM - depth_mm, 0.0) / GROW_DEPTH_MM)
            + math.ceil(max(MAX_DIMENSION_MM - max(length_mm, width_mm), 0.0)
                        / GROW_PLAN_MM)
            + 8)


def _iterations(geom, position, requested):
    """Passes for this search: the request, else the derived budget, clamped to
    the MAX_ITERATIONS ceiling.

    The ceiling applies to both so no caller can run an unbounded search. When
    it binds, design() reports the clamp in the violation message.
    """
    budget = requested if requested is not None else _budget(geom, position)
    return min(budget, MAX_ITERATIONS)


def _min_overhang(P_kN, sbc_gross, depth_mm, gamma_concrete, col_x, col_y, position):
    """Smallest constrained-side overhang (mm) at which bearing can ever pass.

    Under partial contact Lc = 3(xl + cx/2) and Bc = 3(yb + cy/2) — neither
    contains the pad dimension — so qmax tends to 2*P/(Lc*Bc) + 2*gamma*D
    however large the pad grows. Sizing is futile until Lc*Bc clears the
    demand, so this solves for the overhang that reaches it.

    For edge positions (one constrained side) the cover-only 50 mm setback
    already sits inside the kern for the loads in this project, so the formula
    is not needed and would over-state the demand. Those positions return 50 mm,
    matching the generator's ``outer_overhang`` (which always returns COV).

    For a corner pad (two constrained sides) the derivation is genuine: both
    constrained-side overhangs equal ov, and the minimum contact-area condition
    (2·ov + cx)(2·ov + cy) = 2·P / sbc_gross gives the quadratic below. The
    formula uses sbc_gross directly (without subtracting 2·gamma·D) so the
    initial estimate is on the optimistic side and the search corrects it.

    Returns 50 mm for a centre pad, where the overhang is not used.
    """
    if position in ("center", "edge_x", "edge_y"):
        return 50.0
    # Corner pad: solve (2·ov + cx)(2·ov + cy) = 2·P / sbc_gross for ov.
    head = sbc_gross
    if head <= 0.0:
        raise GeometryError(
            f"gross SBC {sbc_gross:.1f} kPa is not positive", field="sbc_gross_kpa")
    area = 2.0 * max(P_kN, 0.0) / head
    cx, cy = col_x / 1000.0, col_y / 1000.0
    disc = (cx - cy) ** 2 + 4.0 * area
    ov = (-(cx + cy) + math.sqrt(disc)) / 4.0
    return max(50.0, ov * 1000.0)


def _resolve_overhang(P_kN, sbc_gross, depth_mm, gamma_concrete, col_x_mm,
                      col_y_mm, position, outer_overhang_mm, length_mm, width_mm):
    """Derive the overhang when the caller left it None, then check it fits."""
    if outer_overhang_mm is not None:
        return outer_overhang_mm
    outer = _min_overhang(P_kN, sbc_gross, depth_mm, gamma_concrete, col_x_mm,
                          col_y_mm, position)
    for side, span, col in (("length", length_mm, col_x_mm),
                            ("width", width_mm, col_y_mm)):
        constrained = position == "corner" or position == f"edge_{side[0]}"
        if constrained and span - outer <= col:
            raise GeometryError(
                f"derived outer overhang {outer:.0f} mm leaves no pad under the "
                f"column in {span:.0f} mm — lengthen the pad or set "
                f"outer_overhang_mm", field="outer_overhang_mm")
    return outer


def _grow(geom, governing, ex_mm, ey_mm, position, max_dimension_mm=None,
          max_depth_mm=None, remaining=None):
    """Next geometry, or the same tuple when every axis is capped.

    Caps default to the module ceilings so a direct probe call keeps working.
    ``remaining`` (passes left in this search) also treats an axis as capped
    when it cannot reach its cap within the passes it has left — otherwise a
    huge explicit cap turns into an iteration-exhaustion report instead of the
    cap finding the caller asked for.
    """
    max_dimension_mm = MAX_DIMENSION_MM if max_dimension_mm is None else max_dimension_mm
    max_depth_mm = MAX_DEPTH_MM if max_depth_mm is None else max_depth_mm
    L, B, D = geom

    def _headroom(span, cap, step):
        if span >= cap - 1e-9:
            return 0
        need = math.ceil((cap - span) / step)
        if remaining is not None and need > remaining:
            return 0
        return need

    for axis in _growth_order(governing, ex_mm, ey_mm, position, L, B):
        if axis == "L" and _headroom(L, max_dimension_mm, GROW_PLAN_MM):
            return (L + GROW_PLAN_MM, B, D)
        if axis == "B" and _headroom(B, max_dimension_mm, GROW_PLAN_MM):
            return (L, B + GROW_PLAN_MM, D)
        if axis == "D" and _headroom(D, max_depth_mm, GROW_DEPTH_MM):
            return (L, B, D + GROW_DEPTH_MM)
    return geom


def _positive(**vals):
    for name, value in vals.items():
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise InputError(f"{name} must be a number, got {value!r}", field=name)
        if not math.isfinite(value) or value <= 0:
            raise InputError(f"{field} must be positive and finite, got {value!r}",
                             field=field)


def _validate_material(fck, fy, bar_dia):
    """Grade and steel sanity, after geometry so the message is the first fault."""
    _positive(fck=fck, fy=fy)
    if not 15.0 <= fck <= 60.0:
        raise InputError(f"fck {fck:g} is outside 15-60 MPa", field="fck")
    if not 250.0 <= fy <= 600.0:
        raise InputError(f"fy {fy:g} is outside 250-600 MPa", field="fy")
    if bar_dia not in (8, 10, 12, 16, 20, 25, 32):
        raise InputError(f"bar_dia {bar_dia:g} is not a stock size", field="bar_dia")


def _validate_weights(**weights):
    for name, value in weights.items():
        low, high = GAMMA_BANDS[name]
        if not low <= value <= high:
            raise InputError(
                f"{field} {value:g} kN/m3 is outside {low:g}-{high:g}", field=field)


def _validate_caps(max_dimension_mm, max_depth_mm):
    """Reject a cap the search cannot use. Pinning a cap below the start is
    allowed — that is how a caller asks whether a given size is enough."""
    for name, value in (("max_dimension_mm", max_dimension_mm),
                        ("max_depth_mm", max_depth_mm)):
        if not isinstance(value, numbers.Real) or isinstance(value, bool) or value <= 0:
            raise InputError(f"{name} must be a positive number, got {value!r}",
                             field=name)


def _validate(P_kN, length_mm, width_mm, depth_mm, col_x_mm, col_y_mm, cover_mm,
              bar_dia, outer_overhang_mm, position, net_sbc_kpa, sbc_gross_kpa,
              df_mm, pcc_thk_mm, pcc_ext_mm):
    if isinstance(P_kN, bool) or not isinstance(P_kN, numbers.Real):
        raise InputError(f"P_kN must be a number, got {P_kN!r}", field="P_kN")
    _positive(length_mm=length_mm, width_mm=width_mm, depth_mm=depth_mm,
              col_x_mm=col_x_mm, col_y_mm=col_y_mm, bar_dia=bar_dia)
    if cover_mm < 0:
        raise InputError(f"cover_mm cannot be negative, got {cover_mm!r}",
                         field="cover_mm")
    if cover_mm < 50.0:
        raise GeometryError(
            f"cover {cover_mm:g} mm is under the 50 mm earth-face minimum "
            f"(IS 456 Cl 34.1.2)", field="cover_mm")
    d = depth_mm - cover_mm - bar_dia / 2.0
    if d <= 0:
        raise GeometryError(
            f"cover {cover_mm} + half bar {bar_dia / 2:.0f} leaves no effective depth "
            f"in {depth_mm} mm", field="depth_mm")
    if depth_mm < MIN_DEPTH_MM:
        raise GeometryError(
            f"{depth_mm:.0f} mm pad leaves no effective depth for punching — "
            f"under the {MIN_DEPTH_MM:.0f} mm minimum", field="depth_mm")
    if length_mm <= col_x_mm or width_mm <= col_y_mm:
        raise GeometryError(
            f"{length_mm} x {width_mm} mm pad is smaller than the "
            f"{col_x_mm} x {col_y_mm} mm column", field="length_mm")
    if position not in ("center", "edge_x", "edge_y", "corner"):
        raise InputError(f"unknown position {position!r}", field="position")
    if outer_overhang_mm is not None:      # None => derived, checked after
        if position in ("edge_x", "corner") and length_mm - outer_overhang_mm <= col_x_mm:
            raise GeometryError(f"outer overhang {outer_overhang_mm} mm leaves no pad "
                                f"under the column in {length_mm} mm",
                                field="outer_overhang_mm")
        if position in ("edge_y", "corner") and width_mm - outer_overhang_mm <= col_y_mm:
            raise GeometryError(f"outer overhang {outer_overhang_mm} mm leaves no pad "
                                f"under the column in {width_mm} mm",
                                field="outer_overhang_mm")
    if pcc_thk_mm <= 0:
        raise GeometryError(f"pcc_thk_mm must be positive, got {pcc_thk_mm!r}",
                            field="pcc_thk_mm")
    if pcc_ext_mm < 0:
        raise GeometryError(f"pcc_ext_mm cannot be negative, got {pcc_ext_mm!r}",
                            field="pcc_ext_mm")
    if isinstance(df_mm, bool) or not isinstance(df_mm, numbers.Real):
        raise InputError(f"df_mm must be a number, got {df_mm!r}", field="df_mm")
    if df_mm <= 0:
        raise InputError(f"df_mm must be positive, got {df_mm!r}", field="df_mm")
    if depth_mm > df_mm:
        raise GeometryError(
            f"{depth_mm:.0f} mm pad projects below the {df_mm:.0f} mm founding "
            f"depth — deepen Df or thin the pad", field="depth_mm")
    if sbc_gross_kpa is not None and net_sbc_kpa is not None:
        raise InputError("give net_sbc_kpa or sbc_gross_kpa, not both", field="net_sbc_kpa")
    if sbc_gross_kpa is None and (net_sbc_kpa is None or net_sbc_kpa <= 0):
        raise InputError(
            f"net SBC {net_sbc_kpa!r} kPa is not positive and no gross SBC was given",
            field="net_sbc_kpa")


def _build_attempt(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm, length_mm, width_mm,
                   depth_mm, net_sbc_kpa, sbc_gross_kpa, df_mm, fck, fy, cover_mm,
                   bar_dia, gamma_concrete, gamma_soil, gamma_pcc, pcc_thk_mm,
                   pcc_ext_mm, position, outer_overhang_mm, held,
                   patch_x_mm, patch_y_mm, patch_off_x_mm, patch_off_y_mm):
    return _Attempt.of(
        P_kN=P_kN, Mx_kNm=Mx_kNm, My_kNm=My_kNm, length_mm=length_mm,
        width_mm=width_mm, depth_mm=depth_mm, col_x_mm=col_x_mm, col_y_mm=col_y_mm,
        patch_x_mm=patch_x_mm, patch_y_mm=patch_y_mm,
        patch_off_x_mm=patch_off_x_mm, patch_off_y_mm=patch_off_y_mm,
        position=position, outer_overhang_mm=outer_overhang_mm,
        net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa, df_mm=df_mm,
        fck=fck, fy=fy, cover_mm=cover_mm, bar_dia=bar_dia,
        gamma_concrete=gamma_concrete, gamma_soil=gamma_soil, gamma_pcc=gamma_pcc,
        pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm, held=held)


def _prepare(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm, length_mm, width_mm,
             depth_mm, net_sbc_kpa, sbc_gross_kpa, df_mm, fck, fy, cover_mm,
             bar_dia, gamma_concrete, gamma_soil, gamma_pcc, pcc_thk_mm,
             pcc_ext_mm, position, outer_overhang_mm, held,
             patch_x_mm=None, patch_y_mm=None, patch_off_x_mm=None,
             patch_off_y_mm=None):
    """Validate, resolve the overhang, and return the attempt.

    The single path both entry points take, so `check` and `design` cannot drift
    apart in what they accept. Caps are `design`-only and stay there.
    """
    # W1 fix: coerce Qty values into each parameter's working unit so
    # design() and check() accept bare floats (CLI path) or typed Qty
    # values (IR/typed path) interchangeably.
    P_kN          = _qty_to_float(P_kN, "kN")
    Mx_kNm        = _qty_to_float(Mx_kNm, "kNm")
    My_kNm        = _qty_to_float(My_kNm, "kNm")
    col_x_mm      = _qty_to_float(col_x_mm, "mm")
    col_y_mm      = _qty_to_float(col_y_mm, "mm")
    length_mm     = _qty_to_float(length_mm, "mm")
    width_mm      = _qty_to_float(width_mm, "mm")
    depth_mm      = _qty_to_float(depth_mm, "mm")
    if net_sbc_kpa is not None:
        net_sbc_kpa = _qty_to_float(net_sbc_kpa, "kPa")
    if sbc_gross_kpa is not None:
        sbc_gross_kpa = _qty_to_float(sbc_gross_kpa, "kPa")
    df_mm         = _qty_to_float(df_mm, "mm")
    if outer_overhang_mm is not None:
        outer_overhang_mm = _qty_to_float(outer_overhang_mm, "mm")
    if patch_x_mm is not None:
        patch_x_mm = _qty_to_float(patch_x_mm, "mm")
    if patch_y_mm is not None:
        patch_y_mm = _qty_to_float(patch_y_mm, "mm")
    if patch_off_x_mm is not None:
        patch_off_x_mm = _qty_to_float(patch_off_x_mm, "mm")
    if patch_off_y_mm is not None:
        patch_off_y_mm = _qty_to_float(patch_off_y_mm, "mm")

    if not isinstance(held, bool):
        raise InputError(f"held must be a bool, got {held!r}", field="held")
    _validate(P_kN, length_mm, width_mm, depth_mm, col_x_mm, col_y_mm, cover_mm,
              bar_dia, outer_overhang_mm, position, net_sbc_kpa, sbc_gross_kpa,
              df_mm, pcc_thk_mm, pcc_ext_mm)
    _validate_material(fck, fy, bar_dia)
    _validate_weights(gamma_concrete=gamma_concrete, gamma_soil=gamma_soil,
                      gamma_pcc=gamma_pcc)
    patch_x_mm = col_x_mm if patch_x_mm is None else patch_x_mm
    patch_y_mm = col_y_mm if patch_y_mm is None else patch_y_mm
    if patch_x_mm < col_x_mm or patch_y_mm < col_y_mm:
        raise GeometryError(
            f"patch {patch_x_mm:g} x {patch_y_mm:g} mm is smaller than the "
            f"{col_x_mm:g} x {col_y_mm:g} mm column", field="patch_x_mm")
    if patch_x_mm > length_mm or patch_y_mm > width_mm:
        raise GeometryError(
            f"patch {patch_x_mm:g} x {patch_y_mm:g} mm runs off the "
            f"{length_mm:g} x {width_mm:g} mm pad", field="patch_x_mm")
    for axis, off, size, span in (("x", patch_off_x_mm, patch_x_mm, length_mm),
                                  ("y", patch_off_y_mm, patch_y_mm, width_mm)):
        if off is None:
            continue
        if (off - size / 2.0 < -span / 2.0 - 1e-6
                or off + size / 2.0 > span / 2.0 + 1e-6):
            raise GeometryError(
                f"patch sits {off:g} mm from centre and runs off the {span:g} mm "
                f"pad in {axis}", field=f"patch_off_{axis}_mm")
    sbc_gross = (sbc_gross_kpa if sbc_gross_kpa is not None
                 else net_sbc_kpa + gamma_soil * (df_mm / 1000.0))
    outer_overhang_mm = _resolve_overhang(
        P_kN, sbc_gross, depth_mm, gamma_concrete, col_x_mm, col_y_mm, position,
        outer_overhang_mm, length_mm, width_mm)
    return _build_attempt(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm, length_mm,
                          width_mm, depth_mm, net_sbc_kpa, sbc_gross_kpa, df_mm,
                          fck, fy, cover_mm, bar_dia, gamma_concrete, gamma_soil,
                          gamma_pcc, pcc_thk_mm, pcc_ext_mm, position,
                          outer_overhang_mm, held, patch_x_mm, patch_y_mm,
                          patch_off_x_mm, patch_off_y_mm)


def _design_impl(P_kN, Mx_kNm=0.0, My_kNm=0.0, col_x_mm=230.0, col_y_mm=300.0,
           length_mm=2000.0, width_mm=2000.0, depth_mm=600.0,
           net_sbc_kpa=None, sbc_gross_kpa=None, df_mm=750.0,
           fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
           gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
           pcc_thk_mm=100.0, pcc_ext_mm=150.0,
           position="center", outer_overhang_mm=None, held=False,
           patch_x_mm=None, patch_y_mm=None, patch_off_x_mm=None,
           patch_off_y_mm=None,
           iterate=True, max_iterations=None,
           max_dimension_mm=MAX_DIMENSION_MM, max_depth_mm=MAX_DEPTH_MM):
    """Engine implementation of ``design`` — callers should use the
    deprecated-kwargs adapter ``design`` or ``struds.api.design``."""
    # W1 fix: coerce Qty inputs into the working units before any arithmetic.
    P_kN      = _qty_to_float(P_kN, "kN")
    Mx_kNm    = _qty_to_float(Mx_kNm, "kNm")
    My_kNm    = _qty_to_float(My_kNm, "kNm")
    col_x_mm  = _qty_to_float(col_x_mm, "mm")
    col_y_mm  = _qty_to_float(col_y_mm, "mm")
    length_mm = _qty_to_float(length_mm, "mm")
    width_mm  = _qty_to_float(width_mm, "mm")
    depth_mm  = _qty_to_float(depth_mm, "mm")
    if net_sbc_kpa is not None:
        net_sbc_kpa = _qty_to_float(net_sbc_kpa, "kPa")
    if sbc_gross_kpa is not None:
        sbc_gross_kpa = _qty_to_float(sbc_gross_kpa, "kPa")
    df_mm             = _qty_to_float(df_mm, "mm")
    max_dimension_mm  = _qty_to_float(max_dimension_mm, "mm")
    max_depth_mm      = _qty_to_float(max_depth_mm, "mm")
    if outer_overhang_mm is not None:
        outer_overhang_mm = _qty_to_float(outer_overhang_mm, "mm")
    _validate_caps(max_dimension_mm, max_depth_mm)
    if max_iterations is not None:
        if isinstance(max_iterations, bool) or not isinstance(max_iterations, numbers.Integral):
            raise InputError(
                f"max_iterations must be a positive integer, got {max_iterations!r}",
                field="max_iterations")
        if max_iterations < 1:
            raise InputError(
                f"max_iterations must be a positive integer, got {max_iterations!r}",
                field="max_iterations")
    # The tighter of the two ceilings binds, and the message says which one it was.
    depth_cap = min(max_depth_mm, df_mm)
    base = _prepare(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm, length_mm, width_mm,
                    depth_mm, net_sbc_kpa, sbc_gross_kpa, df_mm, fck, fy, cover_mm,
                    bar_dia, gamma_concrete, gamma_soil, gamma_pcc, pcc_thk_mm,
                    pcc_ext_mm, position, outer_overhang_mm, held,
                    patch_x_mm, patch_y_mm, patch_off_x_mm, patch_off_y_mm)
    geom = (length_mm, width_mm, depth_mm)
    passes = _iterations(geom, position, max_iterations)
    seen = {geom}
    last = None
    for _pass in range(passes if iterate else 1):
        last = _check(base.sized(*geom))
        if last["feasible"] or not iterate:
            return last
        nxt = _grow(geom, last["governing"], last["loads"]["ex_mm"],
                    last["loads"]["ey_mm"], position, max_dimension_mm, depth_cap,
                    remaining=passes - _pass)
        if nxt == geom:
            raise CodeViolation(
                f"{last['governing']} at every cap "
                f"({max_dimension_mm:.0f} mm plan, {depth_cap:.0f} mm depth"
                f"{' — capped by founding depth' if depth_cap < max_depth_mm else ''}): "
                f"{last['infeasible_reason']}", field=last["governing"], result=last)
        if nxt in seen:
            raise CodeViolation(
                f"search oscillates between {geom} and {nxt}: "
                f"{last['infeasible_reason']}", field=last["governing"], result=last)
        seen.add(nxt)
        geom = nxt
    clamp = (f" (ceiling {MAX_ITERATIONS}; asked for {max_iterations})"
             if max_iterations is not None and max_iterations > passes else "")
    raise CodeViolation(
        f"{passes} iterations without convergence{clamp}, last "
        f"{last['governing']}: {last['infeasible_reason']}",
        field=last["governing"], result=last)


def _check_impl(P_kN, Mx_kNm=0.0, My_kNm=0.0, col_x_mm=230.0, col_y_mm=300.0,
          length_mm=2000.0, width_mm=2000.0, depth_mm=600.0,
          net_sbc_kpa=None, sbc_gross_kpa=None, df_mm=750.0,
          fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
          gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
          pcc_thk_mm=100.0, pcc_ext_mm=150.0,
          position="center", outer_overhang_mm=None, held=False,
          patch_x_mm=None, patch_y_mm=None, patch_off_x_mm=None,
          patch_off_y_mm=None):
    """Engine implementation of ``check`` — callers should use the
    deprecated-kwargs adapter ``check`` or ``struds.api.check``."""
    return _check(_prepare(P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm, length_mm,
                           width_mm, depth_mm, net_sbc_kpa, sbc_gross_kpa, df_mm,
                           fck, fy, cover_mm, bar_dia, gamma_concrete, gamma_soil,
                           gamma_pcc, pcc_thk_mm, pcc_ext_mm, position,
                           outer_overhang_mm, held,
                           patch_x_mm, patch_y_mm, patch_off_x_mm, patch_off_y_mm))


# ---------------------------------------------------------------------------
# Deprecated kwargs adapter
#
# ``design()`` / ``check()`` below warn and delegate to the typed API
# (``struds.api``) whenever the call fits the ``DesignRequest`` surface.
# Anything the typed facade cannot express — held pads, patch loads, a
# gross-SBC basis, non-default Df/bar/weights/PCC — stays on the engine
# path unchanged.  One implementation, two entry points; the adapter owns
# no arithmetic.
# ---------------------------------------------------------------------------

_TYPED_POS = {
    "center": "interior", "interior": "interior",
    "edge": "edge_x", "edge_x": "edge_x",
    "edge_y": "edge_y", "corner": "corner",
}

# kwargs the typed facade cannot express; delegation requires each to hold
# its engine default.  (name -> (default, coercion unit; "" = compare raw))
_TYPED_SAFE = {
    "sbc_gross_kpa": (None, "kPa"),
    "df_mm": (750.0, "mm"),
    "bar_dia": (12.0, ""),
    "gamma_concrete": (25.0, ""),
    "gamma_pcc": (24.0, ""),
    "pcc_thk_mm": (100.0, "mm"),
    "pcc_ext_mm": (150.0, "mm"),
    "held": (False, ""),
    "patch_x_mm": (None, "mm"),
    "patch_y_mm": (None, "mm"),
    "patch_off_x_mm": (None, "mm"),
    "patch_off_y_mm": (None, "mm"),
}


def _warn_deprecated(fn: str) -> None:
    warnings.warn(
        f"eccentric_footing.{fn}() is deprecated; use "
        "struds.api.design()/check() with a DesignRequest instead.",
        DeprecationWarning, stacklevel=3)


def _f(val, unit: str):
    """Coerce a possibly-Qty value for request construction."""
    return _qty_to_float(val, unit)


def _within_typed(kw: dict):
    """Return the typed position when ``kw`` fits DesignRequest, else None."""
    pos = _TYPED_POS.get(kw["position"])
    if pos is None:
        return None
    ov = kw.get("outer_overhang_mm")
    if ov is not None:
        try:
            _f(ov, "mm")
        except Exception:
            return None
        # design_typed forwards the overhang only for edge positions
        if pos not in ("edge_x", "edge_y"):
            return None
    for name, (default, unit) in _TYPED_SAFE.items():
        v = kw.get(name, default)
        if unit:
            try:
                v = _f(v, unit)
            except Exception:
                return None
        if v != default:
            return None
    return pos


def _request_from_kw(kw: dict, pos: str):
    """Map validated legacy kwargs onto a :class:`DesignRequest`."""
    ov = kw.get("outer_overhang_mm")
    mi = kw.get("max_iterations")
    if mi is None:
        # Mirror the engine's derived pass budget so delegation is exact.
        mi = _iterations(
            (_f(kw["length_mm"], "mm"), _f(kw["width_mm"], "mm"),
             _f(kw["depth_mm"], "mm")),
            kw["position"], None)
    elif isinstance(mi, bool) or not isinstance(mi, numbers.Integral) or mi < 1:
        return None
    return DesignRequest(
        column=ColumnStub(
            bx=_f(kw["col_x_mm"], "mm"), by=_f(kw["col_y_mm"], "mm"),
            cover_mm=_f(kw["cover_mm"], "mm")),
        loads=Loads(N=_f(kw["P_kN"], "kN"), Mx=_f(kw["Mx_kNm"], "kNm"),
                    My=_f(kw["My_kNm"], "kNm")),
        soil=Soil(sbc_kpa=_f(kw["net_sbc_kpa"], "kPa"),
                  gamma_soil=_f(kw["gamma_soil"], "")),
        material=Material(fck=_f(kw["fck"], ""), fy=_f(kw["fy"], "")),
        constraints=Constraints(
            position=pos,
            outer_overhang_mm=(None if ov is None else _f(ov, "mm")),
            max_depth_mm=_f(kw.get("max_depth_mm", MAX_DEPTH_MM), "mm"),
            max_plan_mm=_f(kw.get("max_dimension_mm", MAX_DIMENSION_MM), "mm"),
            max_iterations=int(mi)),
        start_L=_f(kw["length_mm"], "mm"),
        start_B=_f(kw["width_mm"], "mm"),
        start_D=_f(kw["depth_mm"], "mm"),
    )


def design(P_kN, Mx_kNm=0.0, My_kNm=0.0, col_x_mm=230.0, col_y_mm=300.0,
           length_mm=2000.0, width_mm=2000.0, depth_mm=600.0,
           net_sbc_kpa=None, sbc_gross_kpa=None, df_mm=750.0,
           fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
           gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
           pcc_thk_mm=100.0, pcc_ext_mm=150.0,
           position="center", outer_overhang_mm=None, held=False,
           patch_x_mm=None, patch_y_mm=None, patch_off_x_mm=None,
           patch_off_y_mm=None,
           iterate=True, max_iterations=None,
           max_dimension_mm=MAX_DIMENSION_MM, max_depth_mm=MAX_DEPTH_MM):
    """Deprecated kwargs adapter — prefer ``struds.api.design``.

    Proportion a rectangular pad footing under service axial + biaxial
    moment.  Delegates to the typed API when the call fits the
    ``DesignRequest`` surface; otherwise runs the engine path unchanged.
    Returns the engine's result dict either way.
    """
    _warn_deprecated("design")
    kw = dict(P_kN=P_kN, Mx_kNm=Mx_kNm, My_kNm=My_kNm,
              col_x_mm=col_x_mm, col_y_mm=col_y_mm,
              length_mm=length_mm, width_mm=width_mm, depth_mm=depth_mm,
              net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa,
              df_mm=df_mm, fck=fck, fy=fy, cover_mm=cover_mm,
              bar_dia=bar_dia, gamma_concrete=gamma_concrete,
              gamma_soil=gamma_soil, gamma_pcc=gamma_pcc,
              pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm,
              position=position, outer_overhang_mm=outer_overhang_mm,
              held=held, patch_x_mm=patch_x_mm, patch_y_mm=patch_y_mm,
              patch_off_x_mm=patch_off_x_mm, patch_off_y_mm=patch_off_y_mm,
              max_dimension_mm=max_dimension_mm, max_depth_mm=max_depth_mm,
              max_iterations=max_iterations)
    pos = _within_typed(kw)
    if pos is not None:
        try:
            req = _request_from_kw(kw, pos)
        except Exception:
            req = None
        if req is not None:
            return design_typed(req, iterate=iterate).raw
    return _design_impl(
        P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm,
        length_mm=length_mm, width_mm=width_mm, depth_mm=depth_mm,
        net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa, df_mm=df_mm,
        fck=fck, fy=fy, cover_mm=cover_mm, bar_dia=bar_dia,
        gamma_concrete=gamma_concrete, gamma_soil=gamma_soil,
        gamma_pcc=gamma_pcc, pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm,
        position=position, outer_overhang_mm=outer_overhang_mm, held=held,
        patch_x_mm=patch_x_mm, patch_y_mm=patch_y_mm,
        patch_off_x_mm=patch_off_x_mm, patch_off_y_mm=patch_off_y_mm,
        iterate=iterate, max_iterations=max_iterations,
        max_dimension_mm=max_dimension_mm, max_depth_mm=max_depth_mm)


def check(P_kN, Mx_kNm=0.0, My_kNm=0.0, col_x_mm=230.0, col_y_mm=300.0,
          length_mm=2000.0, width_mm=2000.0, depth_mm=600.0,
          net_sbc_kpa=None, sbc_gross_kpa=None, df_mm=750.0,
          fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
          gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
          pcc_thk_mm=100.0, pcc_ext_mm=150.0,
          position="center", outer_overhang_mm=None, held=False,
          patch_x_mm=None, patch_y_mm=None, patch_off_x_mm=None,
          patch_off_y_mm=None):
    """Deprecated kwargs adapter — prefer ``struds.api.check``.

    Single-pass verdict on one stated geometry; returns the engine's
    result dict.  Delegates to the typed API when the call fits the
    ``DesignRequest`` surface.
    """
    _warn_deprecated("check")
    kw = dict(P_kN=P_kN, Mx_kNm=Mx_kNm, My_kNm=My_kNm,
              col_x_mm=col_x_mm, col_y_mm=col_y_mm,
              length_mm=length_mm, width_mm=width_mm, depth_mm=depth_mm,
              net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa,
              df_mm=df_mm, fck=fck, fy=fy, cover_mm=cover_mm,
              bar_dia=bar_dia, gamma_concrete=gamma_concrete,
              gamma_soil=gamma_soil, gamma_pcc=gamma_pcc,
              pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm,
              position=position, outer_overhang_mm=outer_overhang_mm,
              held=held, patch_x_mm=patch_x_mm, patch_y_mm=patch_y_mm,
              patch_off_x_mm=patch_off_x_mm, patch_off_y_mm=patch_off_y_mm,
              max_dimension_mm=MAX_DIMENSION_MM, max_depth_mm=MAX_DEPTH_MM,
              max_iterations=None)
    pos = _within_typed(kw)
    if pos is not None:
        try:
            req = _request_from_kw(kw, pos)
        except Exception:
            req = None
        if req is not None:
            return check_typed(req, length_mm, width_mm, depth_mm).raw
    return _check_impl(
        P_kN, Mx_kNm, My_kNm, col_x_mm, col_y_mm,
        length_mm=length_mm, width_mm=width_mm, depth_mm=depth_mm,
        net_sbc_kpa=net_sbc_kpa, sbc_gross_kpa=sbc_gross_kpa, df_mm=df_mm,
        fck=fck, fy=fy, cover_mm=cover_mm, bar_dia=bar_dia,
        gamma_concrete=gamma_concrete, gamma_soil=gamma_soil,
        gamma_pcc=gamma_pcc, pcc_thk_mm=pcc_thk_mm, pcc_ext_mm=pcc_ext_mm,
        position=position, outer_overhang_mm=outer_overhang_mm, held=held,
        patch_x_mm=patch_x_mm, patch_y_mm=patch_y_mm,
        patch_off_x_mm=patch_off_x_mm, patch_off_y_mm=patch_off_y_mm)


def _check(attempt):
    """One evaluation. Assumes the caller validated."""
    a = attempt
    k = a.solved()
    bp = bearing_pressure(k.Ptot, k.L, k.B, k.ex, k.ey)
    out = _envelope(a, k, bp)
    if k.uplift or bp["status"] not in _CONTACT_OK:
        return _stop(out, bp, k)

    # ── ULS section checks, integrated from the solved pressure field ─────────
    field = bp["model"]
    # The patch carries its own position. The column's offset is the fallback,
    # not the rule: a beam patch runs from the column's rear face to the pad
    # edge, so its centre is not the column's.
    off_x = (k.xl + k.cx / 2.0 - k.L / 2.0 if a.patch_off_x_mm is None
             else a.patch_off_x_mm / 1000.0)
    off_y = (k.yb + k.cy / 2.0 - k.B / 2.0 if a.patch_off_y_mm is None
             else a.patch_off_y_mm / 1000.0)
    dem = _contact.section_demands(field, a.patch_x_mm, a.patch_y_mm,
                                   off_x, off_y,
                                   k.d * 1000.0, k.d * 1000.0)
    g = is456.GAMMA_F
    Mu_x = g * dem["Mu_along_l"]           # total kN*m at the column faces
    Mu_y = g * dem["Mu_along_b"]
    mu_lim_x = is456.mu_lim(a.width_mm, k.d * 1000.0, a.fck, a.fy)
    mu_lim_y = is456.mu_lim(a.length_mm, k.d * 1000.0, a.fck, a.fy)
    # Past Mu,lim the section goes doubly reinforced rather than floored, so the
    # demand is designed and Ast already carries the Asc share.
    ast_x, asc_x, ratio_x, lever_x_ok = _doubly(
        Mu_x, a.width_mm, k.d * 1000.0, a.cover_mm, a.bar_dia, a.fck, a.fy, mu_lim_x)
    ast_y, asc_y, ratio_y, lever_y_ok = _doubly(
        Mu_y, a.length_mm, k.d * 1000.0, a.cover_mm, a.bar_dia, a.fck, a.fy, mu_lim_y)
    cap_x, cap_y = asc_x > 0.0, asc_y > 0.0
    ast_x = max(ast_x, is456.min_steel_slab(a.width_mm, a.depth_mm, a.fy))
    ast_y = max(ast_y, is456.min_steel_slab(a.length_mm, a.depth_mm, a.fy))
    notes = []
    if a.held:
        notes.append("bearing held uniform by the strap; the beam carries the couple")
    for axis, cap, asc, mu, lim in (("x", cap_x, asc_x, Mu_x, mu_lim_x),
                                    ("y", cap_y, asc_y, Mu_y, mu_lim_y)):
        if cap:
            notes.append(f"flexure {axis}: doubly reinforced, Asc {asc:.0f} mm2 "
                         f"top over the column ({mu:.0f} > {lim:.0f} kNm)")

    # Stock bar sizes, ascending. When the stated bar_dia cannot space the
    # compression or tension steel in a doubly-reinforced section, the schedule
    # is repeated at the next size up. The same dia is tried on both faces
    # together so the note is clean; the search path keeps the stated dia.
    _BAR_SIZES = (8, 10, 12, 16, 20, 25, 32)

    # Each face independently: a mesh that will not fit fails THAT direction's
    # flexure, so the search deepens instead of shipping a blank mesh.
    def _fit(ast, asc, span, cap, axis):
        # Tension mesh — may bump size for doubly reinforced sections where ast
        # includes the Asc share and the demand is therefore higher.
        bottom = None
        bottom_dia = a.bar_dia
        for _d in _BAR_SIZES:
            if _d < bottom_dia:
                continue
            try:
                bottom = is456.choose_bars(ast, span, _d, a.cover_mm, max_spc=200.0)
                if _d > bottom_dia:
                    notes.append(f"flexure {axis} bottom: bumped to {_d} mm for "
                                 f"Ast {ast:.0f} mm2 in {span:.0f} mm")
                break
            except ValueError:
                continue
        if bottom is None:
            notes.append(f"flexure {axis}: Ast {ast:.0f} mm2 cannot fit in "
                         f"{span:.0f} mm even at 32 mm — widen the pad")
            return (dict(_BLANK_MESH, dia_mm=32),
                    dict(_BLANK_MESH, dia_mm=32), False)
        if not cap:
            return bottom, dict(_BLANK_MESH), True
        # Compression steel: start at the stated dia and bump up if needed.
        top_dia = a.bar_dia
        top = None
        for _d in _BAR_SIZES:
            if _d < top_dia:
                continue
            try:
                top = is456.choose_bars(asc, span, _d, a.cover_mm, max_spc=200.0)
                if _d > top_dia:
                    notes.append(f"flexure {axis} top: bumped to {_d} mm for Asc "
                                 f"{asc:.0f} mm2 in {span:.0f} mm")
                break
            except ValueError:
                continue
        if top is None:
            notes.append(f"flexure {axis} top: Asc {asc:.0f} mm2 cannot fit in "
                         f"{span:.0f} mm even at 32 mm — widen the pad")
            return bottom, dict(_BLANK_MESH, dia_mm=32), False
        return bottom, top, True

    mesh_x, mesh_x_top, fit_x = _fit(ast_x, asc_x, a.width_mm, cap_x, "x")
    mesh_y, mesh_y_top, fit_y = _fit(ast_y, asc_y, a.length_mm, cap_y, "y")
    flex_x_ok = True
    flex_y_ok = True

    # One-way shear (critical section at distance d from the column face).
    vx = g * dem["Vu_along_l"]
    vy = g * dem["Vu_along_b"]
    tv_x = vx * 1000.0 / (k.B * 1000.0 * k.d * 1000.0)
    tv_y = vy * 1000.0 / (k.L * 1000.0 * k.d * 1000.0)
    # tau_c is read at the steel the MOMENT needs, which on a doubly reinforced
    # direction is Ast including the Asc share.
    pt_x = ast_x / (a.width_mm * k.d * 1000.0) * 100.0
    pt_y = ast_y / (a.length_mm * k.d * 1000.0) * 100.0
    tc_x, tc_y = is456.tau_c(pt_x, a.fck), is456.tau_c(pt_y, a.fck)
    # Punching shear on the perimeter of the same clipped box Vu_punch came
    # from, taken at the loaded patch with its own position.
    per = _punch_perimeter(a.patch_x_mm, a.patch_y_mm, k.d, k.xl, k.xr, k.yb, k.yt,
                           patch_x=a.patch_x_mm, patch_y=a.patch_y_mm,
                           off_x=off_x, off_y=off_y)
    vp = g * dem["Vu_punch"]
    tv_p = vp / (per * k.d * 1000.0) if per * k.d > 0 else 1e9
    tau_all_p = _punch_tau_all(a.patch_x_mm, a.patch_y_mm, a.fck)
    # Development length, measured on each direction's free side; the worse one
    # governs. A held pad anchors on the FRONT side only — the strap holds the
    # boundary face at the setback, so the embedment a bar can actually buy
    # there is the setback less the cover, while the free-side cantilevers still
    # govern flexure and punching. An unheld pad reports the larger cantilever,
    # which is the side its governing mesh direction anchors along. A 90-degree
    # bend contributes 8 phi (IS 456 Cl 26.2.2.1).
    avail_x = max(k.xr * 1000.0 - a.cover_mm, 0.0)
    avail_y = max(k.yt * 1000.0 - a.cover_mm, 0.0)
    if a.held:
        # The strap holds the boundary face at the setback; the embedment a bar
        # can buy on that FRONT side is the setback less cover. Report it as
        # the pad's development availability while the verdict itself still
        # reads the free-side cantilevers, which are what the mesh anchors on.
        dev_embed_reported = max(a.outer_overhang_mm - a.cover_mm, 0.0)
    else:
        dev_embed_reported = max(avail_x, avail_y)
    avail_embed = min(avail_x, avail_y)
    bend = 8.0 * a.bar_dia
    ld = is456.dev_length(a.fck, a.fy, a.bar_dia)
    dev_ok = ld <= avail_embed + bend
    dev_mode = "straight" if ld <= avail_embed else "bent"
    # Top steel anchors along its own direction, so each face uses its own
    # cantilever. No Asc means nothing to anchor, which is a pass not a gap.
    dev_top_ld, dev_top_ok, dev_top_mode = 0.0, True, ""
    if cap_x or cap_y:
        fsc = _fsc(k.d * 1000.0, a.cover_mm, a.bar_dia, a.fy)
        lx = _dev_top(a.bar_dia, fsc, a.fck) if cap_x else 0.0
        ly = _dev_top(a.bar_dia, fsc, a.fck) if cap_y else 0.0
        dev_top_ld = max(lx, ly)
        dev_top_ok = lx <= avail_x + bend and ly <= avail_y + bend
        dev_top_mode = ("straight" if dev_top_ld <= min(avail_x, avail_y) else "bent")
    sig_b, sig_allow = is456.column_bearing(g * a.P_kN, a.col_x_mm, a.col_y_mm,
                                            k.L * k.B, a.fck)
    out["mesh"] = {"along_x": mesh_x, "along_y": mesh_y,
                   "along_x_top": mesh_x_top, "along_y_top": mesh_y_top}
    out["checks"].update({
        "bearing_ok": bp["status"] in _CONTACT_OK
        and bp["qmax"] <= k.sbc_gross + 1e-6,
        "qmax_kpa": round(bp.get("qmax", 0.0), 1),
        "qmin_kpa": round(bp.get("qmin", 0.0), 1),
        "sbc_gross_kpa": round(k.sbc_gross, 1),
        "contact_fraction": round(bp.get("contact_fraction", 1.0), 3),
        "contact_ok": bp.get("contact_fraction", 1.0) >= CONTACT_MIN - 1e-6,
        "oneway_x_tv": round(tv_x, 3), "oneway_x_tc": round(tc_x, 3),
        "oneway_x_pt": round(pt_x, 3), "oneway_x_ok": tv_x <= tc_x,
        "oneway_y_tv": round(tv_y, 3), "oneway_y_tc": round(tc_y, 3),
        "oneway_y_pt": round(pt_y, 3), "oneway_y_ok": tv_y <= tc_y,
        "punch_perimeter_m": round(per, 3), "punch_tv": round(tv_p, 3),
        "punch_tau_all": round(tau_all_p, 3), "punch_ok": tv_p <= tau_all_p,
        "flexure_x_Mu": round(Mu_x, 2), "flexure_y_Mu": round(Mu_y, 2),
        "flexure_x_Mu_lim": round(mu_lim_x, 2), "flexure_y_Mu_lim": round(mu_lim_y, 2),
        "flexure_x_lever": round(ratio_x, 3), "flexure_y_lever": round(ratio_y, 3),
        "flexure_x_lever_ok": lever_x_ok, "flexure_y_lever_ok": lever_y_ok,
        "flexure_x_ok": flex_x_ok, "flexure_y_ok": flex_y_ok,
        "flexure_x_ast_capped": cap_x, "flexure_y_ast_capped": cap_y,
        "flexure_x_asc_mm2": round(asc_x, 0), "flexure_y_asc_mm2": round(asc_y, 0),
        "dev_ld_mm": round(ld, 0), "dev_avail_mm": round(dev_embed_reported, 0),
        "dev_bend_mm": round(bend, 0), "dev_mode": dev_mode, "dev_ok": dev_ok,
        "dev_top_ld_mm": round(dev_top_ld, 0), "dev_top_ok": dev_top_ok,
        "dev_top_mode": dev_top_mode,
        "col_bearing_sig_mpa": round(sig_b, 2),
        "col_bearing_all_mpa": round(sig_allow, 2),
        "col_bearing_ok": sig_b <= sig_allow,
        "detail_note": "; ".join(notes),
    })
    governing = next((key for key in _GOVERNING_ORDER
                      if out["checks"][key] is False), None)
    # col_bearing_ok is advisory — overstress is resolved with dowels (IS 456
    # Cl 34.4), not by resizing the pad. It does not block feasibility.
    out["governing"] = governing
    out["feasible"] = governing is None
    out["infeasible_reason"] = (None if governing is None
                                else _REASONS[governing][1](out["checks"], bp))
    return out


# ---------------------------------------------------------------------------
# Typed dataclass façade
#
# The engine above uses flat keyword arguments throughout.  The façade below
# provides the structured DesignRequest / DesignResult surface described in
# the component spec, so callers that prefer typed objects do not need to
# remember 20-odd parameter names.  Every public function delegates directly
# to the flat-kwargs engine; no new computation lives here.
# ---------------------------------------------------------------------------



class ContactStatus(Enum):
    """Soil-contact classification returned by :func:`bearing_pressure`."""
    FULL_CONTACT              = auto()
    PARTIAL_CONTACT           = auto()
    NO_NET_COMPRESSION        = auto()
    RESULTANT_OUTSIDE         = auto()
    SOLVER_DID_NOT_CONVERGE   = auto()


_MODE_TO_STATUS = {
    "full_contact":                      ContactStatus.FULL_CONTACT,
    "partial_contact":                   ContactStatus.PARTIAL_CONTACT,
    "no_net_compression":                ContactStatus.NO_NET_COMPRESSION,
    "resultant_at_or_beyond_edge":       ContactStatus.RESULTANT_OUTSIDE,
    "pressure_solver_did_not_converge":  ContactStatus.SOLVER_DID_NOT_CONVERGE,
}


@dataclass(frozen=True, slots=True)
class ColumnStub:
    """Column cross-section dimensions at the top of the footing (mm)."""
    bx: float            # dimension parallel to the footing L direction
    by: float            # dimension parallel to the footing B direction
    cover_mm: float = 50.0


@dataclass(frozen=True, slots=True)
class Loads:
    """Factored loads at the base of the column (kN, kN·m).

    Sign convention: N is compression-positive; Mx / My produce eccentricity
    along the width / length respectively (consistent with the engine).
    """
    N: float
    Mx: float = 0.0
    My: float = 0.0
    Hx: float = 0.0   # retained for future sliding check
    Hy: float = 0.0


@dataclass(frozen=True, slots=True)
class Soil:
    """Bearing capacity and overburden parameters."""
    sbc_kpa: float                # net allowable / design bearing pressure (kPa)
    gamma_soil: float = 18.0      # kN/m³, used for gross-SBC derivation


@dataclass(frozen=True, slots=True)
class Material:
    """Concrete and steel grades."""
    fck: float = 25.0
    fy: float  = 415.0
    gamma_c: float = 1.5
    gamma_s: float = 1.15


@dataclass(frozen=True, slots=True)
class Constraints:
    """Hard limits for the iterative growth engine."""
    min_depth_mm: float    = 300.0
    max_depth_mm: float    = 2000.0
    max_plan_mm: float     = 6000.0
    max_iterations: int    = 40
    growth_step_mm: float  = 50.0
    outer_overhang_mm: float = 50.0
    position: str          = "interior"   # "interior" | "edge_x" | "edge_y" | "corner"


@dataclass(frozen=True, slots=True)
class DesignRequest:
    """Complete specification for one pad-footing design or check."""
    column:      ColumnStub
    loads:       Loads
    soil:        Soil
    material:    Material    = field(default_factory=Material)
    constraints: Constraints = field(default_factory=Constraints)
    # optional starting geometry (mm); engine defaults apply when None
    start_L: float | None = None
    start_B: float | None = None
    start_D: float | None = None


@dataclass(frozen=True, slots=True)
class PressureResult:
    """Soil-pressure summary from one bearing evaluation."""
    q_max_kpa: float
    q_min_kpa: float
    contact_fraction: float
    status: ContactStatus
    e_x_mm: float
    e_y_mm: float
    corners: dict = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ShearResult:
    """One-way and punching shear verdict."""
    one_way_ok: bool
    punching_ok: bool
    v_ed_one_way: float
    v_rd_one_way: float
    v_ed_punch: float
    v_rd_punch: float


@dataclass(frozen=True, slots=True)
class Reinforcement:
    """Flexural reinforcement summary."""
    As_x_mm2: float
    As_y_mm2: float
    As_top_x_mm2: float = 0.0
    As_top_y_mm2: float = 0.0
    bar_suggestion: str  = ""


@dataclass(frozen=True, slots=True)
class DesignResult:
    """Fully-verified pad geometry and all check verdicts."""
    # geometry (mm)
    L: float
    B: float
    D: float
    d_eff: float
    # checks
    pressure: PressureResult
    shear: ShearResult
    rebar: Reinforcement
    # meta
    iterations: int
    single_pad_ok: bool
    strap_recommended: bool
    warnings: Sequence[str] = field(default_factory=tuple)
    # raw dict for advanced callers / reporting
    raw: dict = field(default_factory=dict, repr=False)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _position_key(position: str) -> str:
    """Map the Constraints.position vocabulary to the engine's vocabulary."""
    return {
        "interior": "center",
        "center":   "center",
        "edge":     "edge_x",    # generic alias
        "edge_x":   "edge_x",
        "edge_y":   "edge_y",
        "corner":   "corner",
    }.get(position, position)


def _to_design_result(raw: dict, req: DesignRequest, iters: int) -> DesignResult:
    """Convert the engine's raw result dict to a typed DesignResult."""
    g = raw["geometry"]
    c = raw["checks"]
    ld = raw["loads"]
    mx = raw["mesh"]["along_x"]
    my = raw["mesh"]["along_y"]
    mx_top = raw["mesh"]["along_x_top"]
    my_top = raw["mesh"]["along_y_top"]

    status = _MODE_TO_STATUS.get(ld["mode"], ContactStatus.SOLVER_DID_NOT_CONVERGE)
    pressure = PressureResult(
        q_max_kpa       = c.get("qmax_kpa", 0.0),
        q_min_kpa       = c.get("qmin_kpa", 0.0),
        contact_fraction= c.get("contact_fraction", 0.0),
        status          = status,
        e_x_mm          = ld.get("ex_mm", 0.0),
        e_y_mm          = ld.get("ey_mm", 0.0),
    )

    one_way_ok = bool(c.get("oneway_x_ok") and c.get("oneway_y_ok"))
    # Governing one-way demand: use the larger of the two shear stresses.
    tv_x = c.get("oneway_x_tv", 0.0)
    tv_y = c.get("oneway_y_tv", 0.0)
    tc_x = c.get("oneway_x_tc", 0.0)
    tc_y = c.get("oneway_y_tc", 0.0)
    v_ed_1w = max(tv_x, tv_y)
    v_rd_1w = tc_x if tv_x >= tv_y else tc_y

    shear = ShearResult(
        one_way_ok  = one_way_ok,
        punching_ok = bool(c.get("punch_ok")),
        v_ed_one_way= v_ed_1w,
        v_rd_one_way= v_rd_1w,
        v_ed_punch  = c.get("punch_tv", 0.0),
        v_rd_punch  = c.get("punch_tau_all", 0.0),
    )

    # Build a human-readable bar suggestion from the mesh tables.
    def _bar_str(mesh):
        d = mesh.get("dia_mm", 0.0)
        s = mesh.get("spacing_mm", 0.0)
        if d and s:
            return f"T{d:.0f}@{s:.0f}"
        return ""

    sug_x = _bar_str(mx)
    sug_y = _bar_str(my)
    suggestion = (
        f"{sug_x} along B, {sug_y} along L"
        if sug_x and sug_y else sug_x or sug_y
    )

    rebar = Reinforcement(
        As_x_mm2    = mx.get("provided_mm2", 0.0),
        As_y_mm2    = my.get("provided_mm2", 0.0),
        As_top_x_mm2= mx_top.get("provided_mm2", 0.0),
        As_top_y_mm2= my_top.get("provided_mm2", 0.0),
        bar_suggestion = suggestion,
    )

    warnings_list = []
    note = c.get("detail_note", "")
    if note:
        warnings_list.extend(note.split("; "))
    if not raw["feasible"] and raw.get("infeasible_reason"):
        warnings_list.append(str(raw["infeasible_reason"]))

    single_pad_ok = raw["feasible"]
    strap_recommended = not single_pad_ok

    return DesignResult(
        L              = g["length_mm"],
        B              = g["width_mm"],
        D              = g["depth_mm"],
        d_eff          = float(g["d_mm"]),
        pressure       = pressure,
        shear          = shear,
        rebar          = rebar,
        iterations     = iters,
        single_pad_ok  = single_pad_ok,
        strap_recommended = strap_recommended,
        warnings       = tuple(w for w in warnings_list if w),
        raw            = raw,
    )


# ---------------------------------------------------------------------------
# Public typed API
# ---------------------------------------------------------------------------

def design_typed(req: DesignRequest, *, iterate: bool = True) -> DesignResult:
    """Size and verify a pad footing from a :class:`DesignRequest`.

    Grows the pad (50 mm plan / 25 mm depth per step) until every IS 456
    check passes or a hard limit is hit.  Set ``iterate=False`` for a single-
    pass check on the starting geometry.

    Raises
    ------
    CodeViolation
        When a geometric or iteration cap is reached.  The last attempt is
        attached as ``.result`` on the exception.
    ValueError / InputError / GeometryError
        On obviously invalid input.
    """
    c = req.constraints
    pos = _position_key(c.position)

    # For corner pads with a None-derived overhang, the minimum viable starting
    # size must be large enough to hold the derived overhang on both constrained
    # sides.  Compute the minimum overhang using the same formula the engine
    # uses so we seed the pad above the GeometryError threshold.
    if pos == "corner":
        df_mm = 750.0  # project default
        gamma_c = 25.0
        sbc_gross = req.soil.sbc_kpa + req.soil.gamma_soil * (df_mm / 1000.0)
        min_ov = _min_overhang(
            req.loads.N, sbc_gross, max(c.min_depth_mm, 400.0), gamma_c,
            req.column.bx, req.column.by, pos,
        )
        # Starting size: overhang + column + overhang + a step, rounded up to
        # the nearest 50 mm growth step.
        min_start = min_ov * 2.0 + max(req.column.bx, req.column.by) + GROW_PLAN_MM
        min_start = math.ceil(min_start / GROW_PLAN_MM) * GROW_PLAN_MM
    else:
        min_start = 1200.0

    kwargs = dict(
        P_kN          = req.loads.N,
        Mx_kNm        = req.loads.Mx,
        My_kNm        = req.loads.My,
        col_x_mm      = req.column.bx,
        col_y_mm      = req.column.by,
        length_mm     = req.start_L if req.start_L is not None else max(
                            req.column.bx * 4.0, min_start),
        width_mm      = req.start_B if req.start_B is not None else max(
                            req.column.by * 4.0, min_start),
        depth_mm      = req.start_D if req.start_D is not None else max(
                            c.min_depth_mm, 400.0),
        net_sbc_kpa   = req.soil.sbc_kpa,
        df_mm         = 750.0,              # project default; override via raw API
        fck           = req.material.fck,
        fy            = req.material.fy,
        cover_mm      = req.column.cover_mm,
        gamma_soil    = req.soil.gamma_soil,
        position      = pos,
        outer_overhang_mm = c.outer_overhang_mm if pos in ("edge_x", "edge_y") else None,
        iterate       = iterate,
        max_iterations= min(c.max_iterations, MAX_ITERATIONS),
        max_dimension_mm = c.max_plan_mm,
        max_depth_mm  = c.max_depth_mm,
    )

    raw = _design_impl(**kwargs)
    # Estimate iterations from the geometry change.
    start_L = kwargs["length_mm"]
    start_B = kwargs["width_mm"]
    start_D = kwargs["depth_mm"]
    final_L = raw["geometry"]["length_mm"]
    final_B = raw["geometry"]["width_mm"]
    final_D = raw["geometry"]["depth_mm"]
    iters = (
        int((final_L - start_L) / GROW_PLAN_MM + 0.5)
        + int((final_B - start_B) / GROW_PLAN_MM + 0.5)
        + int((final_D - start_D) / GROW_DEPTH_MM + 0.5)
    )
    return _to_design_result(raw, req, max(1, iters))


def check_typed(req: DesignRequest, L: float, B: float, D: float) -> DesignResult:
    """Single-pass verification of an explicit geometry.

    Equivalent to ``design_typed(req, iterate=False)`` with the given sizes.
    """
    c = req.constraints
    pos = _position_key(c.position)
    raw = _check_impl(
        P_kN          = req.loads.N,
        Mx_kNm        = req.loads.Mx,
        My_kNm        = req.loads.My,
        col_x_mm      = req.column.bx,
        col_y_mm      = req.column.by,
        length_mm     = L,
        width_mm      = B,
        depth_mm      = D,
        net_sbc_kpa   = req.soil.sbc_kpa,
        df_mm         = 750.0,
        fck           = req.material.fck,
        fy            = req.material.fy,
        cover_mm      = req.column.cover_mm,
        gamma_soil    = req.soil.gamma_soil,
        position      = pos,
        outer_overhang_mm = c.outer_overhang_mm if pos in ("edge_x", "edge_y") else None,
    )
    return _to_design_result(raw, req, 1)


def bearing_pressure_typed(
    L: float, B: float,
    N: float, Mx: float, My: float,
) -> PressureResult:
    """Pure-function soil-pressure evaluation, useful for unit tests.

    Parameters are in SI: L/B in metres, N in kN, Mx/My in kN·m.
    Returns a :class:`PressureResult` populated from the contact-solver.
    """
    ex = My / N if N else 0.0
    ey = Mx / N if N else 0.0
    bp = bearing_pressure(N, L, B, ex, ey)
    status = _MODE_TO_STATUS.get(bp["status"], ContactStatus.SOLVER_DID_NOT_CONVERGE)
    return PressureResult(
        q_max_kpa       = bp.get("qmax", 0.0),
        q_min_kpa       = bp.get("qmin", 0.0),
        contact_fraction= bp.get("contact_fraction", 0.0),
        status          = status,
        e_x_mm          = ex * 1000.0,
        e_y_mm          = ey * 1000.0,
        corners         = dict(zip(("NW", "NE", "SE", "SW"),
                                   bp.get("pressures", [0.0] * 4), strict=False)),
    )


def eccentricity(N: float, Mx: float, My: float) -> tuple:
    """Return (e_x_mm, e_y_mm) from column-base loads.

    e_x is along the footing length (produced by My), e_y along the width
    (produced by Mx).  Returns (0, 0) for zero axial load.
    """
    if N == 0.0:
        return (0.0, 0.0)
    return (My / N * 1000.0, Mx / N * 1000.0)


def kern_ok(L: float, B: float, e_x: float, e_y: float) -> bool:
    """True if the resultant lies inside the middle-third kern of the pad.

    Parameters: L, B in metres; e_x, e_y in metres.
    """
    return abs(e_x) <= L / 6.0 and abs(e_y) <= B / 6.0
