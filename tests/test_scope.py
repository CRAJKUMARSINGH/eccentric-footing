import pytest

from tools import _scope


def test_absolute_paths_are_taken_as_given(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("x", encoding="utf-8")
    assert _scope.resolve([str(p)]) == [p.resolve()]


def test_a_directory_expands_to_markdown_only(tmp_path):
    (tmp_path / "a.md").write_text("x", encoding="utf-8")
    (tmp_path / "b.txt").write_text("x", encoding="utf-8")
    assert [p.name for p in _scope.resolve([str(tmp_path)])] == ["a.md"]


def test_missing_path_is_an_error(tmp_path):
    with pytest.raises(_scope.ScopeError, match="does not exist"):
        _scope.resolve([str(tmp_path / "nope")])


def test_default_scope_is_the_documented_paths():
    assert _scope.DEFAULT == ("docs", "readme.md")


def test_default_scope_resolves_under_the_repo():
    for path in _scope.resolve([]):
        assert _scope.ROOT in path.parents


def test_notes_are_frozen_and_docs_are_not():
    live, frozen, _ = _scope.split([_scope.ROOT / "docs" / "STYLE.md",
                                    _scope.ROOT / "docs" / "notes" / "README.md"])
    assert [p.name for p in live] == ["STYLE.md"]
    assert [p.name for p in frozen] == ["README.md"]


def test_the_changelog_is_not_frozen():
    assert not _scope.frozen(_scope.ROOT / "CHANGELOG.md")


def test_split_preserves_order(tmp_path):
    a = tmp_path / "a.md"
    b = _scope.ROOT / "docs" / "notes" / "README.md"
    c = _scope.ROOT / "docs" / "clauses.md"
    live, frozen, made = _scope.split([c, b, a])
    assert made == [c] and frozen == [b] and live == [a]


def test_an_empty_frozen_list_is_fine(tmp_path):
    p = tmp_path / "a.md"
    live, frozen, made = _scope.split([p])
    assert live == [p] and frozen == [] and made == []


def test_generated_files_are_recognised():
    assert _scope.generated(_scope.ROOT / "docs" / "clauses.md")


def test_a_note_is_not_generated():
    assert not _scope.generated(_scope.ROOT / "docs" / "notes" / "README.md")


def test_generated_wins_over_frozen():
    live, frozen, made = _scope.split([_scope.ROOT / "docs" / "clauses.md"])
    assert made and not frozen and not live


def test_generated_files_resolve_under_the_repo():
    for name in _scope.GENERATED:
        assert _scope.ROOT in (_scope.ROOT / name).parents
