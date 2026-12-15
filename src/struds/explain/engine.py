"""Explain a single proposed line: resolve it, compute demands, list the checks it engages."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from struds.design import moment, rebar
from struds.explain import clauses
from struds.ir import Beam, Column, Footing, Slab
from struds.rules.is456 import COVER

# W9 replaces this with the draw registry once that port lands.
SHEETS = {
    "Column": ("COL_PLAN", "COL_SECTION", "COL_SCHEDULE", "COL_DETAIL"),
    "Beam": ("BEAM_PLAN", "BEAM_SECTION", "BEAM_SCHEDULE"),
    "Slab": ("SLAB_PLAN", "SLAB_SECTION", "SLAB_SCHEDULE"),
    "Footing": ("FOOTING_PLAN", "FOOTING_SECTION", "FOOTING_SCHEDULE"),
}


class ExplainError(Exception):
    pass


@dataclass(slots=True)
class Step:
    label: str
    value: str
    clause: str = ""
    ok: bool = True
    demand: float | None = None
    limit: float | None = None
    frozen: bool = False

    @classmethod
    def from_finding(cls, f) -> Step:
        return cls(
            f.msg.split(" vs ")[0] if f.ok is not None else f.msg,
            f.msg,
            f.clause,
            bool(f.ok),
            f.demand,
            f.limit,
            f.is_("frozen"),
        )

    def render(self) -> str:
        mark = "ok  " if self.ok else "FAIL"
        detail = (
            f" ({self.demand:.2f} / {self.limit:.2f})"
            if self.demand is not None and self.limit
            else ""
        )
        line = f"  {mark} {self.label:22} {self.value}{detail}"
        if self.clause:
            note = " [frozen]" if self.frozen else ""
            line += f"   [{self.clause}]{note}"
            line += f'\n       "{clauses.text(self.clause)}"'
        return line


@dataclass(slots=True)
class Explanation:
    mark: str
    kind: str
    steps: list[Step] = field(default_factory=list)
    refs: list[tuple[str, str, bool]] = field(default_factory=list)
    downstream: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def failures(self) -> list[Step]:
        return [s for s in self.steps if not s.ok]

    def render(self) -> str:
        head = f"EXPLAIN {self.kind} {self.mark}"
        if self.error:
            return f"{head}\n  ERROR {self.error}"
        lines = [head, "-" * 74]
        if self.refs:
            lines.append("  resolved references")
            for mark, kind, ok in self.refs:
                lines.append(
                    f"    {'ok  ' if ok else 'FAIL'} {mark} -> {kind if ok else 'unknown'}"
                )
        lines.append("  derivation")
        lines += [s.render() for s in self.steps]
        if self.downstream:
            lines.append("  downstream sheets")
            lines.append("    " + ", ".join(self.downstream))
        lines.append("-" * 74)
        lines.append(f"  {len(self.failures)} failing check(s)")
        return "\n".join(lines)


def _refs(con: sqlite3.Connection, marks: list[str]) -> list[tuple[str, str, bool]]:
    out = []
    for m in marks:
        r = con.execute("SELECT kind FROM element WHERE mark=?", (m,)).fetchone()
        out.append((m, r[0] if r else "", bool(r)))
    return out


def _downstream(kind: str) -> list[str]:
    return sorted((*SHEETS[kind], "BBS_SUMMARY"))


def explain(con: sqlite3.Connection, node) -> Explanation:
    kind = type(node).__name__
    if kind not in ("Column", "Beam", "Slab", "Footing"):
        raise ExplainError(f"cannot explain {kind}")
    ex = Explanation(node.mark, kind.upper(), downstream=_downstream(kind))

    if isinstance(node, Slab):
        ex.refs = _refs(con, node.support)
        if not all(ok for _, _, ok in ex.refs):
            ex.error = "unresolved support reference"
            return ex
        d_eff = node.thick - COVER[node.grade] - 6
        w = moment.slab_load(node.thick, node.dl, node.ll)
        ex.steps.append(Step("design load", f"{w:.2f} kN/m2"))
        mu = moment.mu_udl(w, max(node.span_a, node.span_b))
        ex.steps.append(Step("moment Mu", f"{mu / 1e6:.2f} kNm/m"))
        ast_req = None
        m = None
        try:
            ast_req = moment.ast_required(mu, 1000, d_eff, node.grade)
        except ValueError as e:
            ex.steps.append(Step("section capacity", str(e), ok=False))
        if ast_req is not None:
            ex.steps.append(Step("Ast required", f"{ast_req:.0f} mm2/m"))
            try:
                m = rebar.mesh(ast_req, node.thick)
            except rebar.NoRebar as e:
                ex.steps.append(Step("bar selection", str(e), ok=False))
            else:
                ex.steps.append(Step("bar selection", f"T{m.dia}@{m.spacing} = {m.ast:.0f} mm2/m"))
        ex.steps += _slab_checks(node, ast_req, m)

    elif isinstance(node, Beam):
        ex.refs = _refs(con, node.support)
        if not all(ok for _, _, ok in ex.refs):
            ex.error = "unresolved support reference"
            return ex
        d_eff = node.d - COVER[node.grade] - 8
        w = moment.beam_load(node.b, node.d, node.load_udl)
        ex.steps.append(Step("design load", f"{w:.2f} kN/m (5000 mm span assumed)"))
        mu = moment.mu_udl(w, 5000)
        ex.steps.append(Step("moment Mu", f"{mu / 1e6:.2f} kNm"))
        try:
            ast_req = moment.ast_required(mu, node.b, d_eff, node.grade)
            bars = rebar.column_bars(ast_req, node.b, node.d, min_bars=2)
        except (ValueError, rebar.NoRebar) as e:
            ex.error = str(e)
            return ex
        ex.steps.append(Step("Ast required", f"{ast_req:.0f} mm2"))
        ex.steps.append(Step("bar selection", f"{bars.count}-T{bars.dia} = {bars.ast:.0f} mm2"))
        s_d, s_sp = rebar.stirrup(node.d, bars.dia)
        ex.steps.append(Step("stirrups", f"T{s_d}@{s_sp}"))
        ex.steps += _beam_checks(node, s_sp)

    elif isinstance(node, Column):
        ex.refs = [(node.grid, "GRID", True)]
        d_eff = node.d - COVER[node.grade] - 8
        ex.steps.append(
            Step("slenderness", f"{(node.level_to - node.level_from) / min(node.b, node.d):.1f}")
        )
        try:
            bars = rebar.column_bars(0.008 * node.b * node.d, node.b, node.d)
        except rebar.NoRebar as e:
            ex.error = str(e)
            return ex
        ex.steps.append(
            Step(
                "minimum steel",
                f"{bars.count}-T{bars.dia} = {bars.ast / (node.b * node.d) * 100:.2f}%",
            )
        )
        ex.steps += _column_checks(node, bars)

    elif isinstance(node, Footing):
        col = con.execute("SELECT kind FROM element WHERE mark=?", (node.under,)).fetchone()
        ex.refs = _refs(con, [node.under])
        if not col:
            ex.error = "footing not attached to a column"
            return ex
        ex.steps += _footing_steps(node)

    return ex


def _slab_checks(node, ast_req, m) -> list[Step]:
    lim = 26 if node.way == "1WAY" else 30
    r = max(node.span_a, node.span_b) / node.thick
    out = [Step("span/depth ratio", f"{r:.1f} vs limit {lim}", "23.2.1", r <= lim)]
    need = 0.0012 * 1000 * node.thick
    if ast_req is None:
        out.append(Step("minimum steel", "no valid section", "26.5.2.1", False))
    else:
        out.append(
            Step("minimum steel", f"{ast_req:.0f} vs {need:.0f} mm2/m", "26.5.2.1", ast_req >= need)
        )
    if m is not None:
        sp_max = min(3 * node.thick, 300)
        out.append(
            Step("maximum spacing", f"{m.spacing} vs {sp_max:.0f}", "26.5.2.2", m.spacing <= sp_max)
        )
    return out


def _beam_checks(node, s_sp) -> list[Step]:
    out = [Step("width", f"{node.b} vs 200", "26.5.1.1", node.b >= 200)]
    lim = 0.75 * node.d
    out.append(Step("stirrup spacing", f"{s_sp} vs {lim:.0f}", "26.5.1.5", s_sp <= lim))
    if node.d > 750:
        given = int(node.flags.get("side_bars", ["0"])[0])
        out.append(Step("side face steel", f"{given} bars vs required", "26.5.1.3", given > 0))
    return out


def _column_checks(node, bars) -> list[Step]:
    n = (node.level_to - node.level_from) / min(node.b, node.d)
    out = [Step("slenderness", f"{n:.1f} vs 12", "25.3.1", n <= 12)]
    pct = bars.ast / (node.b * node.d) * 100
    out.append(Step("steel ratio", f"{pct:.2f}% vs 0.8-6%", "26.5.3.1", 0.8 <= pct <= 6.0))
    tie_d = max(6, bars.dia // 4)
    sp = min(node.b, node.d, 16 * bars.dia)
    given_sp = int(node.flags.get("tie_spacing", [str(int(sp // 25) * 25)])[0])
    out.append(Step("tie spacing", f"{given_sp} vs {sp:.0f}", "26.5.3.2(b)", given_sp <= sp))
    out.append(Step("tie diameter", f"T{tie_d}", "26.5.3.2", tie_d >= max(6, bars.dia / 4)))
    return out


def _footing_steps(node) -> list[Step]:
    """Footing explanation, straight off the same checks the rule engine runs."""
    from struds.rules import is456

    out = [Step.from_finding(f) for f in is456.foot_checks(node)]
    d = is456.eff_depth(node)
    cover = is456.cover_of(node)
    out.append(Step("effective depth", f"{d:.0f} mm", "34.1.2", d > 0, d, None))
    out.append(Step("earth cover", f"{cover} mm vs 50", "34.1.2", cover >= 50, cover, 50))
    return out
