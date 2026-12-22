"""MILP: minimum steel per group, subject to pre-screened code constraints.

Candidates are filtered by hard checks first (so the model stays small and linear),
then every selected candidate is re-verified independently in checks_is456.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from struds.opt.checks_is456 import Candidate, check_candidate


class Infeasible(Exception):
    pass


@dataclass(slots=True)
class Group:
    id: str
    max_span: int
    kind: str = "SLAB"
    load: float = 0.0


@dataclass(slots=True)
class Solution:
    picks: dict[str, Candidate]
    steel_kg: float
    types: int
    baseline_kg: float
    seed: int
    trace: list[str] = field(default_factory=list)

    @property
    def delta_pct(self) -> float:
        return (0.0 if self.baseline_kg == 0
                else (self.steel_kg - self.baseline_kg) / self.baseline_kg * 100)


def _candidates(g: Group, allow_thick_var: int, allow_grade_up: bool) -> list[Candidate]:
    out: list[Candidate] = []
    base_t = max(100, round(g.max_span / 30 / 25) * 25)
    thick_opts = {base_t + d for d in range(-allow_thick_var, allow_thick_var + 1, 25)} | {base_t}
    for t in sorted(x for x in thick_opts if x > 0):
        for grade in ("M25", "M30", "M35") if allow_grade_up else ("M25",):
            for dia in (8, 10, 12, 16):
                for sp in (100, 125, 150, 175, 200):
                    c = Candidate(group=g.id, thick=t, grade=grade, dia=dia, spacing=sp,
                                  span=g.max_span, load=g.load)
                    if check_candidate(c).ok:
                        out.append(c)
    return out


def solve(groups: list[Group], baseline: dict[str, Candidate], *,
          allow_thick_var: int = 0, allow_grade_up: bool = False,
          max_types: int | None = None, seed: int = 0) -> Solution:
    if not groups:
        raise Infeasible("no groups")

    cand: list[Candidate] = []
    for g in groups:
        cs = _candidates(g, allow_thick_var, allow_grade_up)
        if not cs:
            raise Infeasible(f"group {g.id}: no candidate passes code checks")
        cand += cs

    n = len(cand)
    gidx = {g.id: i for i, g in enumerate(groups)}
    kg = np.array([c.steel_kg for c in cand], dtype=float)
    # deterministic tie-break so identical inputs give identical output
    kg = kg + np.arange(n) * 1e-6

    rows: list[np.ndarray] = []
    lo: list[float] = []
    hi: list[float] = []

    # exactly one candidate per group
    for gid, _gi in gidx.items():
        row = np.zeros(n)
        for j, c in enumerate(cand):
            if c.group == gid:
                row[j] = 1.0
        rows.append(row)
        lo.append(1.0)
        hi.append(1.0)

    if max_types:
        # type signature = (thick, grade, dia, spacing); cap distinct signatures
        sigs = sorted({(c.thick, c.grade, c.dia, c.spacing) for c in cand})
        for sig in sigs:
            row = np.zeros(n)
            for j, c in enumerate(cand):
                if (c.thick, c.grade, c.dia, c.spacing) == sig:
                    row[j] = -1.0
            rows.append(row)
            lo.append(-np.inf)
            hi.append(0.0)

    A = np.vstack(rows)
    res = milp(
        c=kg,
        constraints=LinearConstraint(A, lo, hi),
        integrality=np.ones(n),
        bounds=Bounds(0, 1),
        # random_seed omitted: not a valid scipy 1.14 milp() key (RuntimeWarning).
        # Determinism is enforced by the numpy tie-break kg += arange(n)*1e-6 above.
        options={"time_limit": 30, "mip_rel_gap": 0.01, "presolve": True},
    )
    if res.x is None:
        raise Infeasible(res.message or "solver found no solution")

    picks: dict[str, Candidate] = {}
    for j in np.flatnonzero(res.x > 0.5):
        c = cand[j]
        picks[c.group] = c

    for gid, c in picks.items():
        v = check_candidate(c)
        if not v.ok:
            raise Infeasible(f"verifier rejected {gid}: {v.reasons}")

    base_kg = sum(baseline[g.id].steel_kg for g in groups if g.id in baseline)
    return Solution(
        picks=picks,
        steel_kg=sum(c.steel_kg for c in picks.values()),
        types=len({(c.thick, c.grade, c.dia, c.spacing) for c in picks.values()}),
        baseline_kg=base_kg,
        seed=seed,
        trace=[f"{gid}: {c.thick}mm {c.grade} T{c.dia}@{c.spacing} = {c.steel_kg:.1f} kg"
               for gid, c in picks.items()],
    )