"""Typed IR + semantic validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class Sev(str, Enum):  # noqa: UP042 - preserve legacy str(Sev)
    ERROR = "ERROR"
    WARN = "WARN"


@dataclass
class Diag:
    code: str
    sev: Sev
    line: int
    msg: str

    def __str__(self):
        return f"{self.sev.value} {self.code} line {self.line}: {self.msg}"


class Codes:
    DIM_ORDER = "E_DIM_ORDER"
    DIM_RANGE = "E_DIM_RANGE"
    COVER = "E_COVER"
    LEVEL_ORDER = "E_LEVEL_ORDER"
    SLENDERNESS = "E_SLENDERNESS"
    SPAN_RATIO = "E_SPAN_RATIO"
    DUP_MARK = "E_DUP_MARK"
    UNRESOLVED = "E_UNRESOLVED"
    WRONG_TYPE = "E_WRONG_TYPE"
    SBC = "E_SBC"
    PUNCHING = "E_PUNCHING"
    DEPTH_ORDER = "E_DEPTH_ORDER"
    GRADE_LOW = "W_GRADE_LOW"
    THICK_LOW = "W_THICK_LOW"


def mm(tok) -> int:
    return int(str(tok))


def dim2(tok) -> tuple[int, int]:
    a, b = str(tok).split("x")
    return int(a), int(b)


def dim3(tok) -> tuple[int, int, int]:
    a, b, c = str(tok).split("x")
    return int(a), int(b), int(c)


def level(tok) -> int:
    s = str(tok)
    sign = -1 if s.startswith("-") else 1
    whole, frac = s.lstrip("+-").split(".")
    # Grammar allows 1-3 decimals; pad so -1.8 reads as 1800 mm, not 1008 mm.
    return sign * (int(whole) * 1000 + int((frac + "000")[:3]))


@dataclass
class Base:
    mark: str
    line: int
    flags: dict = field(default_factory=dict)


@dataclass
class Column(Base):
    b: int = 0
    d: int = 0
    grade: str = ""
    steel: str = ""
    level_from: int = 0
    level_to: int = 0
    grid: str = ""
    group: str | None = None
    zone: str = "Z3"
    pu: float | None = None


@dataclass
class Beam(Base):
    b: int = 0
    d: int = 0
    grade: str = ""
    steel: str = ""
    grid_from: str = ""
    grid_to: str = ""
    load_udl: float = 0.0
    support: list = field(default_factory=list)
    group: str | None = None


@dataclass
class Slab(Base):
    way: Literal["1WAY", "2WAY"] = "2WAY"
    span_a: int = 0
    span_b: int = 0
    thick: int = 0
    grade: str = ""
    steel: str = ""
    support: list = field(default_factory=list)
    dl: float = 0.0
    ll: float = 0.0
    group: str | None = None


@dataclass
class Footing(Base):
    l: int = 0  # noqa: E741 - public footing length field
    w: int = 0
    depth: int = 0
    grade: str = ""
    steel: str = ""
    under: str = ""
    sbc: int = 0
    founding: int = 0
    group: str | None = None
    col_b: int | None = None
    col_d: int | None = None
    pu: float | None = None
    position: str = "center"
    outer_overhang_mm: int = 50


# validation
SLAB_MIN_T = {"1WAY": 100, "2WAY": 110}
SLAB_MAX_RATIO = {"1WAY": 26, "2WAY": 30}


def validate_slab(s: Slab) -> list[Diag]:
    d = []
    if s.flags.get("type_assumed"):
        d.append(Diag("W_SLAB_TYPE", Sev.WARN, s.line,
                      f"SLAB {s.mark}: type= not given, assumed 2WAY"))
    if s.thick < SLAB_MIN_T[s.way]:
        d.append(
            Diag(
                Codes.THICK_LOW,
                Sev.WARN,
                s.line,
                f"SLAB {s.mark} thick {s.thick} < {SLAB_MIN_T[s.way]} mm min for {s.way}",
            )
        )
    span = max(s.span_a, s.span_b)
    if s.thick > 0:
        ratio = span / s.thick
        lim = SLAB_MAX_RATIO[s.way]
        if ratio > lim:
            d.append(
                Diag(
                    Codes.SPAN_RATIO,
                    Sev.ERROR,
                    s.line,
                    f"SLAB {s.mark} span/thick {ratio:.1f} > {lim} (IS 456 Cl 23.2.1)",
                )
            )
    return d


def validate_column(c: Column) -> list[Diag]:
    d = []
    if c.b > c.d:
        d.append(
            Diag(
                Codes.DIM_ORDER,
                Sev.WARN,
                c.line,
                f"COLUMN {c.mark}: b({c.b}) > d({c.d}), convention is b ≤ d",
            )
        )
    if c.level_from >= c.level_to:
        d.append(
            Diag(
                Codes.LEVEL_ORDER,
                Sev.ERROR,
                c.line,
                f"COLUMN {c.mark}: from({c.level_from}) ≥ to({c.level_to})",
            )
        )
    if c.b < 230:
        d.append(
            Diag(
                Codes.DIM_RANGE,
                Sev.WARN,
                c.line,
                f"COLUMN {c.mark}: b={c.b} < 230 mm (IS 456 Cl 25.1.3)",
            )
        )
    return d


def validate_footing(f: Footing) -> list[Diag]:
    d = []
    if f.sbc <= 0 or f.sbc > 500:
        d.append(
            Diag(Codes.SBC, Sev.WARN, f.line, f"FOOTING {f.mark}: SBC={f.sbc} kN/m² looks unusual")
        )
    return d


def validate_beam(bm: Beam) -> list[Diag]:
    d = []
    if bm.b < 200 or bm.d < 300:
        d.append(
            Diag(Codes.DIM_RANGE, Sev.ERROR, bm.line, f"BEAM {bm.mark} below 200x300 mm")
        )
    if bm.b > bm.d:
        d.append(Diag(Codes.DIM_ORDER, Sev.ERROR, bm.line, f"BEAM {bm.mark} width > depth"))
    if bm.load_udl <= 0:
        d.append(Diag(Codes.DIM_RANGE, Sev.ERROR, bm.line, f"BEAM {bm.mark} needs UDL > 0"))
    return d


def validate_refs(nodes: list, index: dict[str, type]) -> list[Diag]:
    d = []
    for n in nodes:
        refs: list = []
        if isinstance(n, Beam):
            refs = n.support
        elif isinstance(n, Slab):
            refs = n.support
        elif isinstance(n, Footing):
            refs = [n.under]
        for r in refs:
            if r not in index:
                d.append(
                    Diag(Codes.UNRESOLVED, Sev.ERROR, n.line, f"{n.mark} references unknown {r}")
                )
    return d


# ── Op / directive IR nodes (added for packaged-suite parity) ────────────────
# These match the dataclasses in the packaged struds-design-automation/src/struds/ir.py
# so that test_parser_acceptance (G3 twin) can import them from canonical struds.ir.

@dataclass
class GroupOp(Base):
    kind: str = ""
    tol: int = 0
    maxspan: int | None = None
    tiers: int | None = None
    by: str | None = None
    drift: float | None = None
    sbc_band: int | None = None
    target: str | None = None


@dataclass
class OptOp(Base):
    target_kind: str = ""
    target: str = ""
    objective: str = ""
    constraints: list = field(default_factory=list)
    allow_thick_var: int = 0
    allow_grade_up: bool = False
    seed: int = 0


@dataclass
class SheetOp(Base):
    verb: str = ""
    type: str = ""
    scope: str = ""
    project: str = ""
    include_in: tuple = ()
    scale: str = "1:100"
    after: str | None = None


@dataclass
class BinderOp(Base):
    verb: str = ""
    code: str = ""
    project: str = ""
    rev: str = ""
    title: str = ""
    pdfa: str = "2b"
    sign: bool = True


@dataclass
class CheckOp(Base):
    project: str = ""
    ruleset: list = field(default_factory=list)
    fail_on: str = "ERROR"


@dataclass
class ReviewOp(Base):
    project: str = ""
    required: str = ""
    status: str = "HOLD"


@dataclass
class IssueOp(Base):
    project: str = ""
    rev: str = ""
    approver: str = ""
    stamp: bool = True


@dataclass
class UndoOp(Base):
    txid: str = ""


# Constants also expected by packaged tests
COL_MIN_DIM = 230
COVER_MIN = {"M20": 30, "M25": 30, "M30": 40, "M35": 40, "M40": 45, "M45": 45, "M50": 50}


def validate_all(nodes) -> list[Diag]:
    diags = []
    for n in nodes:
        if isinstance(n, Slab):
            diags.extend(validate_slab(n))
        elif isinstance(n, Column):
            diags.extend(validate_column(n))
        elif isinstance(n, Footing):
            diags.extend(validate_footing(n))
    return diags


# ---------------------------------------------------------------------------
# Tree → IR transform
# ---------------------------------------------------------------------------
# NOTE: in instruction.lark the kv keys are string literals ("size"i "=" …),
# so Lark drops them from the tree. Values keep their terminal types
# (DIM2, GRADE, LEVEL, GRIDREF, GROUPID, MARK, INT, __ANON_n…), so the
# transform classifies each kv by token type. Repeated types (LEVEL in
# column, GRIDREF in beam) disambiguate by source order (from, then to).


def _line_no(tree):
    meta = getattr(tree, "meta", None)
    if meta is not None and getattr(meta, "line", None):
        return meta.line
    return 0


def _flags(children):
    fl = {}
    for ch in children:
        if getattr(ch, "data", None) == "flag":
            for f in ch.children:
                fd = getattr(f, "data", None)
                if fd is not None:
                    fl[str(fd)] = str(f.children[0]) if f.children else True
    return fl


def transform(tree) -> list:
    """Return the IR node list for ``tree``.

    ``parser.parse()`` already returns typed IR nodes, so a node list is
    passed through unchanged. A raw Lark ``Tree`` (legacy callers) is still
    walked: element verbs become typed dataclasses and ``@``-verbs become
    keyed dicts.
    """
    if isinstance(tree, list):
        return list(tree)
    nodes: list = []
    for line in tree.find_data("line"):
        inst = next((c for c in line.children if getattr(c, "data", None) == "instruction"), None)
        if inst is None:
            continue
        head = inst.children[0]
        if head.data == "elem":
            head = head.children[0]
        rule = str(head.data)
        kids = head.children
        line_no = _line_no(head)
        flags = _flags(kids)

        if rule in ("column", "beam", "slab", "footing"):
            nodes.append(_element(rule, kids, line_no, flags))
        else:
            nodes.append(_directive(rule, kids, line_no, flags))
    return nodes


def _collect(kids):
    """Flatten all value tokens from the kv subtrees, keeping order."""
    toks = []
    for ch in kids[1:]:
        if hasattr(ch, "children") and str(ch.data).endswith("_kv"):
            toks.extend(ch.children)
    return toks


def _by_type(toks, ttype):
    return [t for t in toks if t.type == ttype]


def _anon(toks, prefix):
    return [t for t in toks if str(t).startswith(prefix) and t.type.startswith("__ANON")]


def _element(rule, kids, line_no, flags):
    mark = str(kids[0])
    toks = _collect(kids)

    if rule == "column":
        size = _by_type(toks, "DIM2")
        b, d = dim2(size[0]) if size else (0, 0)
        levels = _by_type(toks, "LEVEL")
        grid = _by_type(toks, "GRIDREF")
        group = _by_type(toks, "GROUPID")
        zone = _by_type(toks, "ZONE")
        return Column(
            mark=mark,
            line=line_no,
            flags=flags,
            b=b,
            d=d,
            grade=str(_by_type(toks, "GRADE")[0]) if _by_type(toks, "GRADE") else "",
            steel=str(_by_type(toks, "STEEL")[0]) if _by_type(toks, "STEEL") else "",
            level_from=level(levels[0]) if len(levels) > 0 else 0,
            level_to=level(levels[1]) if len(levels) > 1 else 0,
            grid=str(grid[0]) if grid else "",
            group=str(group[0]) if group else None,
            zone=str(zone[0]) if zone else "Z3",
        )
    if rule == "beam":
        size = _by_type(toks, "DIM2")
        b, d = dim2(size[0]) if size else (0, 0)
        gridrefs = _by_type(toks, "GRIDREF")
        udl = _anon(toks, "UDL")
        support = [str(t) for t in _by_type(toks, "MARK")]
        group = _by_type(toks, "GROUPID")
        return Beam(
            mark=mark,
            line=line_no,
            flags=flags,
            b=b,
            d=d,
            grade=str(_by_type(toks, "GRADE")[0]) if _by_type(toks, "GRADE") else "",
            steel=str(_by_type(toks, "STEEL")[0]) if _by_type(toks, "STEEL") else "",
            grid_from=str(gridrefs[0]) if len(gridrefs) > 0 else "",
            grid_to=str(gridrefs[1]) if len(gridrefs) > 1 else "",
            load_udl=float(str(udl[0])[3:]) if udl else 0.0,
            support=support,
            group=str(group[0]) if group else None,
        )
    if rule == "slab":
        span = _by_type(toks, "SPAN")
        span_a, span_b = (int(x) for x in str(span[0]).split("x")) if span else (0, 0)
        load = _anon(toks, "DL")
        dl = ll = 0.0
        if load:
            dlpart, llpart = str(load[0]).split(",")
            dl = float(dlpart[2:])
            ll = float(llpart[2:])
        support = [str(t) for t in _by_type(toks, "MARK")]
        group = _by_type(toks, "GROUPID")
        thick = _by_type(toks, "INT")
        # slab `type` (1WAY/2WAY) is a filtered literal; default to 2WAY
        return Slab(
            mark=mark,
            line=line_no,
            flags=flags,
            way="2WAY",
            span_a=span_a,
            span_b=span_b,
            thick=mm(thick[0]) if thick else 0,
            grade=str(_by_type(toks, "GRADE")[0]) if _by_type(toks, "GRADE") else "",
            steel=str(_by_type(toks, "STEEL")[0]) if _by_type(toks, "STEEL") else "",
            support=support,
            dl=dl,
            ll=ll,
            group=str(group[0]) if group else None,
        )
    # footing
    size = _by_type(toks, "DIM3")
    l_, w, dep = dim3(size[0]) if size else (0, 0, 0)
    marks = _by_type(toks, "MARK")
    ints = _by_type(toks, "INT")
    levels = _by_type(toks, "LEVEL")
    group = _by_type(toks, "GROUPID")
    return Footing(
        mark=mark,
        line=line_no,
        flags=flags,
        l=l_,
        w=w,
        depth=dep,
        grade=str(_by_type(toks, "GRADE")[0]) if _by_type(toks, "GRADE") else "",
        steel=str(_by_type(toks, "STEEL")[0]) if _by_type(toks, "STEEL") else "",
        under=str(marks[0]) if marks else "",
        sbc=mm(ints[0]) if ints else 0,
        founding=level(levels[0]) if levels else 0,
        group=str(group[0]) if group else None,
    )


def _directive(rule, kids, line_no, flags):
    d = {"verb": rule, "line": line_no, "flags": flags}
    for ch in kids:
        if not hasattr(ch, "children"):
            d.setdefault("head", []).append(str(ch))
        elif str(ch.data).endswith("_kv"):
            for t in ch.children:
                d.setdefault("values", []).append(str(t))
    return d
