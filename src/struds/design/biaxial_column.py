"""IS 456:2000 Cl 39.6 — biaxial bending check for short RC columns.

Method: Bresler load-contour (exponent) method as permitted by Cl 39.6:

    (Mux / Mux1)**an + (Muy / Muy1)**an <= 1.0

    an  = 0.67 + 1.67 * (Pu / Puz)      clamped to [1.0, 2.0]
    Puz = 0.45 * fck * Ag + 0.75 * fy * Asc          (Cl 39.6)

Mux1 / Muy1 are the uniaxial moment capacities under the acting axial load,
computed here with the Whitney rectangular stress block of Cl 38.1:

    Xu = Pu / (0.36 * fck * b)          neutral axis depth
    Mu = 0.36 * fck * b * Xu * (d - 0.42 * Xu)

The Xu-based expression ignores the steel couple, so it is a lower-bound,
preliminary estimate — adequate for a first-pass check; final issue sheets
must be verified with a strain-compatibility section solver (py_RC /
py_UmomBiax style) before bars are ordered.

All forces are kN, moments kN·m, lengths mm, stresses N/mm².
"""
from __future__ import annotations

import math


class BiaxialInputError(ValueError):
    """Raised for physically impossible inputs (Pu > Puz, bad geometry...)."""


def _validate(b: int, h: int, cover: int, Asc: float, fck: float, fy: float) -> None:
    if b <= 0 or h <= 0:
        raise BiaxialInputError(f"section must be positive, got {b}x{h} mm")
    if cover < 0 or cover >= min(b, h) / 2:
        raise BiaxialInputError(f"cover {cover} mm impossible for {b}x{h} mm section")
    if Asc <= 0:
        raise BiaxialInputError(f"steel area Asc must be > 0, got {Asc}")
    if Asc > 0.06 * b * h:
        raise BiaxialInputError(
            f"Asc {Asc:.0f} mm2 exceeds 6% gross area (IS 456 Cl 26.5.1.1)")
    if fck <= 0 or fy <= 0:
        raise BiaxialInputError(f"material grades must be positive, got fck={fck}, fy={fy}")


def puz_capacity(b: int, h: int, Asc: float, fck: float = 25.0,
                 fy: float = 415.0) -> float:
    """Cl 39.6 axial capacity with zero eccentricity, in kN."""
    Ag = b * h
    return (0.45 * fck * Ag + 0.75 * fy * Asc) / 1000.0


def alpha_n(Pu_kN: float, Puz_kN: float) -> float:
    """Cl 39.6 load-contour exponent, clamped to the code band [1.0, 2.0]."""
    ratio = Pu_kN / Puz_kN
    return max(1.0, min(2.0, 0.67 + 1.67 * ratio))


def uniaxial_moment(Pu_kN: float, width_mm: int, d_eff_mm: int,
                    fck: float, Asc_mm2: float = 0.0, fy: float = 415.0,
                    d_prime_mm: float = 50.0) -> dict:
    """Whitney-block uniaxial capacity under the acting axial load (Cl 38.1).

    Concrete block: Xu = Pu_eq / (0.36 fck b), Mu_c = 0.36 fck b Xu (d - 0.42 Xu)
    with Pu_eq = Pu - 0.87 fy Asc (tension steel yielded, net steel force
    removed from the concrete block demand). The steel couple
    0.87 fy Asc (d - d') is added, and Xu is capped at the balanced depth
    d/1.15 — axial-dominant cases are reported as capped, never as failures.
    """
    Pu_N = Pu_kN * 1000.0
    pu_eq = max(0.0, Pu_N - 0.87 * fy * Asc_mm2)
    xu_raw = pu_eq / (0.36 * fck * width_mm) if fck * width_mm > 0 else 0.0
    xu_bal = d_eff_mm / 1.15          # limiting NA depth, Fe415
    xu = min(xu_raw, xu_bal)
    mu_c = 0.36 * fck * width_mm * xu * (d_eff_mm - 0.42 * xu) / 1e6
    mu_s = 0.87 * fy * Asc_mm2 * (d_eff_mm - d_prime_mm) / 1e6
    return {"xu_raw_mm": round(xu_raw, 1), "xu_mm": round(xu, 1),
            "xu_bal_mm": round(xu_bal, 1),
            "Mu_conc_kNm": round(mu_c, 3), "Mu_steel_kNm": round(mu_s, 3),
            "Mu1_kNm": round(mu_c + mu_s, 3),
            "xu_capped": bool(xu_raw > xu_bal)}


def check_biaxial_column(Pu_kN: float, Mux_kNm: float, Muy_kNm: float,
                         b_mm: int, h_mm: int, Asc_mm2: float,
                         fck: float = 25.0, fy: float = 415.0,
                         cover_mm: int = 40, bar_dia: int = 20) -> dict:
    """Full Cl 39.6 check. Returns every intermediate value plus ``ok``.

    Mux bends the section about the strong (h) axis — compression width is h,
    lever arm measured to the b-face steel. Muy is the mirror case.
    """
    _validate(b_mm, h_mm, cover_mm, Asc_mm2, fck, fy)
    if Pu_kN < 0:
        raise BiaxialInputError(f"Pu must be >= 0 kN, got {Pu_kN}")

    Ag = b_mm * h_mm
    Puz = puz_capacity(b_mm, h_mm, Asc_mm2, fck, fy)
    if Pu_kN > Puz:
        raise BiaxialInputError(
            f"Pu {Pu_kN:.1f} kN exceeds Puz {Puz:.1f} kN (Cl 39.6) — "
            "section cannot carry the axial load alone")

    d_x = h_mm - cover_mm - bar_dia / 2.0     # bending about strong axis
    d_y = b_mm - cover_mm - bar_dia / 2.0     # bending about weak axis
    d_p = cover_mm + bar_dia / 2.0
    mx = uniaxial_moment(Pu_kN, h_mm, d_x, fck, Asc_mm2, fy, d_p)
    my = uniaxial_moment(Pu_kN, b_mm, d_y, fck, Asc_mm2, fy, d_p)

    an = alpha_n(Pu_kN, Puz)
    Mux1, Muy1 = mx["Mu1_kNm"], my["Mu1_kNm"]

    ratio_x = 0.0 if Mux_kNm == 0 else abs(Mux_kNm) / Mux1
    ratio_y = 0.0 if Muy_kNm == 0 else abs(Muy_kNm) / Muy1
    lhs = ratio_x ** an + ratio_y ** an
    margin = 1.0 - lhs

    return {
        "clause": "IS 456:2000 Cl 39.6 (Bresler load contour)",
        "Pu_kN": Pu_kN, "Mux_kNm": Mux_kNm, "Muy_kNm": Muy_kNm,
        "b_mm": b_mm, "h_mm": h_mm, "Ag_mm2": Ag,
        "Asc_mm2": Asc_mm2,
        "p_steel_pct": round(100.0 * Asc_mm2 / Ag, 3),
        "fck": fck, "fy": fy, "cover_mm": cover_mm, "bar_dia": bar_dia,
        "d_x_mm": round(d_x, 1), "d_y_mm": round(d_y, 1),
        "d_prime_mm": round(d_p, 1),
        "xu_capped": bool(mx["xu_capped"] or my["xu_capped"]),
        "Puz_kN": round(Puz, 2),
        "Pu_over_Puz": round(Pu_kN / Puz, 4),
        "alpha_n": round(an, 4),
        "Mux1_kNm": Mux1, "Muy1_kNm": Muy1,
        "uniaxial_x": mx, "uniaxial_y": my,
        "ratio_x": round(ratio_x, 4), "ratio_y": round(ratio_y, 4),
        "lhs": round(lhs, 4),
        "margin": round(margin, 4),
        "ok": bool(lhs <= 1.0 + 1e-9),
        "note": "Xu-based uniaxial capacities are preliminary (steel couple "
                "approximated as symmetric); verify final sections with a "
                "strain-compatibility solver before issue.",
    }


# convenience alias
check_biaxial = check_biaxial_column


def steel_for_bars(n_bars: int, dia_mm: int) -> float:
    """Asc for n bars of dia (mm²)."""
    return n_bars * math.pi * dia_mm ** 2 / 4.0
