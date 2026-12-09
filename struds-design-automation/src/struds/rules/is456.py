"""IS 456:2000 rule set. Each rule returns findings for one element.

Rules are pure: no DB, no solver, no rendering. Clause numbers are carried so the
report cites the code rather than asserting an opinion.
"""
from __future__ import annotations

from struds.ir import Beam, Column, Footing, Slab
from struds.rules.finding import Finding, Sev

COVER = {"M20": 30, "M25": 30, "M30": 40, "M35": 40, "M40": 45, "M45": 45, "M50": 50}
BAR_DIA = {"8": 8, "10": 10, "12": 12, "16": 16, "20": 20, "25": 25, "32": 32}
UNIT = {8: 0.395, 10: 0.617, 12: 0.888, 16: 1.580, 20: 2.470, 25: 3.855, 32: 6.313}


def _f(code, sev, clause, el, msg, fix="") -> Finding:
    return Finding(code, sev, clause, el.mark, el.line, msg, fix)


# ---------- column ----------
def col_min_dia(c: Column) -> list[Finding]:
    dia = min(BAR_DIA.get(k, 0) for k in c.flags.get("main_dia", ["12"]))
    if dia < 12:
        return [_f("C101", Sev.ERROR, "26.5.3.1(a)", c, f"main bar {dia} mm < 12 mm", "use T12 or larger")]
    return []


def col_steel_ratio(c: Column, ast: float) -> list[Finding]:
    ag = c.b * c.d
    pct = ast / ag * 100
    out = []
    if pct < 0.8:
        out.append(_f("C102", Sev.ERROR, "26.5.3.1(b)", c, f"steel {pct:.2f}% < 0.8%", "increase bars"))
    if pct > 6.0:
        out.append(_f("C103", Sev.ERROR, "26.5.3.1(b)", c, f"steel {pct:.2f}% > 6%", "reduce bars or enlarge"))
    if pct > 4.0:
        out.append(_f("C104", Sev.WARN, "26.5.3.1(b)", c, f"steel {pct:.2f}% > 4% laps congested", "consider splice offset"))
    return out


def col_ties(c: Column) -> list[Finding]:
    tie = BAR_DIA.get(c.flags.get("tie_dia", ["8"])[0], 8)
    main = BAR_DIA.get(c.flags.get("main_dia", ["12"])[0], 12)
    sp = int(c.flags.get("tie_spacing", ["150"])[0])
    out = []
    if tie < max(5, main / 4):
        out.append(_f("C105", Sev.ERROR, "26.5.3.2(a)", c, f"tie T{tie} < 1/4 main T{main}", f"use T{max(6, round(main / 4))}"))
    lim = min(c.b, c.d, 16 * main)
    if sp > lim:
        out.append(_f("C106", Sev.ERROR, "26.5.3.2(b)", c, f"tie spacing {sp} > {lim}", f"set spacing {int(lim // 25) * 25}"))
    return out


def col_cover(c: Column) -> list[Finding]:
    need = COVER[c.grade]
    if int(c.flags.get("cover", [str(need)])[0]) < need:
        return [_f("C107", Sev.ERROR, "26.4.2", c, f"cover below {need} mm for {c.grade}", f"set cover {need}")]
    return []


def col_slender(c: Column) -> list[Finding]:
    n = (c.level_to - c.level_from) / min(c.b, c.d)
    if n > 12:
        return [_f("C108", Sev.ERROR, "25.3.1", c, f"slenderness {n:.1f} > 12 — second order needed", "enlarge or add bracing")]
    if n > 10:
        return [_f("C109", Sev.WARN, "25.3.1", c, f"slenderness {n:.1f} > 10", "check eccentricity")]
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
        return [_f("B103", Sev.ERROR, "26.5.1.5", b, f"stirrup spacing {sp} > 0.75d = {lim:.0f}", f"set {int(lim // 25) * 25}")]
    return []


def beam_side_face(b: Beam) -> list[Finding]:
    if b.d > 750 and int(b.flags.get("side_bars", ["0"])[0]) == 0:
        return [_f("B104", Sev.ERROR, "26.5.1.3", b, f"depth {b.d} > 750 without side face steel", "add side bars")]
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
        return [_f("S101", Sev.ERROR, "26.5.2.1", s, f"Ast {ast:.0f} < {need:.0f} mm2/m", "tighten spacing")]
    return []


def slab_spacing(s: Slab, sp: int) -> list[Finding]:
    lim = min(3 * s.thick, 300)
    if sp > lim:
        return [_f("S102", Sev.ERROR, "26.5.2.2", s, f"spacing {sp} > {lim:.0f}", f"set {int(lim // 25) * 25}")]
    return []


def slab_deflection(s: Slab) -> list[Finding]:
    lim = 26 if s.way == "1WAY" else 30
    d = s.thick - 20 - 6
    r = max(s.span_a, s.span_b) / d
    if r > lim:
        return [_f("S103", Sev.ERROR, "23.2.1", s, f"span/d {r:.1f} > {lim}", "increase thickness")]
    return []


# ---------- footing ----------
def foot_punching(f: Footing, col_b: int, col_d: int, pu: float) -> list[Finding]:
    """Perimeter shear at d/2 from the column face, IS 456:31.6."""
    d = f.depth - 50 - 16
    perim = 2 * (col_b + col_d + 2 * d)
    tau_v = pu * 1000 / (perim * d)
    ks = min(1.0, 0.5 + col_b / col_d)
    tau_c = ks * 0.25 * (f.grade[-2:] and float(f.grade[1:])) ** 0.5
    if tau_v > tau_c:
        return [_f("F101", Sev.ERROR, "31.6.3", f,
                   f"punching tau_v {tau_v:.2f} > tau_c {tau_c:.2f} N/mm2", "deepen footing or add dowels")]
    if tau_v > 0.85 * tau_c:
        return [_f("F102", Sev.WARN, "31.6.3", f, f"punching utilisation {tau_v / tau_c * 100:.0f}%", "review depth")]
    return []


def foot_one_way(f: Footing, col_b: int, pu: float) -> list[Finding]:
    d = f.depth - 50 - 16
    proj = (f.l - col_b) / 2
    vu = pu * proj / f.l
    tau_v = vu * 1000 / (1000 * d)
    tau_c = 0.28
    if tau_v > tau_c:
        return [_f("F103", Sev.ERROR, "34.2.4", f, f"one-way shear {tau_v:.2f} > {tau_c}", "deepen footing")]
    return []


def foot_sbc(f: Footing, service_load: float) -> list[Finding]:
    press = service_load / (f.l * f.w) * 1e3
    if press > f.sbc:
        return [_f("F104", Sev.ERROR, "34.1", f, f"bearing pressure {press:.0f} > SBC {f.sbc} kN/m2", "enlarge plan")]
    return []


def foot_cover(f: Footing) -> list[Finding]:
    if int(f.flags.get("cover", ["50"])[0]) < 50:
        return [_f("F105", Sev.ERROR, "34.1.2", f, "cover < 50 mm for earth face", "set cover 50")]
    return []


# ---------- global ----------
def grade_min(el) -> list[Finding]:
    if el.grade in ("M20",) and isinstance(el, Column):
        return [_f("G101", Sev.WARN, "6.1.3", el, "M20 column — M25 preferred", "upgrade grade")]
    return []


REGISTRY = {
    Column: [col_min_dia, col_ties, col_cover, col_slender, grade_min],
    Beam: [beam_width, beam_min_bars, beam_stirrups, beam_side_face, beam_cover],
    Slab: [slab_deflection],
    Footing: [foot_cover],
}