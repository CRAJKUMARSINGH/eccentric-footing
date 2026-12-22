"""Assertion-recovery weave: label-based Ignore before declaring phase dead."""
from types import SimpleNamespace

import pytest

import run_struds_pipeline as pipeline


def _fake_gui(title):
    return SimpleNamespace(
        IsWindow=lambda h: True,
        GetWindowText=lambda h: title,
    )


def test_assertion_dialog_recovers_when_ignore_closes_it(monkeypatch):
    seen_events = []
    monkeypatch.setattr(pipeline, "win32gui", _fake_gui(
        "Microsoft Visual C++ Debug Library"), raising=False)
    monkeypatch.setattr(pipeline, "acknowledge_excel_driver_warning", lambda h: False)
    monkeypatch.setattr(pipeline, "handle_assertions", lambda: True)
    monkeypatch.setattr(pipeline, "struds_dialogs", lambda: [])
    monkeypatch.setattr(pipeline, "log_event",
                        lambda *a, **kw: seen_events.append((a, kw)))
    # Dialog handled -> answer_design_dialog returns False; loop re-polls.
    assert pipeline.answer_design_dialog(1) is False
    assert seen_events and seen_events[0][0][1] == "assertion_recovered"


def test_assertion_dialog_raises_when_it_survives_ignore(monkeypatch):
    monkeypatch.setattr(pipeline, "win32gui", _fake_gui(
        "Microsoft Visual C++ Debug Library"), raising=False)
    monkeypatch.setattr(pipeline, "acknowledge_excel_driver_warning", lambda h: False)
    monkeypatch.setattr(pipeline, "handle_assertions", lambda: True)
    # The assertion box is still enumerated after Ignore was clicked.
    monkeypatch.setattr(pipeline, "struds_dialogs",
                        lambda: [(7, "Debug Assertion Failed!", None)])
    monkeypatch.setattr(pipeline, "log_event", lambda *a, **kw: None)
    with pytest.raises(RuntimeError, match="design assertion"):
        pipeline.answer_design_dialog(1)


def test_assertion_dialog_raises_when_no_safe_button_exists(monkeypatch):
    monkeypatch.setattr(pipeline, "win32gui", _fake_gui(
        "Debug Assertion Failed!"), raising=False)
    monkeypatch.setattr(pipeline, "acknowledge_excel_driver_warning", lambda h: False)
    monkeypatch.setattr(pipeline, "handle_assertions", lambda: False)
    monkeypatch.setattr(pipeline, "log_event", lambda *a, **kw: None)
    with pytest.raises(RuntimeError, match="design assertion"):
        pipeline.answer_design_dialog(1)
