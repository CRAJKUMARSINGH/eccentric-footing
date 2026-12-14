"""Clause prose stays specific enough to quote. Drift is tested in test_docs.py."""
import pytest

from struds.explain import clauses


def test_continuous_span_depth_is_26_not_32():
    assert "26 for continuous" in clauses.text("23.2.1")
    assert "32" not in clauses.text("23.2.1")


def test_unknown_clause_is_visible_in_the_text():
    assert "not indexed" in clauses.text("99.9.9")


@pytest.mark.parametrize("clause", sorted(clauses.CLAUSES))
def test_text_is_not_empty(clause):
    assert clauses.text(clause).strip()


def test_slender_ceiling_and_span_depth_do_not_disagree():
    from struds.components import is456
    ok, basic = is456.span_depth_ok(5000, 400, "continuous")
    assert basic == 26
