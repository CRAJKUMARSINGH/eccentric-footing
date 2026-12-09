"""Independent verifier. Knows nothing about the solver."""
from __future__ import annotations

from dataclasses import dataclass

FS = {"M20": 20, "M25": 25, "M30": 30, "M35": 35, "M40": 40, "M45": 45, "M50": 50}
FY = {"Fe415": 415, "Fe500": 500, "Fe550": 550, "Fe600": 600}
BENT = {8: 50, 10: 63, 12: 75, 16: 100}   # development length, M25/Fe500
UNIT = {8: 0.395, 10: 0.617, 12: 0.888, 16: 1.580}
WIDTH = 1000  # mm strip


@dataclass(slots=True)
class Candidate:
    group: str
    thick: int
    grade: str
    dia: int
    spacing: int
    span: int
    load: float

    @property
    def ast(self) -> float:
        return WIDTH / self.spacing * 3.14159 * (self.dia / 2) ** 2

    @property
    def steel_kg(self) -> float:
        return (WIDTH / self.spacing) * self.span * UNIT[self.dia] / 1000 * 2


@dataclass(slots=True)
class Verdict:
    ok: bool
    reasons: list[str]


def check_candidate(c: Candidate) -> Verdict:
    r: list[str] = []
    d_eff = c.thick - 20 - c.dia / 2

    # IS 456:23.2.1 — span/effective-depth
    lim = 26 if c.span / max(c.span, 1) else 26
    ratio = c.span / d_eff
    if ratio > lim * 1.0:
        r.append(f"span/d {ratio:.1f} > {lim} (23.2.1)")

    # IS 456:26.5.2.1 — minimum steel 0.12% for Fe500
    ast_min = 0.0012 * WIDTH * c.thick
    if c.ast < ast_min:
        r.append(f"Ast {c.ast:.0f} < min {ast_min:.0f} (26.5.2.1)")

    # IS 456:26.5.2.2 — max spacing
    sp_max = min(3 * c.thick, 300)
    if c.spacing > sp_max:
        r.append(f"spacing {c.spacing} > {sp_max} (26.5.2.2)")

    # ductility / practical
    if c.spacing < 75:
        r.append("spacing < 75 congested")
    if c.thick < 100:
        r.append("thick < 100")

    # development length must fit the span
    if BENT[c.dia] * 1.3 > c.span / 4:
        r.append(f"Ld {BENT[c.dia] * 1.3:.0f} > quarter span")

    # moment capacity vs applied
    fck, fy = FS[c.grade], FY["Fe500"]
    mu = 0.87 * fy * c.ast * d_eff * (1 - 1.005 * fy * c.ast / (fck * WIDTH * d_eff))
    m_applied = (1.5 * 0.125 * c.load + 0.125 * 25 * c.thick / 1000 * 1.5) * c.span ** 2 / 1e6
    if mu / 1e6 < m_applied:
        r.append(f"Mu {mu / 1e6:.1f} < Mapp {m_applied:.1f}")

    return Verdict(not r, r)