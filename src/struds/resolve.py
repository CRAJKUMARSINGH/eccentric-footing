#!/usr/bin/env python3
"""Post-parse resolution of cross-references.

The grammar lets a footing name its column. Only once the whole tree exists can
that name become a section, so resolution runs after ``transform`` and before
``validate_all``. Unresolved references stay ``None`` and come back as findings —
never a default, so a missing column cannot silently become a 230 mm one.
"""
from __future__ import annotations

from struds import codes
from struds.checks import Finding
from struds.ir import Base, Column, Footing


def resolve_footings(nodes: list[Base]) -> list[Finding]:
    """Fill ``col_b``/``col_d``/``pu`` on every footing from its column."""
    by_mark = {n.mark: n for n in nodes if isinstance(n, Column)}
    out: list[Finding] = []
    for f in (n for n in nodes if isinstance(n, Footing)):
        col = by_mark.get(f.under)
        if col is None:
            out.append(Finding.from_code(
                codes.R101, f.mark, f.line,
                f"footing under {f.under} has no column",
                fix="add the column or fix the reference"))
            continue
        f.col_b, f.col_d = col.b, col.d
        pu = getattr(col, "pu", None)
        if pu:
            f.pu = float(pu)
        else:
            out.append(Finding.from_code(
                codes.R102, f.mark, f.line,
                f"column {col.mark} carries no axial load",
                fix="record Pu on the column"))
    return out


def resolve(nodes: list[Base]) -> list[Finding]:
    """Run every resolution pass. Findings are advisory except R101."""
    return resolve_footings(nodes)
