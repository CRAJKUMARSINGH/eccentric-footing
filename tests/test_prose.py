import pytest

from tools import _scope, prose


def run(tmp_path, body, name="p.md"):
    p = tmp_path / name
    p.write_bytes(body.encode("utf-8"))
    return prose.check(p)


def names(tmp_path, body):
    return [n for _, n, _, _ in run(tmp_path, body)]


@pytest.mark.parametrize("body,rule", [
    ("A\tB\n", "tab"),
    ("The \u201ckern\u201d edge\n", "smart-quote"),
    ("Trailing  \n", "trailing-space"),
    ("Use a, , b\n", "comma-gap"),
    ("e.g. , x\n", "comma-space"),
    ("e.g.,, x\n", "comma-double"),
    ("a -- b\n", "bare-dash"),
])
def test_line_rules(tmp_path, body, rule):
    assert rule in names(tmp_path, body)


def test_a_flag_is_not_a_dash(tmp_path):
    assert "bare-dash" not in names(tmp_path, "pass --over 500\n")


def test_mixed_ending_is_a_body_finding(tmp_path):
    out = run(tmp_path, "a\r\nb\n")
    assert (0, "mixed-ending", "mixed line endings", False) in out


def test_unterminated_file_is_a_body_finding(tmp_path):
    assert any(n == "no-final-newline" for _, n, _, _ in run(tmp_path, "a"))


def test_main_returns_one_on_findings(tmp_path, capsys):
    p = tmp_path / "a.md"
    p.write_bytes(b"bad\t\n")
    assert prose.main([str(p)]) == 1
    assert "tab" in capsys.readouterr().out


def test_main_returns_zero_on_clean(tmp_path):
    p = tmp_path / "a.md"
    p.write_bytes(b"Clean.\n")
    assert prose.main([str(p)]) == 0


def test_scope_error_is_exit_two(tmp_path):
    assert prose.main([str(tmp_path / "nope")]) == 2


def test_check_flag_is_accepted(tmp_path):
    p = tmp_path / "a.md"
    p.write_bytes(b"Clean.\n")
    assert prose.main([str(p), "--check"]) == 0


def test_a_review_finding_is_marked(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"a -- b\n")
    assert prose.main([str(p)]) == 1
    out = capsys.readouterr().out
    assert "[review]" in out
    assert "1 for review" in out


def test_a_fixable_finding_is_not_marked(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"A\tB\n")
    prose.main([str(p)])
    assert "[review]" not in capsys.readouterr().out


def test_a_mixed_ending_file_is_marked_review_with_no_line(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"a\r\nb\n")
    prose.main([str(p)])
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith(str(p) + ": mixed-ending")
    assert "[review]" in line


def test_a_mixed_file_on_disk_is_reported(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"a\r\nb\n")
    prose.main([str(p)])
    assert "mixed-ending" in capsys.readouterr().out


def test_a_crlf_file_reports_no_mixed_ending(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"a\r\nb\r\n")
    prose.main([str(p)])
    assert "mixed-ending" not in capsys.readouterr().out


def test_frozen_files_are_still_linted(capsys):
    note = _scope.ROOT / "docs" / "notes" / "README.md"
    prose.main([str(note)])
    assert "frozen" in capsys.readouterr().out


def test_generated_files_are_still_linted(capsys):
    prose.main([str(_scope.ROOT / "docs" / "clauses.md")])
    assert "generated" in capsys.readouterr().out
