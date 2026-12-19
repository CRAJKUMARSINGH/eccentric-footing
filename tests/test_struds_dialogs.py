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


def test_phase_timeout_defaults():
    # attach 90 s; analysis/design 180 s; unknown phases fall back to default.
    assert sd.phase_timeout("attach") == 90
    assert sd.phase_timeout("analysis") == 180
    assert sd.phase_timeout("design") == 180
    assert sd.phase_timeout("footing") == 180
    assert sd.phase_timeout("brand-new-phase") == sd.PHASE_TIMEOUTS["default"]


def test_run_log_appends_jsonl(tmp_path):
    import json

    log = sd.RunLog(tmp_path / "pipeline_run.jsonl")
    log.event("2", "attach", floor=2, section="B230x450")
    log.event("2", "attach", floor=3)
    lines = (tmp_path / "pipeline_run.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["phase"] == "2" and first["action"] == "attach"
    assert first["floor"] == 2 and first["section"] == "B230x450"
    assert "ts" in first and "iso" in first
