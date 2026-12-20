"""LIST step — coverage table and inference."""
import json

import pytest

import staad_due_elements as due


def test_strudwin_covered_kinds_are_not_due():
    result = due.build(["column", "beam", "lintel"], "r1", "test")
    assert [r["kind"] for r in result["due"]] == ["lintel"]
    assert set(result["covered_by_strudwin"]) == {"column", "beam"}


def test_every_staad_kind_has_a_module_in_the_tree():
    result = due.build(list(due.COVERAGE), "r1", "test")
    assert result["blocked"] == []


def test_infer_kinds_reads_free_text():
    assert "sunshade" in due.infer_kinds("Provide 750 chhajja over windows")
    assert "plinth_beam" in due.infer_kinds("PB1 tie beam at plinth")
    assert due.infer_kinds("nothing here") == []


def test_build_cli_writes_both_artefacts(tmp_path):
    assert due.main(["build", "-o", str(tmp_path), "--register", "nope.json"]) == 0
    assert (tmp_path / "staad_due_elements.json").exists()
    assert json.loads((tmp_path / "staad_due_elements.json").read_text())["due"] == []
