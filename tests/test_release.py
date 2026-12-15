import types

import pytest

from tools import release


def test_bump_patch():
    assert release.bump("1.1.0", "patch") == "1.1.1"


def test_bump_minor():
    assert release.bump("1.1.0", "minor") == "1.2.0"


def test_bump_major():
    assert release.bump("1.1.0", "major") == "2.0.0"


def test_added_entry_infers_minor():
    assert release.infer_kind("- Added --only") == "minor"


def test_fixed_only_infers_patch():
    assert release.infer_kind("- Fixed the sort") == "patch"


def test_empty_unreleased_is_refused():
    with pytest.raises(release.ReleaseError, match="empty"):
        release.pending_section("## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n")


def test_missing_unreleased_heading_is_refused():
    with pytest.raises(release.ReleaseError, match="no '## \\[Unreleased\\]'"):
        release.pending_section("## [1.0.0] - 2026-01-01\n\n- x\n")


def test_rewrite_moves_the_body_and_keeps_an_empty_unreleased():
    text = "## [Unreleased]\n\n- Added x\n\n## [1.0.0] - 2026-01-01\n\n- old\n"
    out = release.rewrite_changelog(text, "1.1.0", "2026-12-13")
    assert out.startswith("## [Unreleased]\n\n## [1.1.0] - 2026-12-13")
    assert "- Added x" in out.split("## [1.0.0]")[0]
    assert "- old" in out


def test_non_semver_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "current_version", lambda: "1.0.0")
    with pytest.raises(release.ReleaseError, match="not a semver"):
        release.guards("1.1")


def test_same_version_is_refused(monkeypatch):
    monkeypatch.setattr(release, "current_version", lambda: "1.1.0")
    with pytest.raises(release.ReleaseError, match="already at"):
        release.guards("1.1.0")


def test_guard_changelog_reports_every_problem(monkeypatch):
    monkeypatch.setattr(release.changelog, "check", lambda: ["one", "two"])
    with pytest.raises(release.ReleaseError, match="one; two"):
        release.guard_changelog()


def test_guard_changelog_passes_on_a_clean_file(monkeypatch):
    monkeypatch.setattr(release.changelog, "check", lambda: [])
    release.guard_changelog()


def test_guard_changelog_is_checked_on_dry_run(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "CHANGELOG", tmp_path / "CHANGELOG.md")
    (tmp_path / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n- Added x\n", encoding="utf-8")
    monkeypatch.setattr(release, "INIT", tmp_path / "__init__.py")
    (tmp_path / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    notes = tmp_path / "n.md"
    notes.write_text("# struds 1.1.0\n", encoding="utf-8")
    monkeypatch.setattr(release, "git",
                        lambda *a, **k: types.SimpleNamespace(stdout="", returncode=0))
    monkeypatch.setattr(release.changelog, "check",
                        lambda: pytest.fail("should run"))
    with pytest.raises(pytest.fail.Exception):
        release.main(["1.1.0", "--notes", str(notes), "--dry-run", "--no-ci"])


def test_notes_error_reaches_main(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(release, "CHANGELOG", tmp_path / "CHANGELOG.md")
    (tmp_path / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n- Added x\n", encoding="utf-8")
    monkeypatch.setattr(release, "INIT", tmp_path / "__init__.py")
    (tmp_path / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    assert release.main(["1.1.0", "--notes", str(tmp_path / "nope.md"),
                         "--dry-run", "--no-ci"]) == 1
    assert "does not exist" in capsys.readouterr().err


def test_dry_run_names_the_notes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(release, "CHANGELOG", tmp_path / "CHANGELOG.md")
    (tmp_path / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n- Added x\n", encoding="utf-8")
    monkeypatch.setattr(release, "INIT", tmp_path / "__init__.py")
    (tmp_path / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    notes = tmp_path / "n.md"
    notes.write_text("# struds 1.1.0\n", encoding="utf-8")
    monkeypatch.setattr(release, "git",
                        lambda *a, **k: types.SimpleNamespace(stdout="", returncode=0))
    monkeypatch.setattr(release.changelog, "check", lambda: [])
    assert release.main(["1.1.0", "--notes", str(notes), "--dry-run", "--no-ci"]) == 0
    assert "n.md" in capsys.readouterr().out


def test_dry_run_tags_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "CHANGELOG", tmp_path / "CHANGELOG.md")
    (tmp_path / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n- Added x\n", encoding="utf-8")
    monkeypatch.setattr(release, "INIT", tmp_path / "__init__.py")
    (tmp_path / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    notes = tmp_path / "n.md"
    notes.write_text("# struds 1.1.0\n", encoding="utf-8")
    calls = []
    monkeypatch.setattr(release, "git",
                        lambda *a, **k: calls.append(a) or types.SimpleNamespace(
                            stdout="", returncode=0))
    monkeypatch.setattr(release.changelog, "check", lambda: [])
    release.main(["1.1.0", "--notes", str(notes), "--dry-run", "--no-ci"])
    assert not [c for c in calls if "tag" in c and "-a" in c]


def test_tag_uses_the_notes_file(monkeypatch):
    calls = []
    monkeypatch.setattr(release, "git",
                        lambda *a, **k: calls.append(a))
    release.tag("1.1.2", "docs/notes/1.1.2.md")
    assert calls == [("tag", "-a", "v1.1.2", "-F", "docs/notes/1.1.2.md")]


def test_tag_is_annotated(monkeypatch):
    calls = []
    monkeypatch.setattr(release, "git",
                        lambda *a, **k: calls.append(a))
    release.tag("1.1.2", "n.md")
    assert "-a" in calls[0]


def test_guard_ci_skips_without_gh(monkeypatch, capsys):
    monkeypatch.setattr(release.shutil, "which", lambda name: None)
    release.guard_ci()
    assert "skipping CI check" in capsys.readouterr().err


def test_guard_ci_rejects_a_red_run(monkeypatch):
    monkeypatch.setattr(release.shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(release.subprocess, "run",
                        lambda cmd, **k: types.SimpleNamespace(
                            returncode=0,
                            stdout='[{"status":"completed","conclusion":"failure","headSha":"abcdef12"}]'))
    with pytest.raises(release.ReleaseError, match="failure on abcdef12"):
        release.guard_ci()


def test_guard_ci_rejects_a_running_job(monkeypatch):
    monkeypatch.setattr(release.shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(release.subprocess, "run",
                        lambda cmd, **k: types.SimpleNamespace(
                            returncode=0,
                            stdout='[{"status":"in_progress","conclusion":null,"headSha":"abcdef12"}]'))
    with pytest.raises(release.ReleaseError, match="still in_progress"):
        release.guard_ci()


def test_guard_ci_rejects_an_empty_list(monkeypatch):
    monkeypatch.setattr(release.shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(release.subprocess, "run",
                        lambda cmd, **k: types.SimpleNamespace(returncode=0, stdout="[]"))
    with pytest.raises(release.ReleaseError, match="no CI run"):
        release.guard_ci()


def test_guard_ci_rejects_a_failed_query(monkeypatch):
    monkeypatch.setattr(release.shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(release.subprocess, "run",
                        lambda cmd, **k: types.SimpleNamespace(returncode=1, stdout=""))
    with pytest.raises(release.ReleaseError, match="check CI by hand"):
        release.guard_ci()


def _dry_run_tree(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "CHANGELOG", tmp_path / "CHANGELOG.md")
    (tmp_path / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n- Added x\n", encoding="utf-8")
    monkeypatch.setattr(release, "INIT", tmp_path / "__init__.py")
    (tmp_path / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    notes = tmp_path / "n.md"
    notes.write_text("# struds 1.1.0\n", encoding="utf-8")
    monkeypatch.setattr(release, "git",
                        lambda *a, **k: types.SimpleNamespace(stdout="", returncode=0))
    monkeypatch.setattr(release.changelog, "check", lambda: [])
    return notes


def test_no_ci_skips_the_guard(tmp_path, monkeypatch):
    notes = _dry_run_tree(tmp_path, monkeypatch)
    monkeypatch.setattr(release, "guard_ci",
                        lambda: pytest.fail("should not run"))
    assert release.main(["1.1.0", "--notes", str(notes), "--dry-run", "--no-ci"]) == 0


def test_ci_runs_by_default(tmp_path, monkeypatch):
    notes = _dry_run_tree(tmp_path, monkeypatch)
    called = []
    monkeypatch.setattr(release, "guard_ci", lambda: called.append(1))
    release.main(["1.1.0", "--notes", str(notes), "--dry-run"])
    assert called
