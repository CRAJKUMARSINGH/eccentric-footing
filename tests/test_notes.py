"""docs/notes hygiene: every release note is linked under its own section."""
from pathlib import Path

from tools.changelog import sections as changelog_sections

NOTES_DIR = Path(__file__).resolve().parent.parent / "docs" / "notes"
CHANGELOG = NOTES_DIR.parent.parent / "CHANGELOG.md"


def test_every_notes_file_is_linked_from_its_own_section():
    notes = [p for p in NOTES_DIR.glob("*.md") if p.name != "README.md"]
    if not notes:
        return
    text = CHANGELOG.read_text(encoding="utf-8")
    bodies = changelog_sections(text)
    missing = [p.name for p in notes
               if f"docs/notes/{p.name}" not in bodies.get(p.stem, "")]
    assert not missing, f"notes not linked under their release: {missing}"


def test_a_link_under_the_wrong_release_is_reported():
    body = "## [Unreleased]\n## [1.0.0] - 2026-01-01\n[docs/notes/0.9.0.md](x)\n"
    bodies = changelog_sections(body)
    assert "docs/notes/0.9.0.md" not in bodies.get("0.9.0", "")
