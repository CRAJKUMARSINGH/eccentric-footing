from dataclasses import dataclass, field
from typing import Any, Callable

@dataclass
class Row:
    kind: str            # in | calc | chk | note | blank
    ref: str = ""
    item: str = ""
    val: Any = ""
    unit: str = ""
    how: str = ""
    limit: Any = None
    direction: str = "max"   # max: value must be <= limit; min: value must be >= limit
    fmt: str = "0.000"

@dataclass
class Section:
    title: str
    tone: str
    rows: list = field(default_factory=list)
    note: str = ""

@dataclass
class SheetSpec:
    key: str
    title: str
    subtitle: str
    headline: str
    sections: list
    guide: dict
    choices: dict = field(default_factory=dict)   # cellref -> [options]
    sketch: dict | None = None                    # refs for plan/section
    tables: list = field(default_factory=list)    # (title, header, rows)
    tab: str = "1F3864"
    is_data: bool = False

def IN(ref, item, val, unit="", how="", fmt="General"):
    return Row("in", ref, item, val, unit, how, fmt=fmt)

def CALC(ref, item, expr, unit="", how="", fmt="0.000"):
    return Row("calc", ref, item, expr, unit, how, fmt=fmt)

def CHK(ref, item, expr, unit, how, limit, direction="max", fmt="0.000"):
    return Row("chk", ref, item, expr, unit, how, limit, direction, fmt)

def NOTE(text):
    return Row("note", item=text)

def BLANK():
    return Row("blank")

def S(title, tone, rows, note=""):
    return Section(title, tone, rows, note)
