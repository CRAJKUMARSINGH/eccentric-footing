"""IS 456:2000 rule set. Each rule returns findings for one element.

Rules are pure: no DB, no solver, no rendering. Clause numbers are carried so the
report cites the code rather than asserting an opinion.
"""

from __future__ import annotations

from struds.checks import Finding, Sev
from struds.components import eccentric_footing as ef
from struds.errors import CodeViolation, InputError
from struds.ir import Beam, Column, Footing, Slab

COVER = {"M20": 30, "M25": 30, "M30": 40, "M35": 40, "M40": 45, "M45": 45, "M50": 50}
BAR_DIA = {"8": 8, "10": 10, "12": 12, "16": 16, "20": 20, "25": 25, "32": 32}
UNIT = {8: 0.395, 10: 0.617, 12: 0.888, 16: 1.580, 20: 2.470, 25: 3.855, 32: 6.313}


def _f(code, sev, clause, el, msg, fix="", *, demand=None, limit=None, ok=None) -> Finding:
    return Finding(code, sev, clause, el.mark, el.line, msg, fix, demand, limit, ok)


# ---------- column ----------
def col_min_dia(c: Column) -> list[Finding]:
    dia = min(BAR_DIA.get(k, 0) for k in c.flags.get("main_dia", ["12"]))
    if dia < 12:
        return [
            _f(
                "C101",
                Sev.ERROR,
                "26.5.3.1(a)",
                c,
                f"main bar {dia} mm < 12 mm",
                "use T12 or larger",
            )
        ]
    return []


def col_steel_ratio(c: Column, ast: float) -> list[Finding]:
    ag = c.b * c.d
    pct = ast / ag * 100
    out = []
    if pct < 0.8:
        out.append(
            _f("C102", Sev.ERROR, "26.5.3.1(b)", c, f"steel {pct:.2f}% < 0.8%", "increase bars")
        )
    if pct > 6.0:
        out.append(
            _f(
                "C103",
                Sev.ERROR,
                "26.5.3.1(b)",
                c,
                f"steel {pct:.2f}% > 6%",
                "reduce bars or enlarge",
            )
        )
    if pct > 4.0:
        out.append(
            _f(
                "C104",
                Sev.WARN,
                "26.5.3.1(b)",
                c,
                f"steel {pct:.2f}% > 4% laps congested",
                "consider splice offset",
            )
        )
    return out


def col_ties(c: Column) -> list[Finding]:
    tie = BAR_DIA.get(c.flags.get("tie_dia", ["8"])[0], 8)
    main = BAR_DIA.get(c.flags.get("main_dia", ["12"])[0], 12)
    sp = int(c.flags.get("tie_spacing", ["150"])[0])
    out = []
    if tie < max(5, main / 4):
        out.append(
            _f(
                "C105",
                Sev.ERROR,
                "26.5.3.2(a)",
                c,
                f"tie T{tie} < 1/4 main T{main}",
                f"use T{max(6, round(main / 4))}",
            )
        )
    lim = min(c.b, c.d, 16 * main)
    if sp > lim:
        out.append(
            _f(
                "C106",
                Sev.ERROR,
                "26.5.3.2(b)",
                c,
                f"tie spacing {sp} > {lim}",
                f"set spacing {int(lim // 25) * 25}",
            )
        )
    return out


def col_cover(c: Column) -> list[Finding]:
    need = COVER[c.grade]
    if int(c.flags.get("cover", [str(need)])[0]) < need:
        return [
            _f(
                "C107",
                Sev.ERROR,
                "26.4.2",
                c,
                f"cover below {need} mm for {c.grade}",
                f"set cover {need}",
            )
        ]
    return []


def col_slender(c: Column) -> list[Finding]:
    n = (c.level_to - c.level_from) / min(c.b, c.d)
    if n > 12:
        return [
            _f(
                "C108",
                Sev.ERROR,
                "25.3.1",
                c,
                f"slenderness {n:.1f} > 12 — second order needed",
                "enlarge or add bracing",
            )
        ]
    if n > 10:
        return [
            _f("C109", Sev.WARN, "25.3.1", c, f"slenderness {n:.1f} > 10", "check eccentricity")
        ]
    return []


# ---------- beam ----------
def beam_width(b: Beam) -> list[Finding]:
    if b.b < 200:
        return [_f("B101", Sev.ERROR, "26.5.1.1", b, f"width {b.b} < 200 mm", "widen to 200")]
    return []


def beam_min_bars(b: Beam) -> list[Finding]:
    n = int(b.flags.get("bottom_bars", ["2"])[0])
    if n < 2:
        return [_f("B102", Sev.ERROR, "26.5.1.1(a)", b, f"{n} bottom bars < 2", "use 2 minimum")]
    return []


def beam_stirrups(b: Beam) -> list[Finding]:
    sp = int(b.flags.get("stirrup_spacing", ["150"])[0])
    lim = 0.75 * b.d
    if sp > lim:
        return [
            _f(
                "B103",
                Sev.ERROR,
                "26.5.1.5",
                b,
                f"stirrup spacing {sp} > 0.75d = {lim:.0f}",
                f"set {int(lim // 25) * 25}",
            )
        ]
    return []


def beam_side_face(b: Beam) -> list[Finding]:
    if b.d > 750 and int(b.flags.get("side_bars", ["0"])[0]) == 0:
        return [
            _f(
                "B104",
                Sev.ERROR,
                "26.5.1.3",
                b,
                f"depth {b.d} > 750 without side face steel",
                "add side bars",
            )
        ]
    return []


def beam_cover(b: Beam) -> list[Finding]:
    need = COVER[b.grade]
    if int(b.flags.get("cover", [str(need)])[0]) < need:
        return [_f("B105", Sev.ERROR, "26.4.2", b, f"cover below {need} mm", f"set cover {need}")]
    return []


# ---------- slab ----------
def slab_min_steel(s: Slab, ast: float) -> list[Finding]:
    need = 0.0012 * 1000 * s.thick
    if ast < need:
        return [
            _f(
                "S101",
                Sev.ERROR,
                "26.5.2.1",
                s,
                f"Ast {ast:.0f} < {need:.0f} mm2/m",
                "tighten spacing",
            )
        ]
    return []


def slab_spacing(s: Slab, sp: int) -> list[Finding]:
    lim = min(3 * s.thick, 300)
    if sp > lim:
        return [
            _f(
                "S102",
                Sev.ERROR,
                "26.5.2.2",
                s,
                f"spacing {sp} > {lim:.0f}",
                f"set {int(lim // 25) * 25}",
            )
        ]
    return []


def slab_deflection(s: Slab) -> list[Finding]:
    lim = 26 if s.way == "1WAY" else 30
    d = s.thick - 20 - 6
    r = max(s.span_a, s.span_b) / d
    if r > lim:
        return [_f("S103", Sev.ERROR, "23.2.1", s, f"span/d {r:.1f} > {lim}", "increase thickness")]
    return []


# ---------- footing ----------
def cover_of(f: Footing) -> int:
    """Earth-face cover from the node flag, defaulting to the 50 mm minimum."""
    return int(f.flags.get("cover", ["50"])[0])


def eff_depth(f: Footing) -> float:
    """Effective depth to the tension steel, mm."""
    return f.depth - cover_of(f) - getattr(f, "bar_dia", 16) / 2.0


def foot_cover(f: Footing) -> list[Finding]:
    if cover_of(f) < 50:
        return [_f("F105", Sev.ERROR, "34.1.2", f, "cover < 50 mm for earth face", "set cover 50")]
    return []


def _flag_f(f, key, default=0.0):
    return float(f.flags.get(key, [str(default)])[0])


def _flag_i(f, key, default):
    return int(f.flags.get(key, [str(default)])[0])


# check key -> (code, clause, label, fix)
_FOOT = {
    "bearing_ok": ("F104", "34.1", "bearing pressure", "enlarge plan or reduce load"),
    "contact_ok": ("F110", "34.1", "contact fraction", "enlarge plan, resultant outside the kern"),
    "punch_ok": ("F101", "31.6.3", "punching shear", "deepen footing or add dowels"),
    "oneway_x_ok": ("F103", "34.2.4", "one-way shear x", "deepen footing"),
    "oneway_y_ok": ("F111", "34.2.4", "one-way shear y", "deepen footing"),
    "flexure_x_ok": ("F112", "38.1", "flexure x", "deepen or increase steel"),
    "flexure_y_ok": ("F113", "38.1", "flexure y", "deepen or increase steel"),
}


def _ratio(demand, limit):
    return demand / limit if limit else None


_PAIR = {
    "bearing_ok": lambda c: (c["qmax_kpa"], c["sbc_gross_kpa"]),
    "contact_ok": lambda c: (2 / 3, c["contact_fraction"]),
    "punch_ok": lambda c: (c["punch_tv"], c["punch_tau_all"]),
    "oneway_x_ok": lambda c: (c["oneway_x_tv"], c["oneway_x_tc"]),
    "oneway_y_ok": lambda c: (c["oneway_y_tv"], c["oneway_y_tc"]),
    "flexure_x_ok": lambda c: (c["flexure_x_Mu"], c["flexure_x_Mu_lim"]),
    "flexure_y_ok": lambda c: (c["flexure_y_Mu"], c["flexure_y_Mu_lim"]),
}


def _pair(c, key):
    """Demand and limit for one check. Both in the check's own units."""
    return _PAIR[key](c)


def foot_checks(f: Footing) -> list[Finding]:
    """Every footing check, passing ones included, through the component designer.

    ``demand``/``limit`` are populated so a caller can render the numbers and a
    test can assert direction. Single pass — the rule reports whether the stated
    size works, it does not resize it.
    """
    if f.col_b is None or f.col_d is None:
        return [
            _f(
                "F108",
                Sev.WARN,
                "31.6.3",
                f,
                f"column {f.under} section unresolved — footing not checked",
                "run resolve before the rule pass",
            )
        ]

    # l and w are millimetres, SBC is kN/m², so the derived load is (l·w)/1e6 m².
    service = float(f.pu) if f.pu else f.sbc * f.l * f.w / 1e6
    out: list[Finding] = []
    if f.pu is None:
        out.append(
            _f(
                "F106",
                Sev.WARN,
                "34.1",
                f,
                "no Pu on the footing — load derived from SBC, bearing check is not independent",
                "record the column load",
            )
        )
    if not _flag_f(f, "m_x") and not _flag_f(f, "m_y"):
        out.append(
            _f(
                "F107",
                Sev.WARN,
                "34.1",
                f,
                "no applied moment — pad checked concentric only",
                "record m_x/m_y, or confirm the pad is genuinely central",
            )
        )

    try:
        res = ef._design_impl(
            P_kN=service,
            Mx_kNm=_flag_f(f, "m_x"),
            My_kNm=_flag_f(f, "m_y"),
            col_x_mm=f.col_b,
            col_y_mm=f.col_d,
            length_mm=f.l,
            width_mm=f.w,
            depth_mm=f.depth,
            net_sbc_kpa=f.sbc,
            df_mm=_flag_i(f, "df", 750),
            fck=int(f.grade[1:]),
            fy=_flag_i(f, "fy", 415),
            position=f.position,
            outer_overhang_mm=f.outer_overhang_mm,
            iterate=False,
        )
    except CodeViolation as exc:
        return out + [_f("F114", Sev.ERROR, "34.1", f, exc.why, "enlarge or deepen")]
    except InputError as exc:
        return out + [_f("F115", Sev.ERROR, exc.field or "34.1", f, exc.why, "correct the input")]

    for key, (code, clause, label, fix) in _FOOT.items():
        demand, limit = _pair(res["checks"], key)
        ok = bool(res["checks"][key])
        out.append(
            _f(
                code,
                Sev.INFO if ok else Sev.ERROR,
                clause,
                f,
                f"{label} {demand:.2f} vs {limit:.2f}",
                fix,
                demand=demand,
                limit=limit,
                ok=ok,
            )
        )
        util = _ratio(demand, limit)
        if ok and util is not None and 0.85 <= util < 1.0:
            out.append(
                _f(
                    f"{code}w",
                    Sev.WARN,
                    clause,
                    f,
                    f"{label} at {util * 100:.0f}%",
                    fix,
                    demand=demand,
                    limit=limit,
                    ok=True,
                )
            )
    return out


def foot_design(f: Footing) -> list[Finding]:
    """Only the footing findings worth reporting: warnings and errors."""
    return [x for x in foot_checks(f) if x.sev > Sev.INFO]


# ---------- global ----------
def grade_min(el) -> list[Finding]:
    if el.grade in ("M20",) and isinstance(el, Column):
        return [_f("G101", Sev.WARN, "6.1.3", el, "M20 column — M25 preferred", "upgrade grade")]
    return []


REGISTRY = {
    Column: [col_min_dia, col_ties, col_cover, col_slender, grade_min],
    Beam: [beam_width, beam_min_bars, beam_stirrups, beam_side_face, beam_cover],
    Slab: [slab_deflection],
    Footing: [foot_cover, foot_design],
}
