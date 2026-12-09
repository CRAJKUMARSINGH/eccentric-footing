"""Clause text. The explanation quotes the code rather than asserting an opinion."""
from __future__ import annotations

TEXT = {
    "6.1.3": "Minimum grade of concrete for reinforced concrete shall be M20.",
    "23.2.1": ("Vertical deflection limits. For spans up to 10 m, span/effective depth shall not "
               "exceed 26 (cantilever 7, continuous 32) for beams and slabs, modified by the "
               "reinforcement factor of 23.2.1(c)."),
    "25.3.1": ("A compression member is slender when its effective length to least lateral "
               "dimension exceeds 12. Slender members require additional moments."),
    "26.4.2": ("Nominal cover to all reinforcement shall be not less than the durability cover "
               "of 26.4.1 nor the fire cover of 26.4.2, whichever is greater."),
    "26.5.1.1": ("Minimum tension reinforcement in beams: not less than 0.85 bd/fy, and at least "
                 "two bars at any section."),
    "26.5.1.3": ("Side face reinforcement: where the depth of a web exceeds 750 mm, side face "
                 "reinforcement of 0.1% of web area shall be provided."),
    "26.5.1.5": ("Maximum spacing of shear reinforcement shall not exceed 0.75 d nor 300 mm."),
    "26.5.2.1": ("Minimum reinforcement in slabs: 0.15% of gross area for mild steel, 0.12% for "
                 "HYSD bars."),
    "26.5.2.2": ("Maximum spacing of bars in slabs: three times the effective depth, or 300 mm, "
                 "whichever is smaller."),
    "26.5.3.1": ("Longitudinal reinforcement in columns: 0.8% to 6% of gross area, at least four "
                 "bars in rectangular columns, minimum bar diameter 12 mm."),
    "26.5.3.2": ("Transverse reinforcement in columns: diameter not less than one quarter of the "
                 "largest longitudinal bar nor 6 mm; spacing not exceeding the least lateral "
                 "dimension nor 16 times the smallest longitudinal bar."),
    "31.6.3": ("Punching shear: the nominal shear stress at the critical perimeter at d/2 shall "
               "not exceed k_s tau_c."),
    "34.1": ("Footings shall be proportioned so that the bearing pressure does not exceed the "
             "safe bearing capacity of the soil."),
    "34.2.4": ("One-way shear in footings: the critical section is at a distance d from the "
               "column face; shear stress shall not exceed tau_c."),
}


def text(clause: str) -> str:
    return TEXT.get(clause, "clause text not loaded")