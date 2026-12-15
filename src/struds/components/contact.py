#!/usr/bin/env python3
"""Compression-only contact model for a rigid footing on soil.

Ported from the ``CODE-JUNCTION/strudwin-source`` pressure kernel
(``frontend/utils/footing/pressure.ts``) so the Python component designers get
the same solver the web app uses:

* Contact region: rectangle anchored at the compressed corner, ``Lc <= L``,
  ``Bc <= B``.
* Pressure plane ``q = a + b*xi + c*eta`` with origin at the compressed corner,
  solved from equilibrium by Cramer's rule.
* Trial region shrinks on any tension edge by linear extrapolation to
  ``q = 0``, then re-solves, until all four corner pressures are
  non-negative. A deterministic far-corner nested search is the fallback when
  the shrink path cycles.
* Guards: resultant at/beyond an edge, zero vertical load, degenerate
  determinant or non-convergence within the step cap -> ``withheld``.

Regression invariant kept by the tests: with one moment zero and ``e > D/6``
the solver reproduces the exact uniaxial triangle
``Lc = 3*(D/2 - e)``, ``q_max = 2*P/(B*Lc)``.

Expanded about the footing centre the field stays linear
(``q = c0 + cx*x + cy*y``); there is no ``x*y`` cross term.

Units: kN, m, kPa (kN/m2).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite

CONTACT_TOL = 1e-6          # kPa tolerance on corner pressures
CONTACT_MAX_STEPS = 60      # shrink-iteration step cap
_SEARCH_BANDS = 48          # far-corner fallback: bands across Bc
_BISECT_STEPS = 40          # far-corner fallback: bisection depth


@dataclass(frozen=True)
class Rect:
    """Axis-aligned plan rectangle (m); origin at the footing centre."""

    x0: float
    x1: float
    y0: float
    y1: float


@dataclass
class _Field:
    """Linear field ``q = c0 + cx*x + cy*y`` over its contact domain."""

    c0: float = 0.0
    cx: float = 0.0
    cy: float = 0.0
    dom: Rect = field(default_factory=lambda: Rect(0.0, 0.0, 0.0, 0.0))


@dataclass
class PressureModel:
    """Queryable bearing-pressure field for one load case."""

    P: float
    L: float
    B: float
    eL: float
    eB: float
    eL_signed: float                # sign kept for closure; eL is the magnitude
    eB_signed: float
    regime: str
    q_max: float
    q_min: float
    contact_area: float
    effective_l: float
    effective_b: float
    full_contact: bool
    status: str                     # 'ok' | 'withheld'
    reason: str | None              # withheld cause, else None
    kern: float                     # 6*(ex/L + ey/B); <= 1 => full contact
    area_ratio: float               # contact area / gross area
    corner: str                     # compressed corner label, e.g. '+L / +B'
    steps: int
    fld: _Field = field(default_factory=_Field, repr=False)

    @property
    def q_effective(self) -> float:
        return self.P / self.contact_area if self.contact_area > 0 else 0.0

    def q_at(self, x: float, y: float) -> float:
        """Pressure (kPa) at plan point (x along L, y along B, metres)."""
        d = self.fld.dom
        inside = (d.x0 - 1e-9 <= x <= d.x1 + 1e-9
                  and d.y0 - 1e-9 <= y <= d.y1 + 1e-9)
        if not inside:
            return 0.0
        return max(self.fld.c0 + self.fld.cx * x + self.fld.cy * y, 0.0)

    def integrate(self, rect: Rect) -> float:
        """Total upward force (kN) over ``rect`` intersected with contact."""
        return _field_integral(self.fld, rect)

    def moment(self, rect: Rect, axis: str, about: float) -> float:
        """First moment of the pressure over ``rect`` about ``axis`` ('x'|'y')
        at coordinate ``about`` (kN*m)."""
        return _field_moment(self.fld, rect, axis, about)


def kern_min_dimension(e: float) -> float:
    """Footing dimension along an axis keeping the resultant inside the kern."""
    return 6.0 * e if e > 0 else 0.0


# --------------------------------------------------------------------- internals

def _intersect(a: Rect, b: Rect) -> Rect | None:
    x0, x1 = max(a.x0, b.x0), min(a.x1, b.x1)
    y0, y1 = max(a.y0, b.y0), min(a.y1, b.y1)
    if x1 <= x0 or y1 <= y0:
        return None
    return Rect(x0, x1, y0, y1)


def _field_integral(f: _Field, rect: Rect) -> float:
    r = _intersect(rect, f.dom)
    if r is None:
        return 0.0
    area = (r.x1 - r.x0) * (r.y1 - r.y0)
    if area <= 0.0:
        return 0.0
    mid_x, mid_y = (r.x0 + r.x1) / 2.0, (r.y0 + r.y1) / 2.0
    return area * (f.c0 + f.cx * mid_x + f.cy * mid_y)


def _field_moment(f: _Field, rect: Rect, axis: str, about: float) -> float:
    r = _intersect(rect, f.dom)
    if r is None:
        return 0.0
    dx, dy = r.x1 - r.x0, r.y1 - r.y0
    area = dx * dy
    if area <= 0.0:
        return 0.0
    mid_x, mid_y = (r.x0 + r.x1) / 2.0, (r.y0 + r.y1) / 2.0
    if axis == "x":
        coord2 = (r.x1 ** 3 - r.x0 ** 3) / (3.0 * dx)
        q_coord = area * (f.c0 * mid_x + f.cx * coord2 + f.cy * mid_x * mid_y)
    else:
        coord2 = (r.y1 ** 3 - r.y0 ** 3) / (3.0 * dy)
        q_coord = area * (f.c0 * mid_y + f.cy * coord2 + f.cx * mid_x * mid_y)
    return q_coord - about * _field_integral(f, rect)


def _det3(m) -> float:
    (a, b, c), (d, e, f), (g, h, i) = (tuple(row) for row in m)
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def _solve_plane(area, sx, sy, ixx, iyy, ixy, P, xr, yr):
    """Solve q = a + b*xi + c*eta over the trial rectangle by Cramer's rule."""
    m = [[area, sx, sy], [sx, ixx, ixy], [sy, ixy, iyy]]
    det = _det3(m)
    if not isfinite(det) or abs(det) < 1e-12:
        return None
    rhs = (P, P * xr, P * yr)
    out = []
    for col in range(3):
        replaced = [[rhs[i] if j == col else m[i][j] for j in range(3)]
                   for i in range(3)]
        out.append(_det3(replaced) / det)
    return tuple(out)


def _to_field(a, b, c, sign_x, sign_y, L, B, dom: Rect) -> _Field:
    """Corner-origin plane -> footing-centre coordinates."""
    return _Field(c0=a + b * L / 2.0 + c * B / 2.0,
                  cx=-sign_x * b, cy=-sign_y * c, dom=dom)


def _withheld(reason, kern, corner, steps=0):
    return dict(status="withheld", reason=reason, steps=steps, Lc=0.0, Bc=0.0,
                kern=kern, area_ratio=0.0, corner=corner)


def _solve_by_search(P, L, B, xr, yr):
    """Deterministic fallback: largest anchored rectangle whose far corner sits
    on the q = 0 line of its own equilibrium plane. Returns None when no valid
    rectangle exists."""
    best = None
    solves = 0
    b_min = max(yr * 1.001, 1e-3)
    for i in range(_SEARCH_BANDS + 1):
        bc = B - (B - b_min) * (i / _SEARCH_BANDS)

        def plane_at(lc, bc):
            area = lc * bc
            sol = _solve_plane(area, area * lc / 2.0, area * bc / 2.0,
                               bc * lc ** 3 / 3.0, lc * bc ** 3 / 3.0,
                               area * lc * bc / 4.0, P, xr, yr)
            return sol

        lo, hi = max(xr * 1.001, 1e-3), L
        s_lo, s_hi = plane_at(lo, bc), plane_at(hi, bc)
        if not s_lo or not s_hi:
            continue
        g_lo = s_lo[0] + s_lo[1] * lo + s_lo[2] * bc
        g_hi = s_hi[0] + s_hi[1] * hi + s_hi[2] * bc
        if g_lo * g_hi > 0:
            continue                      # no far-corner zero crossing in range
        llo, lhi = lo, hi
        for _ in range(_BISECT_STEPS):
            solves += 1
            mid = (llo + lhi) / 2.0
            s = plane_at(mid, bc)
            if not s:
                break
            g = s[0] + s[1] * mid + s[2] * bc
            same_sign_as_lo = (g > 0) == (g_lo > 0)
            if same_sign_as_lo:
                llo = mid
            else:
                lhi = mid
        lc = (llo + lhi) / 2.0
        s = plane_at(lc, bc)
        if not s:
            continue
        a, b, c = s
        tol = CONTACT_TOL
        if a < -tol or a + b * lc < -tol or a + c * bc < -tol:
            continue
        if best is None or lc * bc > best[3] * best[4]:
            best = (a, b, c, lc, bc, solves)
    return best


# ---------------------------------------------------------------------- public

def build_pressure(P: float, e_lin: float, e_bin: float, L: float, B: float) -> PressureModel:
    """Rigid-pad bearing field for vertical resultant ``P`` (kN) with
    eccentricities ``e_lin`` along L and ``e_bin`` along B (m) on an ``L x B``
    pad (m). Sign of the eccentricity only picks the compressed corner."""
    ex, ey = abs(e_lin), abs(e_bin)
    area = L * B
    footing = Rect(-L / 2.0, L / 2.0, -B / 2.0, B / 2.0)
    kern = 6.0 * (ex / L + ey / B) if L > 0 and B > 0 else float("inf")
    sign_x = 1 if e_lin >= 0 else -1
    sign_y = 1 if e_bin >= 0 else -1
    corner = ("±L" if ex == 0 else ("+L" if sign_x > 0 else "−L")) + " / " + \
             ("±B" if ey == 0 else ("+B" if sign_y > 0 else "−B"))

    fld = _Field()
    regime, q_max, q_min = "Withheld", 0.0, 0.0
    lc = bc = 0.0
    ev: dict

    if P <= 0:
        ev = _withheld("no_vertical_load", kern, corner)
    elif ex >= L / 2.0 or ey >= B / 2.0:
        ev = _withheld("resultant_at_or_beyond_edge", kern, corner)
    elif kern <= 1.0 + 1e-12:
        p = P / area
        a = p * (1.0 + 6.0 * ex / L + 6.0 * ey / B)
        b = -12.0 * P * ex / (area * L * L)
        c = -12.0 * P * ey / (area * B * B)
        lc, bc = L, B
        fld = _to_field(a, b, c, sign_x, sign_y, L, B, footing)
        regime = "Trapezoidal (full contact)"
        q_max, q_min = a, p * (1.0 - 6.0 * ex / L - 6.0 * ey / B)
        ev = dict(status="ok", reason=None, steps=0, Lc=lc, Bc=bc, kern=kern,
                  area_ratio=1.0, corner=corner)
    else:
        l_t, b_t = L, B
        a = bb = c = 0.0
        steps = 0
        converged = degenerate = False
        xr, yr = L / 2.0 - ex, B / 2.0 - ey
        while steps < CONTACT_MAX_STEPS:
            area_t = l_t * b_t
            sol = _solve_plane(area_t, area_t * l_t / 2.0, area_t * b_t / 2.0,
                               b_t * l_t ** 3 / 3.0, l_t * b_t ** 3 / 3.0,
                               area_t * l_t * b_t / 4.0, P, xr, yr)
            steps += 1
            if not sol:
                degenerate = True
                break
            a, bb, c = sol
            corner_x = a + bb * l_t
            corner_y = a + c * b_t
            corner_xy = a + bb * l_t + c * b_t
            if min(a, corner_x, corner_y, corner_xy) >= -CONTACT_TOL:
                converged = True
                break
            new_l, new_b = l_t, b_t
            if corner_x < -CONTACT_TOL or corner_xy < -CONTACT_TOL:
                if bb < -1e-12:
                    xi_zero = -(a + c * b_t) / bb if c < 0 else -a / bb
                    new_l = min(max(xi_zero, 0.0), L)
                elif corner_x < -CONTACT_TOL:
                    # q does not fall along xi, yet the far xi corner is in
                    # tension: shrinking xi cannot help.
                    degenerate = True
                    break
            eta_edge = a + bb * new_l + c * b_t
            if corner_y < -CONTACT_TOL or eta_edge < -CONTACT_TOL:
                if c < -1e-12:
                    eta_zero = -(a + bb * new_l) / c if bb < 0 else -a / c
                    new_b = min(max(eta_zero, 0.0), B)
                elif corner_y < -CONTACT_TOL:
                    degenerate = True
                    break
            if new_l <= 1e-9 or new_b <= 1e-9:
                degenerate = True
                break
            l_t, b_t = new_l, new_b

        if not converged or degenerate:
            alt = _solve_by_search(P, L, B, xr, yr)
            if alt:
                a, bb, c, l_t, b_t, extra = alt
                steps += extra
                converged, degenerate = True, False

        if not converged or degenerate:
            ev = _withheld("unconverged", kern, corner, steps)
        else:
            lc, bc = l_t, b_t
            dom = Rect(L / 2.0 - lc if sign_x > 0 else -L / 2.0,
                       L / 2.0 if sign_x > 0 else -L / 2.0 + lc,
                       B / 2.0 - bc if sign_y > 0 else -B / 2.0,
                       B / 2.0 if sign_y > 0 else -B / 2.0 + bc)
            fld = _to_field(a, bb, c, sign_x, sign_y, L, B, dom)
            regime = "Partial contact (iterative solve)"
            q_max, q_min = a, 0.0
            ev = dict(status="ok", reason=None, steps=steps, Lc=lc, Bc=bc,
                      kern=kern, area_ratio=lc * bc / area, corner=corner)

    ok = ev["status"] == "ok"
    return PressureModel(
        P=P, L=L, B=B, eL=ex, eB=ey, eL_signed=e_lin, eB_signed=e_bin,
        regime=regime, q_max=q_max, q_min=q_min,
        contact_area=lc * bc if ok else 0.0, effective_l=lc, effective_b=bc,
        full_contact=ok and kern <= 1.0 + 1e-12, status=ev["status"],
        reason=ev["reason"], kern=kern, area_ratio=ev["area_ratio"],
        corner=corner, steps=ev["steps"], fld=fld,
    )


# --------------------------------------------------------------- section demands

def section_demands(model: PressureModel, col_l_mm: float, col_b_mm: float,
                    off_l_m: float, off_b_m: float,
                    d_l_mm: float, d_b_mm: float) -> dict:
    """Integrate a pressure field at the critical sections of one column.

    ``off_l_m`` / ``off_b_m`` are the column-centre offsets from the footing
    centre (m); ``d_l_mm`` / ``d_b_mm`` the effective depths for bars along L
    and along B. Returns TOTALS (not per-metre): cantilever moments at the
    column faces (kN*m), one-way shears at d from the face (kN) and the
    punching shear outside the d/2 perimeter (kN).
    """
    L, B = model.L, model.B
    col_l, col_b = col_l_mm / 1000.0, col_b_mm / 1000.0
    d_l, d_b = d_l_mm / 1000.0, d_b_mm / 1000.0
    face_hi_l = off_l_m + col_l / 2.0
    face_lo_l = off_l_m - col_l / 2.0
    face_hi_b = off_b_m + col_b / 2.0
    face_lo_b = off_b_m - col_b / 2.0
    footing = Rect(-L / 2.0, L / 2.0, -B / 2.0, B / 2.0)

    right = Rect(face_hi_l, L / 2.0, -B / 2.0, B / 2.0)
    left = Rect(-L / 2.0, face_lo_l, -B / 2.0, B / 2.0)
    mu_along_l = max(model.moment(right, "x", face_hi_l),
                     -model.moment(left, "x", face_lo_l))

    hi_b = Rect(-L / 2.0, L / 2.0, face_hi_b, B / 2.0)
    lo_b = Rect(-L / 2.0, L / 2.0, -B / 2.0, face_lo_b)
    mu_along_b = max(model.moment(hi_b, "y", face_hi_b),
                     -model.moment(lo_b, "y", face_lo_b))

    sh_hi_l = Rect(min(face_hi_l + d_l, L / 2.0), L / 2.0, -B / 2.0, B / 2.0)
    sh_lo_l = Rect(-L / 2.0, max(face_lo_l - d_l, -L / 2.0), -B / 2.0, B / 2.0)
    vu_along_l = max(model.integrate(sh_hi_l), model.integrate(sh_lo_l))

    sh_hi_b = Rect(-L / 2.0, L / 2.0, min(face_hi_b + d_b, B / 2.0), B / 2.0)
    sh_lo_b = Rect(-L / 2.0, L / 2.0, -B / 2.0, max(face_lo_b - d_b, -B / 2.0))
    vu_along_b = max(model.integrate(sh_hi_b), model.integrate(sh_lo_b))

    half = max(d_l, d_b) / 2.0
    box = Rect(max(face_lo_l - half, -L / 2.0), min(face_hi_l + half, L / 2.0),
               max(face_lo_b - half, -B / 2.0), min(face_hi_b + half, B / 2.0))
    vu_punch = model.integrate(footing) - model.integrate(box)

    return {"Mu_along_l": mu_along_l, "Mu_along_b": mu_along_b,
            "Vu_along_l": vu_along_l, "Vu_along_b": vu_along_b,
            "Vu_punch": vu_punch, "face_hi_l": face_hi_l, "face_lo_l": face_lo_l,
            "face_hi_b": face_hi_b, "face_lo_b": face_lo_b}


def equilibrium_closure(model: PressureModel) -> tuple[float, float, float]:
    """Residuals (kN, kN*m, kN*m) of the field against P and P*e about the
    footing centre — a self-check used by the tests.

    Uses the SIGNED eccentricity: the first moment of the field carries the
    load's sign, while ``eL``/``eB`` are magnitudes."""
    footing = Rect(-model.L / 2.0, model.L / 2.0, -model.B / 2.0, model.B / 2.0)
    force = model.integrate(footing)
    mx = model.moment(footing, "x", 0.0)
    my = model.moment(footing, "y", 0.0)
    return (force - model.P,
            mx - model.P * model.eL_signed,
            my - model.P * model.eB_signed)


#: Relative residual the closure self-check accepts. Exact to ~1e-12 for a
#: linear field, so this is tight enough to bite.
CLOSURE_RTOL = 1e-9
