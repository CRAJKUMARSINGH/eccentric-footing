"""Patch 012b — the API gate compares types, not spellings."""
from __future__ import annotations

from tools import gate_api as g


def _cls(type_):
    return {"X": {"kind": "class", "members": [],
                  "fields": {"f": {"type": type_, "default": "optional"}}}}


def test_optional_respelled_as_union_is_not_a_change():
    assert g.classify(_cls("_Optional[float]"), _cls("float | None")) == ([], [])


def test_private_import_alias_is_not_a_change():
    assert g.classify(_cls("_Sequence[str]"), _cls("Sequence[str]")) == ([], [])


def test_a_real_type_change_is_still_breaking():
    add, brk = g.classify(_cls("float | None"), _cls("int | None"))
    assert add == [] and len(brk) == 1


def test_dropping_optionality_is_still_breaking():
    add, brk = g.classify(_cls("_Optional[float]"), _cls("float"))
    assert add == [] and len(brk) == 1
