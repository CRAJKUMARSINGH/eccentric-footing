import pytest

from struds import codes
from tools import gen_codes


def test_render_lists_every_code():
    body = gen_codes.render()
    for c in codes.ALL:
        assert f"| {c.id} |" in body


def test_render_includes_the_severity():
    body = gen_codes.render()
    for c in codes.ALL:
        assert f"| {c.id} | {c.sev.name} |" in body


def test_render_includes_the_clause():
    body = gen_codes.render()
    for c in codes.ALL:
        assert f"| {c.id} | {c.sev.name} | {c.clause} |" in body


def test_render_is_deterministic():
    assert gen_codes.render() == gen_codes.render()


def test_render_names_the_formatter_for_a_note_code():
    body = gen_codes.render()
    for c in codes.ALL:
        if c.note:
            assert "## Notes" in body


def test_render_has_no_notes_section_without_a_note_code(monkeypatch):
    monkeypatch.setattr(codes, "ALL", tuple(c for c in codes.ALL if not c.note))
    assert "## Notes" not in gen_codes.render()


def test_a_bare_run_does_not_write(monkeypatch, tmp_path):
    out = tmp_path / "codes.md"
    monkeypatch.setattr(gen_codes, "OUT", out)
    gen_codes.main([])
    assert not out.exists()


def test_check_is_exit_one_when_stale(monkeypatch, tmp_path, capsys):
    out = tmp_path / "codes.md"
    out.write_text("stale\n", encoding="utf-8")
    monkeypatch.setattr(gen_codes, "OUT", out)
    assert gen_codes.main(["--check"]) == 1
    assert "make codes" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "stale\n"


def test_check_is_exit_zero_when_current(monkeypatch, tmp_path):
    out = tmp_path / "codes.md"
    monkeypatch.setattr(gen_codes, "OUT", out)
    gen_codes.main(["--write"])
    assert gen_codes.main(["--check"]) == 0


def test_write_rewrites_the_file(monkeypatch, tmp_path):
    out = tmp_path / "codes.md"
    out.write_text("stale\n", encoding="utf-8")
    monkeypatch.setattr(gen_codes, "OUT", out)
    assert gen_codes.main(["--write"]) == 0
    assert out.read_text(encoding="utf-8") == gen_codes.render()


def test_write_twice_is_stable(monkeypatch, tmp_path):
    out = tmp_path / "codes.md"
    monkeypatch.setattr(gen_codes, "OUT", out)
    gen_codes.main(["--write"])
    first = out.read_text(encoding="utf-8")
    gen_codes.main(["--write"])
    assert out.read_text(encoding="utf-8") == first


def test_hook_stages_the_file(monkeypatch, tmp_path):
    out = tmp_path / "codes.md"
    monkeypatch.setattr(gen_codes, "OUT", out)
    staged = []
    monkeypatch.setattr(gen_codes.subprocess, "run",
                        lambda cmd, **kw: staged.extend(cmd))
    assert gen_codes.main(["--hook"]) == 0
    assert str(out) in staged


def test_the_modes_are_mutually_exclusive(tmp_path):
    with pytest.raises(SystemExit):
        gen_codes.main(["--check", "--write"])
