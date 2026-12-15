import pytest

from tools import _prose


@pytest.mark.parametrize("name,bad,good", [
    ("tab", "A\tB", "A    B"),
    ("smart-quote", "The \u201ckern\u201d", 'The "kern"'),
    ("trailing-space", "A  ", "A"),
    ("comma-gap", "A, , B", "A, B"),
    ("comma-space", "e.g. , x", "e.g., x"),
    ("comma-double", "e.g.,, x", "e.g., x"),
])
def test_each_rule_detects_and_fixes(name, bad, good):
    rule = _prose.BY_NAME[name]
    assert rule.detect(bad)
    assert rule.apply(bad).rstrip("\n") == good


@pytest.mark.parametrize("name,clean", [
    ("tab", "A B"),
    ("smart-quote", "The \"kern\""),
    ("trailing-space", "A"),
    ("comma-gap", "A, B"),
    ("comma-space", "e.g., x"),
    ("comma-double", "e.g., x"),
])
def test_each_rule_ignores_a_clean_line(name, clean):
    assert not _prose.BY_NAME[name].detect(clean)


@pytest.mark.parametrize("name", [r.name for r in _prose.RULES if r.fixable])
def test_every_fix_is_idempotent(name):
    rule = _prose.BY_NAME[name]
    once = rule.apply("A\t, , \u201cq\u201d  ")
    assert rule.apply(once) == once


@pytest.mark.parametrize("name", [r.name for r in _prose.RULES if r.fixable])
def test_every_fix_clears_its_own_rule(name):
    rule = _prose.BY_NAME[name]
    bad = {"tab": "A\tB", "smart-quote": "\u201cq\u201d", "trailing-space": "A  ",
           "comma-gap": "a, , b", "comma-space": "a. , b",
           "comma-double": "a.,, b"}[name]
    assert not rule.detect(rule.apply(bad))


def test_names_are_unique():
    names = [r.name for r in _prose.RULES]
    assert len(names) == len(set(names))


def test_by_name_covers_every_rule():
    assert set(_prose.BY_NAME) == {r.name for r in _prose.RULES}


def test_every_rule_has_a_message():
    assert all(r.message for r in _prose.RULES)


def test_a_rule_may_be_review_only():
    rule = _prose.Rule("r", "m", lambda l: True)
    assert not rule.fixable
    assert rule.apply("x") == "x"


def test_apply_loops_to_a_fixed_point():
    assert _prose.apply_line("a, , , b") == "a, b"


def test_apply_terminates_on_a_non_converging_fix():
    rule = _prose.Rule("spin", "m", lambda l: True, lambda l: l + "!")
    assert rule.apply("x") == "x" + "!" * _prose.ROUNDS


def test_fix_body_skips_a_fence():
    body = "```\nA\tB\n```\n"
    assert _prose.fix_body(body) == (body, 0, 0)


def test_check_text_skips_a_fence():
    assert _prose.check_text("```\nA\tB\n```\n") == []


def test_check_text_reports_line_and_rule():
    out = _prose.check_text("ok\nA\tB\n")
    assert out == [(2, "tab", "tab, use spaces", True)]


@pytest.mark.parametrize("name,bad", [
    ("bare-dash", "a -- b"),
])
def test_a_review_rule_detects(name, bad):
    assert _prose.BY_NAME[name].detect(bad)


def test_a_flag_is_not_a_dash():
    assert not _prose.BY_NAME["bare-dash"].detect("pass --over 500")


def test_an_unspaced_dash_is_not_matched():
    assert not _prose.BY_NAME["bare-dash"].detect("a--b")


def test_a_dash_rule_does_not_rewrite():
    assert _prose.BY_NAME["bare-dash"].apply("a -- b") == "a -- b"


def test_fixable_is_false_for_a_review_rule():
    assert not _prose.BY_NAME["bare-dash"].fixable


def test_check_text_flags_a_review_finding():
    assert _prose.check_text("a -- b\n") == [
        (1, "bare-dash", "`--` used as a dash; em dash or a flag?", False)]


def test_fix_body_counts_a_review_finding_without_changing_the_line():
    body, n, review = _prose.fix_body("a -- b\n")
    assert (body, n, review) == ("a -- b\n", 0, 1)


def test_fix_body_does_not_count_a_fenced_dash():
    assert _prose.fix_body("```\na -- b\n```\n")[2] == 0


def test_trailing_space_is_found_on_a_crlf_line():
    assert _prose.BY_NAME["trailing-space"].detect("A  \r\n")


def test_a_crlf_line_without_trailing_space_is_clean():
    assert not _prose.BY_NAME["trailing-space"].detect("A\r\n")


def test_the_crlf_ending_survives_the_fix():
    assert _prose.BY_NAME["trailing-space"].apply("A  \r\n") == "A\r\n"


def test_an_unterminated_line_gets_no_ending_added():
    assert _prose.BY_NAME["trailing-space"].apply("A  ") == "A"


def test_a_crlf_body_is_not_mixed():
    assert not _prose._mixed("a\r\nb\r\n")


def test_an_lf_body_is_not_mixed():
    assert not _prose._mixed("a\nb\n")


def test_a_mixed_body_is_mixed():
    assert _prose._mixed("a\r\nb\n")


def test_a_lone_cr_is_not_mixed():
    # a body with only lone CRs has no \r\n to mix against — see the module's
    # own note that old-Mac endings are neither mixed nor terminated here
    assert not _prose._mixed("a\rb\n")


def test_an_empty_body_is_not_unterminated():
    assert not _prose._unterminated("")


def test_a_terminated_body_is_not_unterminated():
    assert not _prose._unterminated("a\n")


def test_an_unterminated_body_is_unterminated():
    assert _prose._unterminated("a")


def test_fix_body_preserves_crlf():
    assert _prose.fix_body("A  \r\nB\r\n") == ("A\r\nB\r\n", 1, 0)


def test_fix_body_counts_a_mixed_body_once():
    assert _prose.fix_body("a\r\nb\n")[2] == 1


def test_check_text_reports_a_mixed_body_on_line_zero():
    out = _prose.check_text("a\r\nb\n")
    assert out == [(0, "mixed-ending", "mixed line endings", False)]


def test_read_does_not_translate(tmp_path):
    p = tmp_path / "p.md"
    p.write_bytes(b"a\r\nb\n")
    assert _prose.read(p) == "a\r\nb\n"


def test_write_does_not_translate(tmp_path):
    p = tmp_path / "p.md"
    _prose.write(p, "a\r\nb\n")
    assert p.read_bytes() == b"a\r\nb\n"


def test_round_trip_is_byte_identical(tmp_path):
    p = tmp_path / "p.md"
    raw = b"a\r\nb\nc\rd"
    p.write_bytes(raw)
    _prose.write(p, _prose.read(p))
    assert p.read_bytes() == raw


def test_check_text_skips_an_inline_code_span():
    assert _prose.check_text("run `git checkout a -- b` now\n") == []


def test_check_text_still_flags_a_dash_outside_the_span():
    out = _prose.check_text("run `git checkout a -- b` -- now\n")
    assert out == [(1, "bare-dash", "`--` used as a dash; em dash or a flag?",
                    False)]


def test_apply_line_never_rewrites_a_code_span():
    line = "keep `a, ,b` and , , this\n"
    assert _prose.apply_line(line) == "keep `a, ,b` and , this\n"


def test_apply_line_keeps_the_space_before_a_code_span():
    assert _prose.apply_line("see `x`\n") == "see `x`\n"


def test_a_trailing_code_span_is_not_trailing_space():
    assert _prose.check_text("ends with `code`\n") == []


def test_real_trailing_space_after_a_span_is_found():
    out = _prose.check_text("ends with `code`  \n")
    assert out == [(1, "trailing-space", "trailing whitespace", True)]
