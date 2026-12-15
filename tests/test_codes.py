"""Catalogue invariants: ids are unique and well-formed, and every code that
carries a note has a formatter to render it."""
import pytest

from struds import codes, messages


def test_ids_are_unique():
    ids = [c.id for c in codes.ALL]
    assert len(ids) == len(set(ids))


def test_every_code_is_in_by_id():
    assert set(codes.BY_ID) == {c.id for c in codes.ALL}


def test_every_note_entry_has_a_formatter():
    missing = [c.id for c in codes.ALL if c.note and c.id not in messages.FORMATTERS]
    assert not missing, f"note codes without a formatter: {missing}"


def test_sev_is_ordered():
    assert codes.Sev.NOTE < codes.Sev.INFO < codes.Sev.WARN < codes.Sev.ERROR


def test_code_rejects_a_bad_id():
    with pytest.raises(ValueError, match="bad code"):
        codes.Code("X999", codes.Sev.WARN, "1.0", "bad")


def test_code_rejects_an_empty_clause():
    with pytest.raises(ValueError, match="no clause"):
        codes.Code("E999", codes.Sev.WARN, "", "bad")
