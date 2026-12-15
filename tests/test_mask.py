from tools._mask import code_mask


def mask(*lines):
    return list(code_mask(list(lines)))


def test_prose_is_unmasked():
    assert mask("Text.", "", "More text.") == [False, False, False]


def test_fence_content_is_masked():
    assert mask("```", "code", "```") == [True, True, True]


def test_text_after_a_closed_fence_is_prose():
    assert mask("```", "code", "```", "Text.") == [True, True, True, False]


def test_indented_block_after_a_blank_is_code():
    assert mask("Text.", "", "    code") == [False, False, True]


def test_consecutive_indented_lines_stay_masked():
    assert mask("    a", "    b") == [True, True]


def test_indented_block_resets_on_a_blank():
    assert mask("    code", "", "    prose?") == [True, False, True]


def test_indented_block_resets_on_a_shallower_line():
    assert mask("    code", "Text.") == [True, False]


def test_fence_wins_over_indentation():
    assert mask("```", "    indented code", "```") == [True, True, True]
