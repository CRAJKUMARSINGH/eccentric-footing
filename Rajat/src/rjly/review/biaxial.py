"""Strain-compatibility biaxial bending capacity of a rectangular RCC section.

Scope (closes R-COL-001 for the footing-slab section):

  A RECTANGULAR reinforced-concrete SECTION with a bottom bar mesh, checked in
  BOTH plan directions, at **P ~= 0** — the footing-slab flexure case (AGENTS.md
  notes that ``py_UmomBiax`` is a column solver with axial load and is *not* a
  drop-in for footing-slab bending, where P = 0).

Model (IS 456:2000, limit state):

  * Concrete: parabolic-rectangular stress-strain, Cl 38.1(c) — parabolic to
    0.002 strain, then constant at 0.67 fck / 1.5 = 0.446 fck, max strain 0.0035.
  * Steel: linear elastic-perfectly plastic, Es = 200 000 MPa, design yield
    0.87 fy (fy / 1.15).
  * Strain compatibility over a fibre grid + discrete bars: the strain profile is
    linear, the neutral axis (NA) is a straight line at an arbitrary angle, and
    the extreme compression fibre is at the 0.0035 limit.  Solving the axial
    equilibrium P = 0 for the NA depth gives the ultimate section state for a
    given NA orientation.

  For a supplied (Mx, My) the NA orientation that aligns the resultant moment
  with the applied moment direction is found; the resultant magnitude at that
  orientation is the **biaxial capacity** and ``utilisation = |M_applied| / cap``.

Run the built-in benchmark (must reduce to the IS 456 singly-reinforced Mu):

    python Rajat/src/rjly/review/biaxial.py
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

ES = 200_000.0        # MPa — steel modulus (IS 456 Cl 38.1)
ECU = 0.0035          # max concrete compressive strain (IS 456 Cl 38.1(c))
GAMMA_C = 1.5
GAMMA_S = 1.15
_CONC_PLATEAU = 0.67 / GAMMA_C     # 0.4467 fck — design plateau stress


def concrete_stress(eps: float, fck: float) -> float:
    """IS 456 Cl 38.1(c) design concrete stress at strain ``eps`` (>= 0)."""
    if eps <= 0.0:
        return 0.0
    f_plateau = _CONC_PLATEAU * fck
    k = eps / 0.002
    if k >= 1.0:
        return f_plateau
    return f_plateau * (2.0 * k - k * k)


def steel_stress(eps: float, fy: float) -> float:
    """Elastic-perfectly plastic steel stress (design yield = 0.87 fy)."""
    f_yd = 0.87 * fy
    return max(-f_yd, min(f_yd, ES * eps))


@dataclass
class Section:
    """Rectangular section, breadth ``b`` (x) x overall depth ``D`` (y).

    Coordinates: x in [0, b] from the left edge; y in [0, D] from the BOTTOM
    (tension) face.  ``bars`` are ``(x_mm, y_mm, area_mm2)``.
    """
    b: float
    D: float
    fck: float
    fy: float
    bars: list = field(default_factory=list)
    _grid: int = 120

    @property
    def cx(self) -> float:
        return self.b / 2.0

    @property
    def cy(self) -> float:
        return self.D / 2.0

    def _fibres(self):
        n = self._grid
        xs = (np.arange(n) + 0.5) / n * self.b
        ys = (np.arange(n) + 0.5) / n * self.D
        X, Y = np.meshgrid(xs, ys)
        return X.ravel(), Y.ravel(), (self.b / n) * (self.D / n)


def total_steel_area(sec: Section) -> float:
    return sum(a for _, _, a in sec.bars)


def response(sec: Section, nx: float, ny: float, c: float):
    """Force and moment resultants for NA depth ``c`` along compression normal
    ``(nx, ny)`` (unit).  Returns ``(P, Mx, My)`` in N and N.mm, compression
    positive."""
    X, Y, area = sec._fibres()
    s = nx * X + ny * Y
    corners = ((0.0, 0.0), (sec.b, 0.0), (0.0, sec.D), (sec.b, sec.D))
    s_max = max(cx * nx + cy * ny for cx, cy in corners)
    s_na = s_max - c
    eps = ECU * (s - s_na) / max(c, 1e-9)

    f_plateau = _CONC_PLATEAU * sec.fck
    k = eps / 0.002
    sig = np.where(eps > 0.0,
                   np.where(k >= 1.0, f_plateau, f_plateau * (2.0 * k - k * k)),
                   0.0)
    Pc = float(np.sum(sig) * area)
    Mcx = float(np.sum(sig * (Y - sec.cy)) * area)
    Mcy = float(np.sum(sig * (X - sec.cx)) * area)

    Ps = Msx = Msy = 0.0
    for bx, by, a in sec.bars:
        si = bx * nx + by * ny
        ei = ECU * (si - s_na) / max(c, 1e-9)
        F = steel_stress(ei, sec.fy) * a
        Ps += F
        Msx += F * (by - sec.cy)
        Msy += F * (bx - sec.cx)
    return Pc + Ps, Mcx + Msx, Mcy + Msy


def solve_neutral_axis(sec: Section, nx: float, ny: float,
                       iters: int = 80) -> tuple:
    """Bisect the NA depth ``c`` so that P = 0.  Returns ``(c, P, Mx, My)``."""
    lo, hi = 1e-3 * sec.D, 4.0 * sec.D
    # P increases monotonic in c: small c -> net tension, large c -> net comp.
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        P, _, _ = response(sec, nx, ny, mid)
        if P > 0.0:
            hi = mid
        else:
            lo = mid
    c = 0.5 * (lo + hi)
    P, Mx, My = response(sec, nx, ny, c)
    return c, P, Mx, My


def uniaxial_capacity(sec: Section, axis: str) -> dict:
    """Pure MX (``axis='x'``, NA horizontal) or MY (``axis='y'``, NA vertical)."""
    nx, ny = (0.0, 1.0) if axis == "x" else (1.0, 0.0)
    c, P, Mx, My = solve_neutral_axis(sec, nx, ny)
    cap = math.hypot(Mx, My)
    return {"axis": axis, "c_mm": c, "P_N": P, "Mx_Nmm": Mx, "My_Nmm": My,
            "capacity_Nmm": cap, "capacity_kNm": cap / 1e6}


def biaxial_capacity(sec: Section, Mx_kNm: float, My_kNm: float,
                     n_angles: int = 181) -> dict:
    """Capacity and utilisation for a supplied factored ``(Mx, My)`` in kN.m."""
    Mx = abs(Mx_kNm) * 1e6
    My = abs(My_kNm) * 1e6
    mag = math.hypot(Mx, My)
    if mag < 1e-9:
        return {"Mx_kNm": Mx_kNm, "My_kNm": My_kNm, "capacity_kNm": float("inf"),
                "utilisation": 0.0, "governing_angle_deg": 0.0,
                "note": "zero applied moment"}
    ux, uy = Mx / mag, My / mag
    best = None
    for adeg in np.linspace(0.0, 90.0, n_angles):
        a = math.radians(float(adeg))
        nx, ny = math.sin(a), math.cos(a)
        c, P, mx, my = solve_neutral_axis(sec, nx, ny)
        m = math.hypot(mx, my)
        if m < 1e-9:
            continue
        align = (mx / m) * ux + (my / m) * uy
        if best is None or align > best["align"]:
            best = {"align": align, "angle": float(adeg), "c": c, "P": P,
                    "Mx": mx, "My": my, "cap": m}
    cap = best["cap"]
    return {
        "Mx_kNm": Mx_kNm, "My_kNm": My_kNm,
        "capacity_Nmm": cap, "capacity_kNm": cap / 1e6,
        "utilisation": mag / cap,
        "governing_angle_deg": best["angle"],
        "na_depth_mm": best["c"],
        "residual_P_N": best["P"],
        "resultant_Mx_kNm": best["Mx"] / 1e6,
        "resultant_My_kNm": best["My"] / 1e6,
        "direction_alignment": best["align"],
    }


# ── helpers used by the report / callers ────────────────────────────────────
def bottom_mesh(b: float, D: float, d: float, n_bars: int, dia: float) -> list:
    """``n_bars`` bars of ``dia`` spread evenly across the breadth ``b`` at
    effective depth ``d`` measured from the top (compression) face — i.e. at
    ``y = D - d`` in the bottom-origin section coordinates."""
    area = math.pi * dia ** 2 / 4.0
    y = D - d
    return [((i + 0.5) * b / n_bars, y, area) for i in range(n_bars)]


# ── benchmark: uniaxial reduction to IS 456 singly-reinforced Mu ─────────────
def _is456_mu(b: float, d: float, As: float, fck: float, fy: float) -> dict:
    """Closed-form IS 456 singly-reinforced rectangular Mu (N.mm)."""
    xu = 0.87 * fy * As / (0.36 * fck * b)
    xu_lim = 0.48 * d          # Fe 415, IS 456 Cl 38.1
    Mu = 0.87 * fy * As * (d - 0.42 * xu)
    return {"xu_mm": xu, "xu_lim_mm": xu_lim, "under_reinforced": xu <= xu_lim,
            "Mu_Nmm": Mu, "Mu_kNm": Mu / 1e6}


def _benchmark() -> int:
    print("=" * 70)
    print("biaxial.py self-check — uniaxial reduction to IS 456 Mu")
    print("=" * 70)

    cases = [
        # (b, D, d, n_bars, dia, fck, fy)
        (300.0, 500.0, 450.0, 4, 20.0, 25.0, 415.0),   # 4-T20 = 1256.6 mm2
        (1000.0, 600.0, 550.0, 6, 20.0, 20.0, 415.0),
        (1000.0, 700.0, 620.0, 8, 16.0, 25.0, 500.0),
    ]
    ok = True
    for b, D, d, n, dia, fck, fy in cases:
        bars = bottom_mesh(b, D, d, n, dia)
        sec = Section(b=b, D=D, fck=fck, fy=fy, bars=bars)
        As = total_steel_area(sec)
        cap = uniaxial_capacity(sec, "x")
        ref = _is456_mu(b, d, As, fck, fy)
        diff = 100.0 * (cap["capacity_kNm"] - ref["Mu_kNm"]) / ref["Mu_kNm"]
        print(f"\ncase b={b:.0f} D={D:.0f} d={d:.0f}  {n}-T{dia:.0f} "
              f"(As={As:.1f} mm2) fck={fck:.0f} fy={fy:.0f}")
        print(f"  IS 456  : xu={ref['xu_mm']:.2f} mm "
              f"(xu,lim={ref['xu_lim_mm']:.2f}, "
              f"under_reinforced={ref['under_reinforced']}) "
              f"Mu={ref['Mu_kNm']:.3f} kN.m")
        print(f"  model   : xu={cap['c_mm']:.2f} mm "
              f"P={cap['P_N']:.2f} N  Mu={cap['capacity_kNm']:.3f} kN.m")
        print(f"  delta   : {diff:+.3f} %")
        if abs(diff) > 5.0:
            ok = False

    # symmetry: a doubly-symmetric square section (corner bars) must give
    # MX == MY, since swapping x <-> y maps the section onto itself
    inset, ar = 50.0, math.pi * 20.0 ** 2 / 4.0
    sq = Section(b=500.0, D=500.0, fck=25.0, fy=415.0,
                 bars=[(inset, inset, ar), (500 - inset, inset, ar),
                       (inset, 500 - inset, ar), (500 - inset, 500 - inset, ar)])
    mx = uniaxial_capacity(sq, "x")["capacity_kNm"]
    my = uniaxial_capacity(sq, "y")["capacity_kNm"]
    symm = abs(mx - my) / mx < 0.02
    print(f"\nsymmetry check (doubly-symmetric square 500x500, 4 corner bars): "
          f"MX={mx:.3f}  MY={my:.3f}  delta={100*(mx-my)/mx:+.3f} %")
    if not symm:
        ok = False

    print("\n" + "=" * 70)
    print("RESULT:", "PASS — model reduces to IS 456 Mu within 5 %" if ok
          else "FAIL — a case deviates by > 5 %")
    print("=" * 70)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(_benchmark())
