"""IS 456 clause text, keyed by clause number.

This dict is the single source for both the explanation renderer and
docs/clauses.md. Add prose here, then run `python -m tools.gen_clauses`.
"""
from __future__ import annotations

CLAUSES: dict[str, str] = {
    "6.1.3": "Minimum grade of concrete for reinforced concrete shall be M20.",
    "23.2.1": ("Vertical deflection limits. For spans up to 10 m, span/effective depth shall "
               "not exceed 26 for continuous, 20 for simply supported, 7 for cantilever, "
               "modified by the reinforcement factor of 23.2.1(c)."),
    "25.3.1": ("A compression member is slender when its effective length to least lateral "
               "dimension exceeds 12. Slender members require additional moments."),
    "26.2.1": ("Development length: the bar shall be embedded for at least Ld = "
               "phi sigma_s / (4 tau_bd) past the critical section, reduced by the "
               "8 phi of a standard 90 degree bend where a bend is provided. Bond "
               "is raised 25% for bars in compression."),
    "26.4.2": ("Nominal cover to all reinforcement shall be not less than the durability cover "
               "of 26.4.1 nor the fire cover of 26.4.2, whichever is greater."),
    "26.5.1.1": ("Minimum tension reinforcement in beams: not less than 0.85 bd/fy, and at "
                 "least two bars at any section."),
    "26.5.1.1(a)": "At least two bars shall be provided at any section of a beam.",
    "26.5.1.3": ("Side face reinforcement: where the depth of a web exceeds 750 mm, side face "
                 "reinforcement of 0.1% of web area shall be provided."),
    "26.5.1.5": "Maximum spacing of shear reinforcement shall not exceed 0.75 d nor 300 mm.",
    "26.5.2.1": ("Minimum reinforcement in slabs: 0.15% of gross area for mild steel, 0.12% "
                 "for HYSD bars."),
    "26.5.2.2": ("Maximum spacing of bars in slabs: three times the effective depth, or 300 mm, "
                 "whichever is smaller."),
    "26.5.3.1": ("Longitudinal reinforcement in columns: 0.8% to 6% of gross area, at least "
                 "four bars in rectangular columns, minimum bar diameter 12 mm."),
    "26.5.3.1(a)": "Minimum diameter of longitudinal column bars is 12 mm.",
    "26.5.3.1(b)": "Longitudinal steel shall be between 0.8% and 6% of the gross area.",
    "26.5.3.2": ("Transverse reinforcement in columns: diameter not less than one quarter of the "
                 "largest longitudinal bar nor 6 mm; spacing not exceeding the least lateral "
                 "dimension nor 16 times the smallest longitudinal bar."),
    "26.5.3.2(a)": ("The diameter of column ties shall not be less than one quarter of the "
                    "largest longitudinal bar and not less than 6 mm."),
    "26.5.3.2(b)": ("Tie spacing shall not exceed the least lateral dimension, 16 times the "
                    "smallest longitudinal bar, nor 300 mm."),
    "31.6.3": ("Punching shear: the nominal shear stress at the critical perimeter at d/2 shall "
               "not exceed k_s tau_c, with k_s from 31.6.3.1."),
    "34.1": ("Footings shall be proportioned so that the bearing pressure does not exceed the "
             "safe bearing capacity of the soil, and so that the resultant stays within the "
             "middle third wherever possible."),
    "34.1.2": "Nominal cover to the earth face of a footing shall be 50 mm.",
    "34.2.4": ("One-way shear in footings: the critical section is at a distance d from the "
               "column face; shear stress shall not exceed tau_c."),
    "34.4": ("Transfer of load at the base of a column: the bearing stress on the loaded "
             "area shall not exceed the permissible bearing stress in direct compression "
             "multiplied by sqrt(A1/A2), not exceeding 2, and any excess shall be carried "
             "by dowels."),
    "38.1": ("Singly reinforced sections: the neutral axis depth shall not exceed xu,max/d, "
             "and the moment shall not exceed Mu,lim."),
}

# Clauses siblings cite that the rules/ tree does not: the explanation renderer
# quotes them for column steps (and for the footing _REASONS table), so they stay
# indexed but no rule site backs them.
AHEAD_OF_RULES: frozenset[str] = frozenset({"26.5.3.1", "26.5.3.2", "26.2.1", "34.4"})


def text(clause: str) -> str:
    """Clause text, or a marker the drift test treats as a failure."""
    return CLAUSES.get(clause) or f"IS 456 cl. {clause} (not indexed)"


def known(clause: str) -> bool:
    """True when the clause is indexed — the guard the drift test walks."""
    return clause in CLAUSES
