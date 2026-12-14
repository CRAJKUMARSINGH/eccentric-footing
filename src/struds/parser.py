"""STRUDS instruction parser — Lark → AST."""
from __future__ import annotations

from pathlib import Path

from lark import Lark, UnexpectedInput

GRAMMAR = (Path(__file__).parent / "grammar" / "instruction.lark").read_text(encoding="utf-8")

_parser = Lark(GRAMMAR, parser="earley", ambiguity="resolve", propagate_positions=True)


def parse(text: str):
    """Parse instruction text. Raises lark.UnexpectedInput on bad input."""
    return _parser.parse(text)


def parse_file(path: str | Path):
    return parse(Path(path).read_text(encoding="utf-8"))


def parse_safe(text: str) -> tuple:
    """Returns (tree, None) or (None, error_message)."""
    try:
        return parse(text), None
    except UnexpectedInput as e:
        return None, str(e)
