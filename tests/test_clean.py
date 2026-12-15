import pytest

from tools import clean


@pytest.fixture
def tree(tmp_path):
    for name in ("dist", "build", ".pytest_cache"):
        (tmp_path / name).mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "x.egg-info").mkdir()
    return tmp_path


def test_finds_build_output(tree):
    names = {p.name for p in clean.victims(tree)}
    assert names == {"dist", "build", ".pytest_cache", "x.egg-info"}


def test_skips_absent_paths(tree):
    assert not [p for p in clean.victims(tree) if not p.exists()]


def test_leaves_the_venv(tree):
    (tree / ".venv").mkdir()
    assert ".venv" not in {p.name for p in clean.victims(tree)}


def test_removes_directories(tree):
    clean.remove(clean.victims(tree))
    assert not (tree / "dist").exists()
    assert not (tree / "src" / "x.egg-info").exists()


def test_dry_run_keeps_everything(tree):
    clean.remove(clean.victims(tree), dry_run=True)
    assert (tree / "dist").exists()


def test_reports_relative_paths(tree, capsys):
    clean.remove([tree / "dist"], dry_run=True)
    assert capsys.readouterr().out.strip().endswith("dist")


def test_nothing_to_do(tree, monkeypatch, capsys):
    for p in clean.victims(tree):
        clean.remove([p])
    monkeypatch.setattr(clean, "ROOT", tree)
    assert clean.main([]) == 0
    assert "nothing to remove" in capsys.readouterr().out


def test_dry_run_flag(tree, monkeypatch, capsys):
    monkeypatch.setattr(clean, "ROOT", tree)
    clean.main(["--dry-run"])
    out = capsys.readouterr().out
    assert "would remove" in out
    assert (tree / "dist").exists()


def test_finds_bytecode(tree):
    (tree / "src" / "__pycache__").mkdir()
    assert "__pycache__" in {p.name for p in clean.victims(tree)}


def test_venv_is_opt_in(tree):
    (tree / ".venv").mkdir()
    assert ".venv" not in {p.name for p in clean.victims(tree)}
    assert ".venv" in {p.name for p in clean.victims(tree, venv=True)}


def test_venv_flag_reaches_victims(tree, monkeypatch, capsys):
    (tree / ".venv").mkdir()
    monkeypatch.setattr(clean, "ROOT", tree)
    clean.main(["--dry-run", "--venv"])
    out = capsys.readouterr().out
    assert ".venv" in out
    assert (tree / ".venv").exists()
