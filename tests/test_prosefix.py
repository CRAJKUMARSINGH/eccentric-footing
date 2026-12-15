import pytest

from tools import _scope, prosefix


def run(tmp_path, body):
    p = tmp_path / "p.md"
    p.write_bytes(body.encode("utf-8"))
    return prosefix.fix(p)


@pytest.mark.parametrize("body,expected", [
    ("A\tB\n", "A    B\n"),
    ("The \u201ckern\u201d edge\n", 'The "kern" edge\n'),
    ("Trailing  \n", "Trailing\n"),
    ("Use e.g.,, a pad\n", "Use e.g., a pad\n"),
])
def test_mechanical_fixes(tmp_path, body, expected):
    assert run(tmp_path, body) == (expected, 1, 0)


def test_a_double_comma_without_an_abbreviation_survives(tmp_path):
    assert run(tmp_path, "Use a, , b\n") == ("Use a, b\n", 1, 0)
    assert run(tmp_path, "a,, b\n") == ("a,, b\n", 0, 0)


def test_fenced_block_is_untouched(tmp_path):
    body = "```\nA\tB  \n```\n"
    assert run(tmp_path, body) == (body, 0, 0)


def test_indented_block_is_untouched(tmp_path):
    body = "Text.\n\n    A\tB  \n"
    assert run(tmp_path, body) == (body, 0, 0)


def test_prose_after_an_indented_block_is_fixed(tmp_path):
    body = "Text.\n\n    code\n\nA\tB\n"
    out, n, review = run(tmp_path, body)
    assert n == 1 and review == 0
    assert out.endswith("A    B\n")


def test_dry_run_does_not_write(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"A\tB\n")
    assert prosefix.main([str(p)]) == 1
    assert b"\t" in p.read_bytes()


def test_write_applies(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"A\tB\n")
    assert prosefix.main([str(p), "--write"]) == 0
    assert b"\t" not in p.read_bytes()


def test_clean_file_exits_zero(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"Nothing wrong.\n")
    assert prosefix.main([str(p)]) == 0


def test_scope_error_is_exit_two(tmp_path):
    assert prosefix.main([str(tmp_path / "nope")]) == 2


def test_hook_writes_and_stages(tmp_path, monkeypatch):
    p = tmp_path / "p.md"
    p.write_bytes(b"A\tB\n")
    staged = []
    monkeypatch.setattr(prosefix.subprocess, "run",
                        lambda cmd, **kw: staged.extend(cmd))
    assert prosefix.main([str(p), "--hook"]) == 0
    assert b"\t" not in p.read_bytes()
    assert str(p) in staged


def test_a_review_finding_still_exits_one(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"a -- b\n")
    assert prosefix.main([str(p)]) == 1


def test_a_review_finding_is_named(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"a -- b\n")
    prosefix.main([str(p)])
    out = capsys.readouterr().out
    assert "for review" in out
    assert "need review" in out


def test_write_with_only_a_review_finding_still_exits_zero(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"a -- b\n")
    assert prosefix.main([str(p), "--write"]) == 0
    assert p.read_bytes() == b"a -- b\n"


def test_frozen_files_are_skipped(tmp_path, monkeypatch):
    note = _scope.ROOT / "docs" / "notes" / "README.md"
    before = note.read_bytes()
    prosefix.main([str(note), "--write"])
    assert note.read_bytes() == before


def test_frozen_skip_is_named_in_the_output(tmp_path, capsys):
    note = _scope.ROOT / "docs" / "notes" / "README.md"
    prosefix.main([str(note)])
    assert "frozen file(s) skipped" in capsys.readouterr().out


def test_hook_does_not_stage_a_frozen_file(monkeypatch, capsys):
    note = _scope.ROOT / "docs" / "notes" / "README.md"
    staged = []
    monkeypatch.setattr(prosefix.subprocess, "run",
                        lambda cmd, **kw: staged.extend(cmd))
    prosefix.main([str(note), "--hook"])
    assert str(note) not in staged


def test_generated_files_are_skipped(tmp_path, monkeypatch, capsys):
    gen = _scope.ROOT / "docs" / "clauses.md"
    before = gen.read_bytes()
    prosefix.main([str(gen), "--write"])
    assert gen.read_bytes() == before
    assert "generated file(s) skipped" in capsys.readouterr().out


def test_fix_body_leaves_a_fenced_block_alone():
    body = "```\nA\tB\n```\n"
    assert prosefix.fix_body(body) == (body, 0, 0)


def test_fix_body_fixes_prose_around_a_fence():
    out, n, review = prosefix.fix_body("A\tB\n```\nC\tD\n```\n")
    assert out == "A    B\n```\nC\tD\n```\n" and n == 1 and review == 0


def test_a_crlf_file_stays_crlf(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"A\tB\r\nC\r\n")
    assert prosefix.main([str(p), "--write"]) == 0
    assert p.read_bytes() == b"A    B\r\nC\r\n"


def test_a_mixed_file_is_reported_and_not_normalised(tmp_path, capsys):
    p = tmp_path / "p.md"
    p.write_bytes(b"a\r\nb\n")
    prosefix.main([str(p), "--write"])
    assert p.read_bytes() == b"a\r\nb\n"
    assert "mixed-ending" not in capsys.readouterr().out
    assert p.read_bytes().count(b"\r\n") == 1


def test_trailing_space_is_stripped_without_touching_the_ending(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"A  \r\n")
    prosefix.main([str(p), "--write"])
    assert p.read_bytes() == b"A\r\n"
