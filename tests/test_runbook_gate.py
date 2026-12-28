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


def test_gate_flags_missing_member_guide_link(monkeypatch, tmp_path):
    copy = tmp_path / "AGENTS.md"
    copy.write_text(gate.AGENTS.read_text(encoding="utf-8").replace(
        "docs/RCC-MEMBER-REVISION.md", "missing.md"), encoding="utf-8")
    monkeypatch.setattr(gate, "AGENTS", copy)
    assert any("RCC-MEMBER-REVISION.md" in p for p in gate.check())


def test_rulebook_drift_and_duplicates(monkeypatch):
    original = gate._read
    path = gate.ROOT / "docs" / "RULEBOOK.md"
    current = original(path)
    for altered in ("", current + current, current.replace("4.0%", "6.0%")):
        monkeypatch.setattr(gate, "_read", lambda p: altered if p == path else original(p))
        assert any("RULEBOOK.md" in message for message in gate.check())
