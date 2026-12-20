"""The mandatory runbook must stay present, complete and wired."""
import tools.runbook_gate as gate


def test_gate_passes_on_the_live_tree():
    assert gate.check() == []


def test_gate_flags_a_deleted_section(monkeypatch, tmp_path):
    trimmed = tmp_path / "STRUDS-RUNBOOK.md"
    trimmed.write_text("Runbook-Version: 1\nMANDATORY\n## 0. Preconditions\n", encoding="utf-8")
    monkeypatch.setattr(gate, "RUNBOOK", trimmed)
    problems = gate.check()
    assert any("## 4. Live run" in p for p in problems)
    assert any("## HARD RULES" in p for p in problems)
