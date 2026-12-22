from types import SimpleNamespace

import run_struds_pipeline as pipeline


def test_rcc_selection_is_exact_and_does_not_answer_foreign_dialogs(monkeypatch):
    titles = {1: "jinly5s", 2: "RAJAT2", 3: "RAJAT"}
    gui = SimpleNamespace(
        EnumWindows=lambda collect, arg: [collect(h, arg) for h in titles],
        IsWindowVisible=lambda h: True,
        GetMenu=lambda h: True,
        GetWindowText=lambda h: f"Struds 2009(Advanced Version)(Mode-RCC design) - [{titles[h]}]",
    )
    monkeypatch.setattr(pipeline, "BUILDING", "RAJAT")
    monkeypatch.setattr(pipeline, "win32gui", gui, raising=False)
    monkeypatch.setattr(pipeline, "win32process", SimpleNamespace(
        GetWindowThreadProcessId=lambda h: (0, h)), raising=False)
    monkeypatch.setattr(pipeline, "design_exe_pids", lambda: set(titles))
    monkeypatch.setattr(pipeline, "s", SimpleNamespace(dialogs=lambda: [(1, "design", None)]), raising=False)
    monkeypatch.setattr(pipeline, "answer_design_dialog", lambda h: 1 / 0)
    assert pipeline.find_rcc_window() == 3
    titles[4] = "rajat"
    assert pipeline.find_rcc_window() is None
    del titles[3], titles[4]
    assert pipeline.find_rcc_window() is None
    assert pipeline.matches_model_title("STRUDS 2009 (Mode-Prepro) - RAJAT", "prepro")
    assert not pipeline.matches_model_title("STRUDS 2009 (Mode-Prepro) - RAJAT2", "prepro")


def test_stirrup_options_only_increase_and_stop_at_user_limits():
    options = pipeline.stirrup_options("Diameter(8.00),leg(2)")
    assert options == [(1078, 1251, 10), (1078, 1251, 12), (1078, 1251, 16),
                       (1248, 1252, 4), (1248, 1252, 6), (1248, 1252, 8)]
    assert pipeline.stirrup_options("Diameter(12.00),leg(6)") == [options[2], options[-1]]
    assert pipeline.stirrup_options("Diameter(16.00),leg(8)") == []
    assert pipeline.stirrup_options("unknown") == []


def test_capacity_error_preserves_dialog_for_decision(monkeypatch):
    import pytest
    gui = SimpleNamespace(IsWindow=lambda h: True, GetWindowText=lambda h:
                          "Shear Capacity Error" if h == 1 else "B5 exceeds maximum")
    monkeypatch.setattr(pipeline, "win32gui", gui, raising=False)
    monkeypatch.setattr(pipeline, "acknowledge_excel_driver_warning", lambda h: False)
    monkeypatch.setattr(pipeline, "ctrl", lambda h, i: i)
    monkeypatch.setattr(pipeline, "log_event", lambda *args, **kwargs: None)
    with pytest.raises(RuntimeError, match="B5 exceeds maximum"):
        pipeline.answer_design_dialog(1)
