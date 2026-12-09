"""Applied moment and required steel. One formula family, used everywhere."""
from __future__ import annotations

FS = {"M20": 20, "M25": 25, "M30": 30, "M35": 35, "M40": 40}
FY = 500.0


def mu_udl(w_kn_m: float, span_mm: float) -> float:
    """N·mm. w includes the 1.5 factor already."""
    return w_kn_m * span_mm ** 2 / 8 * 1e3


def ast_required(mu: float, b: int, d: int, grade: str) -> float:
    fck = FS[grade]
    lim = 0.138 * fck * b * d ** 2
    if mu > lim:
        raise ValueError(f"Mu {mu/1e6:.1f} kNm exceeds singly-reinforced limit {lim/1e6:.1f}")
    k = 4.6 * mu / (fck * b * d ** 2)
    return 0.5 * fck / FY * (1 - (1 - k) ** 0.5) * b * d


def slab_load(thick: int, dl: float, ll: float) -> float:
    return 1.5 * (25 * thick / 1000 + dl) + 1.5 * ll


def beam_load(b: int, d: int, udl: float) -> float:
    return 1.5 * (25 * b * d / 1e6 + udl)