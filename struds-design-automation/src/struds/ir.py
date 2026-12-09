"""Typed IR + semantic validation. Grammar guarantees keys; this guarantees sense."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

from lark import Token


class Sev(str, Enum):
    ERROR = "ERROR"
    WARN = "WARN"


@dataclass(slots=True)
class Diag:
    code: str
    sev: Sev
    line: int
    msg: str

    def __str__(self) -> str:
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


# ---------- units ----------
def mm(tok: Token | str) -> int:
    return int(str(tok))


def dim2(tok: Token) -> tuple[int, int]:
    a, b = str(tok).split("x")
    return int(a), int(b)


def dim3(tok: Token) -> tuple[int, int, int]:
    a, b, c = str(tok).split("x")
    return int(a), int(b), int(c)


def level(tok: Token) -> int:
    """'+10.500' -> 10500 mm (integer, always)."""
    s = str(tok)
    sign = -1 if s.startswith("-") else 1
    whole, frac = s.lstrip("+-").split(".")
    return sign * (int(whole) * 1000 + int(frac))


# ---------- nodes ----------
@dataclass(slots=True)
class Base:
    mark: str
    line: int
    flags: dict[str, str | bool] = field(default_factory=dict)


@dataclass(slots=True)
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


@dataclass(slots=True)
class Beam(Base):
    b: int = 0
    d: int = 0
    grade: str = ""
    steel: str = ""
    grid_from: str = ""
    grid_to: str = ""
    load_udl: float = 0.0
    support: list[str] = field(default_factory=list)
    group: str | None = None


@dataclass(slots=True)
class Slab(Base):
    way: Literal["1WAY", "2WAY"] = "2WAY"
    span_a: int = 0
    span_b: int = 0
    thick: int = 0
    grade: str = ""
    steel: str = ""
    support: list[str] = field(default_factory=list)
    dl: float = 0.0
    ll: float = 0.0
    group: str | None = None


@dataclass(slots=True)
class Footing(Base):
    l: int = 0
    w: int = 0
    depth: int = 0
    grade: str = ""
    steel: str = ""
    under: str = ""
    sbc: int = 0
    founding: int = 0
    group: str | None = None


@dataclass(slots=True)
class GroupOp(Base):
    kind: str = ""
    tol: int = 0
    maxspan: int | None = None
    tiers: int | None = None
    by: str | None = None
    drift: float | None = None
    sbc_band: int | None = None
    target: str | None = None


@dataclass(slots=True)
class OptOp(Base):
    target_kind: str = ""
    target: str = ""
    objective: str = ""
    constraints: list[str] = field(default_factory=list)
    allow_thick_var: int = 0
    allow_grade_up: bool = False
    seed: int = 0


@dataclass(slots=True)
class SheetOp(Base):
    verb: str = ""
    type: str = ""
    scope: str = ""
    project: str = ""
    include_in: tuple[str, ...] = ()
    scale: str = "1:100"
    after: str | None = None


@dataclass(slots=True)
class BinderOp(Base):
    verb: str = ""
    code: str = ""
    project: str = ""
    rev: str = ""
    title: str = ""
    pdfa: str = "2b"
    sign: bool = True


@dataclass(slots=True)
class CheckOp(Base):
    project: str = ""
    ruleset: list[str] = field(default_factory=list)
    fail_on: str = "ERROR"


@dataclass(slots=True)
class ReviewOp(Base):
    project: str = ""
    required: str = ""
    status: str = "HOLD"


@dataclass(slots=True)
class IssueOp(Base):
    project: str = ""
    rev: str = ""
    approver: str = ""
    stamp: bool = True


@dataclass(slots=True)
class UndoOp(Base):
    txid: str = ""


# ---------- validation ----------
COVER_MIN = {"M20": 30, "M25": 30, "M30": 40, "M35": 40, "M40": 45, "M45": 45, "M50": 50}
SLAB_MIN_T = {"1WAY": 100, "2WAY": 110}
COL_MIN_DIM = 230
SLAB_MAX_RATIO = {"1WAY": 26, "2WAY": 30}


def validate_slab(s: Slab) -> list[Diag]:
    d: list[Diag] = []
    if s.thick < SLAB_MIN_T[s.way]:
        d.append(Diag(Codes.THICK_LOW, Sev.WARN, s.line,
                      f"SLAB {s.mark} thick {s.thick} < {SLAB_MIN_T[s.way]} mm minimum for {s.way}"))
    ratio = max(s.span_a, s.span_b) / s.thick
    lim = SLAB_MAX_RATIO[s.way]
    if ratio > lim:
        d.append(Diag(Codes.SPAN_RATIO, Sev.ERROR, s.line,
                      f"SLAB {s.mark} span/thick {ratio:.1f} > {lim} (IS 456:23.2.1)"))
    if min(s.span_a, s.span_b) < 300:
        d.append(Diag(Codes.DIM_RANGE, Sev.ERROR, s.line, f"SLAB {s.mark} span < 300 mm"))
    return d


def validate_column(c: Column) -> list[Diag]:
    d: list[Diag] = []
    if c.b < COL_MIN_DIM or c.d < COL_MIN_DIM:
        d.append(Diag(Codes.DIM_RANGE, Sev.ERROR, c.line,
                      f"COLUMN {c.mark} least dim {min(c.b, c.d)} < {COL_MIN_DIM} mm"))
    if c.b > c.d:
        d.append(Diag(Codes.DIM_ORDER, Sev.WARN, c.line,
                      f"COLUMN {c.mark} {c.b}x{c.d} not written short-side first"))
    if c.level_to <= c.level_from:
        d.append(Diag(Codes.LEVEL_ORDER, Sev.ERROR, c.line,
                      f"COLUMN {c.mark} top {c.level_to} <= base {c.level_from}"))
    else:
        length = c.level_to - c.level_from
        if length > 12 * min(c.b, c.d):
            d.append(Diag(Codes.SLENDERNESS, Sev.WARN, c.line,
                          f"COLUMN {c.mark} slenderness {length / min(c.b, c.d):.1f} > 12"))
    return d


def validate_beam(bm: Beam) -> list[Diag]:
    d: list[Diag] = []
    if bm.b < 200 or bm.d < 300:
        d.append(Diag(Codes.DIM_RANGE, Sev.ERROR, bm.line, f"BEAM {bm.mark} below 200x300 mm"))
    if bm.b > bm.d:
        d.append(Diag(Codes.DIM_ORDER, Sev.ERROR, bm.line, f"BEAM {bm.mark} width > depth"))
    if bm.load_udl <= 0:
        d.append(Diag(Codes.DIM_RANGE, Sev.ERROR, bm.line, f"BEAM {bm.mark} needs UDL > 0"))
    return d


def validate_footing(f: Footing) -> list[Diag]:
    d: list[Diag] = []
    if f.sbc < 50 or f.sbc > 600:
        d.append(Diag(Codes.SBC, Sev.ERROR, f.line, f"FOOTING {f.mark} SBC {f.sbc} outside 50-600 kN/m2"))
    if f.depth <= 0:
        d.append(Diag(Codes.DEPTH_ORDER, Sev.ERROR, f.line, f"FOOTING {f.mark} depth must be > 0"))
    if f.l < f.w:
        d.append(Diag(Codes.DIM_ORDER, Sev.WARN, f.line, f"FOOTING {f.mark} {f.l}x{f.w} not written long-side first"))
    return d


def validate_refs(nodes: list[Base], index: dict[str, type]) -> list[Diag]:
    d: list[Diag] = []
    for n in nodes:
        refs: list[str] = []
        if isinstance(n, Beam):
            refs = n.support
        elif isinstance(n, Slab):
            refs = n.support
        elif isinstance(n, Footing):
            refs = [n.under]
        for r in refs:
            if r not in index:
                d.append(Diag(Codes.UNRESOLVED, Sev.ERROR, n.line, f"{n.mark} references unknown {r}"))
    return d