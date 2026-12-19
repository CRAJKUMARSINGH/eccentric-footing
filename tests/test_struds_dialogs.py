"""Tests for the central dialog watcher decision logic (no desktop required)."""
import pytest

import struds_dialogs as sd


def test_choose_button_prefers_ignore_over_abort():
    buttons = ["&Abort", "&Retry", "&Ignore"]
    assert sd.choose_button(buttons, ["ignore", "retry"]) == 2


def test_choose_button_never_returns_abort():
    # Only an Abort button present -> nothing safe to click.
    assert sd.choose_button(["&Abort"], ["ignore", "retry"]) is None


def test_choose_button_substring_and_mnemonic():
    buttons = ["&Yes to All", "No"]
    assert sd.choose_button(buttons, ["yes"]) == 0


def test_choose_button_order_respected():
    buttons = ["Retry", "Ignore"]
    # 'ignore' listed first wins even though Retry is leftmost.
    assert sd.choose_button(buttons, ["ignore", "retry"]) == 1


def test_classify_assertion_dialog():
    rule = sd.classify("Microsoft Visual C++ Debug Library")
    assert rule is not None
    _pat, labels, action = rule
    assert action == "assert"
    assert labels[0] == "ignore"
    assert "abort" not in labels


def test_classify_export_options_cancels():
    rule = sd.classify("Export Staad(*.std) Files")
    assert rule is not None
    assert rule[1] == ("cancel",)


def test_classify_unknown_is_none():
    assert sd.classify("Some Totally New Dialog") is None


def test_assertion_rule_has_no_abort():
    for pattern, labels, _action in sd.RULE_TABLE:
        assert "abort" not in {l.lower() for l in labels}
    assert sd.is_assertion("Debug Assertion Failed!") is True


def test_stall_error_is_runtimeerror():
    assert issubclass(sd.StallError, RuntimeError)
