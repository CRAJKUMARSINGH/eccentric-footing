from pathlib import Path

import pytest

from tools import changelog

NOTES_DIR = Path(__file__).resolve().parent.parent / "docs" / "notes"


@pytest.fixture(scope="module")
def text():
    return changelog.CHANGELOG.read_text(encoding="utf-8")


GOOD = """
## [Unreleased]

### Added

- `thing` does a thing.

## [1.0.0] - 2026-01-01

### Added

- `first` thing.
"""


def test_parses_headings(text):
    assert changelog.parse(text)


def test_good_file_has_no_problems(tmp_path, monkeypatch):
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "1.0.0.md").write_text("# struds 1.0.0\n", encoding="utf-8")
    monkeypatch.setattr(changelog, "NOTES", notes)
    assert changelog.checks(GOOD, changelog.parse(GOOD), "thing") == []


def test_the_real_file_has_no_problems(text):
    assert changelog.checks(text, changelog.parse(text), None) == []


@pytest.mark.parametrize("body,needle", [
    ("## [1.0.0] - 2026-01-01\n", "one [Unreleased]"),
    ("## [Unreleased] - 2026-01-01\n", "has a date"),
    ("## [Unreleased]\n## [1.0.0]\n", "undated releases"),
    ("## [Unreleased]\n## [1.0.0] - 2026-01-01\n## [1.0.0] - 2026-01-01\n", "duplicate"),
    ("## [Unreleased]\n## [1.0.0] - 2026-01-01\n## [0.9.0] - 2026-01-02\n", "do not descend"),
    ("## [Unreleased]\n## [1.0.0] - 2099-01-01\n", "future"),
    ("## [Unreleased]\n## [one] - 2026-01-01\n", "non-semver"),
    ("- stray\n## [Unreleased]\n", "before the first heading"),
])
def test_problems_are_reported(body, needle):
    found = " ".join(changelog.checks(body, changelog.parse(body), None))
    assert needle in found


def test_missing_notes_are_reported():
    body = "## [Unreleased]\n## [0.0.1] - 2026-01-01\n"
    found = " ".join(changelog.checks(body, changelog.parse(body), None))
    assert "no notes" in found


def test_stale_entry_is_reported():
    body = GOOD
    assert "predate" in " ".join(changelog.checks(body, changelog.parse(body), "other"))


def test_git_off_skips_the_log():
    assert changelog.check(git=False) == []


def test_notes_body_accepts_a_valid_file(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("# struds 1.1.2\n\nbody\n")
    assert changelog.notes_body(p, "1.1.2").startswith("# struds")


def test_notes_body_rejects_a_missing_file(tmp_path):
    with pytest.raises(changelog.NotesError, match="does not exist"):
        changelog.notes_body(tmp_path / "nope.md", "1.1.2")


def test_notes_body_rejects_an_empty_file(tmp_path):
    p = tmp_path / "n.md"
    p.write_text(" \n\n")
    with pytest.raises(changelog.NotesError, match="is empty"):
        changelog.notes_body(p, "1.1.2")


def test_notes_body_rejects_no_h1(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("struds 1.1.2\n")
    with pytest.raises(changelog.NotesError, match="H1"):
        changelog.notes_body(p, "1.1.2")


def test_notes_body_rejects_the_wrong_version(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("# struds 1.1.1\n")
    with pytest.raises(changelog.NotesError, match="must be"):
        changelog.notes_body(p, "1.1.2")


def test_notes_body_rejects_a_prefix_version(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("# struds 1.1.10\n")
    with pytest.raises(changelog.NotesError, match="must be"):
        changelog.notes_body(p, "1.1.1")


def test_sections_splits_by_version():
    body = "## [Unreleased]\n- a\n## [1.0.0] - 2026-01-01\n- b\n"
    got = changelog.sections(body)
    assert got["Unreleased"].strip() == "- a"
    assert got["1.0.0"].strip() == "- b"


def test_untagged_release_is_reported():
    body = "## [Unreleased]\n## [1.0.0] - 2026-01-01\n"
    found = " ".join(changelog.checks(body, changelog.parse(body), None, None, []))
    assert "no tag for: 1.0.0" in found


def test_tagged_release_passes():
    body = "## [Unreleased]\n## [1.0.0] - 2026-01-01\n"
    found = changelog.checks(body, changelog.parse(body), None, None, ["v1.0.0"])
    assert not [p for p in found if "tag" in p]


def test_the_released_version_is_exempt_from_the_tag_check():
    body = "## [Unreleased]\n## [1.0.0] - 2026-01-01\n"
    found = changelog.checks(body, changelog.parse(body), None, "1.0.0", [])
    assert not [p for p in found if "tag" in p]


def test_version_scopes_the_notes_check():
    body = "## [Unreleased]\n## [1.0.0] - 2026-01-01\n## [0.9.0] - 2026-01-02\n"
    found = " ".join(changelog.checks(body, changelog.parse(body), None, "1.0.0", None))
    assert "0.9.0" not in found


def test_version_with_no_heading_is_reported():
    body = "## [Unreleased]\n"
    found = changelog.checks(body, changelog.parse(body), None, "1.0.0", None)
    assert "no heading for 1.0.0" in found


def test_duplicates_are_not_reported_when_scoped():
    body = ("## [Unreleased]\n## [1.0.0] - 2026-01-01\n## [1.0.0] - 2026-01-01\n")
    found = changelog.checks(body, changelog.parse(body), None, "1.0.0", None)
    assert not [p for p in found if "duplicate" in p]
