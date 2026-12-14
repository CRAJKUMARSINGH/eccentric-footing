"""The clause document is generated; these tests keep it true."""
from __future__ import annotations

from pathlib import Path

from struds.explain import clauses
from tools import gen_clauses

DOC = Path(__file__).resolve().parent.parent / "docs" / "clauses.md"


def test_document_is_current():
    assert DOC.exists(), "docs/clauses.md missing — run python -m tools.gen_clauses"
    assert DOC.read_text(encoding="utf-8") == gen_clauses.render()


def test_every_cited_clause_is_indexed():
    missing = [c for c in gen_clauses.discover() if c not in clauses.CLAUSES]
    assert not missing, f"cited but not indexed: {sorted(missing)}"


def test_no_indexed_clause_is_orphaned():
    cited = set(gen_clauses.discover())
    orphans = set(clauses.CLAUSES) - cited - clauses.AHEAD_OF_RULES
    assert not orphans, f"indexed but no rule cites them: {sorted(orphans)}"


def test_unknown_clause_is_visible_in_the_text():
    assert "not indexed" in clauses.text("99.9.9")


def test_discovery_finds_the_known_rule_sites():
    found = gen_clauses.discover()
    assert ("F101", "is456") in found["31.6.3"]
    assert ("F104", "is456") in found["34.1"]


def test_check_mode_passes_on_the_committed_file():
    assert gen_clauses.main(["--check"]) == 0


def test_check_mode_fails_on_a_stale_file(tmp_path, monkeypatch):
    doc = tmp_path / "clauses.md"
    doc.write_text("stale\n", encoding="utf-8")
    monkeypatch.setattr(gen_clauses, "DOC", doc)
    assert gen_clauses.main(["--check"]) == 1


def test_hook_mode_rewrites_a_stale_file(tmp_path, monkeypatch):
    doc = tmp_path / "clauses.md"
    doc.write_text("stale\n", encoding="utf-8")
    monkeypatch.setattr(gen_clauses, "DOC", doc)
    monkeypatch.setattr(gen_clauses, "ROOT", tmp_path)
    monkeypatch.setattr(gen_clauses.subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 0, "stderr": ""})())
    assert gen_clauses.main(["--hook"]) == 0
    assert doc.read_text(encoding="utf-8") == gen_clauses.render()
