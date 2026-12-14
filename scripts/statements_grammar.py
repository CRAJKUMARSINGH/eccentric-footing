#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Statement grammar + correction loop (starter).

One line = one intent = one atomic operation. Lines follow ``VERB TARGET
key=value …`` with optional ``--flags``. This is a compact, dependency-free seed
of the full grammar in ``src/struds/grammar/instruction.lark``; it parses the
element and directive verbs, validates a handful of IS 456 rules and repairs the
mechanically fixable ones before they are applied.

Correction loop::

    parse -> validate -> (fixable?) -> correct -> re-validate -> apply
                                  \\_______ max 3 passes _______/

A line that still fails after 3 passes is put on HOLD rather than changed.

Usage::

    python scripts/statements_grammar.py                      # demo
    echo "COLUMN C1 size=450x300 from=+0 to=+3.2" | python scripts/statements_grammar.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# repo-root path shim
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dataclasses import dataclass, field

ELEMENT_VERBS = {"COLUMN", "BEAM", "SLAB", "FOOTING"}
DIRECTIVE_VERBS = {"@GROUP", "@OPTIMISE", "@SHEET", "@BINDER", "@CHECK",
                   "@REVIEW", "@ISSUE", "@UNDO"}
VERBS = ELEMENT_VERBS | DIRECTIVE_VERBS
FLAGS = {"--dry-run", "--explain", "--diff"}


@dataclass
class Statement:
    verb: str
    target: str
    keys: dict[str, str] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    line_no: int = 0

    def text(self) -> str:
        parts = [self.verb]
        if self.target:
            parts.append(self.target)
        parts += [f"{k}={v}" for k, v in self.keys.items()]
        parts += self.flags
        return " ".join(parts)


@dataclass
class Diagnostic:
    code: str
    severity: str            # "ERROR" | "WARN"
    line_no: int
    message: str
    hint: str = ""

    def __str__(self) -> str:
        tail = f" — {self.hint}" if self.hint else ""
        return f"[{self.severity}] {self.code} (line {self.line_no}): {self.message}{tail}"


def _split_dims(value: str) -> list[int] | None:
    """'300x450' -> [300, 450]; '1400x1300x775' -> [1400, 1300, 775]."""
    try:
        return [int(p) for p in value.lower().split("x")]
    except ValueError:
        return None


def _level(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def parse(text: str) -> tuple[list[Statement], list[Diagnostic]]:
    """Parse statement text into :class:`Statement` objects plus parse errors."""
    statements: list[Statement] = []
    diagnostics: list[Diagnostic] = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        tokens = line.split()
        verb = tokens[0].upper()
        if verb not in VERBS:
            diagnostics.append(Diagnostic(
                "E_VERB_UNKNOWN", "ERROR", i, f"unknown verb '{tokens[0]}'",
                "start the line with COLUMN, BEAM, SLAB, FOOTING or a @directive"))
            continue
        target, keys, flags = "", {}, []
        for token in tokens[1:]:
            if token.startswith("--"):
                flags.append(token)
            elif "=" in token:
                key, value = token.split("=", 1)
                keys[key.lower()] = value
            elif not target:
                target = token.upper()
            else:
                diagnostics.append(Diagnostic(
                    "E_TOKEN", "ERROR", i, f"stray token '{token}'"))
        statements.append(Statement(verb, target, keys, flags, i))
    return statements, diagnostics


def validate(statements: list[Statement]) -> list[Diagnostic]:
    """Apply the IS 456 rule set; return diagnostics sorted by severity then line."""
    diagnostics: list[Diagnostic] = []
    seen: set[tuple[str, str]] = set()
    marks = {(s.verb, s.target) for s in statements if s.verb in ELEMENT_VERBS and s.target}

    for s in statements:
        key_mark = (s.verb, s.target)
        if s.verb in ELEMENT_VERBS and s.target:
            if key_mark in seen:
                diagnostics.append(Diagnostic(
                    "E_DUP_MARK", "ERROR", s.line_no,
                    f"duplicate {s.verb} mark '{s.target}'"))
            seen.add(key_mark)

        if s.verb == "COLUMN":
            dims = _split_dims(s.keys.get("size", ""))
            if dims and len(dims) == 2 and dims[0] > dims[1]:
                diagnostics.append(Diagnostic(
                    "E_DIM_ORDER", "ERROR", s.line_no,
                    f"column b>d in {s.keys['size']}",
                    "swap to b<=d (convention b<=d)"))
            lo, hi = _level(s.keys.get("from", "")), _level(s.keys.get("to", ""))
            if lo is not None and hi is not None and lo >= hi:
                diagnostics.append(Diagnostic(
                    "E_LEVEL_ORDER", "ERROR", s.line_no,
                    "column from >= to", "raise 'to' above 'from'"))
            if s.keys.get("grade", "").upper() == "M20":
                diagnostics.append(Diagnostic(
                    "W_GRADE_LOW", "WARN", s.line_no,
                    "column grade M20 below recommended M25"))

        if s.verb == "FOOTING":
            try:
                sbc = int(s.keys.get("sbc", "0"))
            except ValueError:
                sbc = 0
            if sbc > 500:
                diagnostics.append(Diagnostic(
                    "E_SBC", "ERROR", s.line_no,
                    f"SBC {sbc} kN/m² implausible", "check the bearing value"))
            if "under" in s.keys and ("COLUMN", s.keys["under"].upper()) not in marks:
                diagnostics.append(Diagnostic(
                    "E_UNRESOLVED", "ERROR", s.line_no,
                    f"footing 'under={s.keys['under']}' has no matching COLUMN"))

        if s.verb == "BEAM" and "support" in s.keys:
            for ref in s.keys["support"].split(","):
                if ("COLUMN", ref.strip().upper()) not in marks:
                    diagnostics.append(Diagnostic(
                        "E_UNRESOLVED", "ERROR", s.line_no,
                        f"beam support '{ref.strip()}' has no matching COLUMN"))

    diagnostics.sort(key=lambda d: (d.severity != "ERROR", d.line_no))
    return diagnostics


def _autofix(statement: Statement) -> Statement:
    """Apply the mechanically safe repairs (currently: column b>d swap)."""
    if statement.verb == "COLUMN":
        dims = _split_dims(statement.keys.get("size", ""))
        if dims and len(dims) == 2 and dims[0] > dims[1]:
            statement.keys["size"] = f"{dims[1]}x{dims[0]}"
    return statement


def correct(text: str, max_passes: int = 3) -> tuple[list[Statement], list[Diagnostic], str]:
    """Parse + validate, repairing fixable lines. Returns (statements, diagnostics, status).

    status is ``"OK"`` (no ERRORs), ``"FIXED"`` (ERRORs repaired) or ``"HOLD"``
    (ERRORs remain after ``max_passes``).
    """
    fixable = {"E_DIM_ORDER"}
    passes = 0
    statements, parse_diags = parse(text)
    diagnostics = parse_diags + validate(statements)
    while True:
        errors = [d for d in diagnostics if d.severity == "ERROR"]
        if not errors:
            return statements, diagnostics, "OK" if passes == 0 else "FIXED"
        repairable = [d for d in errors if d.code in fixable]
        if not repairable or passes >= max_passes:
            return statements, diagnostics, "HOLD"
        by_line = {s.line_no: s for s in statements}
        for diag in repairable:
            if diag.line_no in by_line:
                _autofix(by_line[diag.line_no])
        text = "\n".join(s.text() for s in statements)
        statements, parse_diags = parse(text)
        diagnostics = parse_diags + validate(statements)
        passes += 1


def apply(text: str) -> tuple[list[Statement], list[Diagnostic], str]:
    """Public entry point — run the correction loop and return the final state."""
    return correct(text)


if __name__ == "__main__":  # pragma: no cover - manual demo
    sample = sys.stdin.read() if not sys.stdin.isatty() else (
        "COLUMN C1 size=450x300 grade=M25 steel=Fe415 from=+0.000 to=+3.200 grid=A1\n"
        "FOOTING F1 size=1400x1300x775 grade=M25 steel=Fe415 under=C1 sbc=250 depth=+0.750\n"
    )
    stmts, diags, status = apply(sample)
    for d in diags:
        print(d)
    print(f"{status}: {len(stmts)} statement(s)")
