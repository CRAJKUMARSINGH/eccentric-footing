from column_review_flags import column_review_flags


def test_precision_and_independent_interaction():
    assert "steel ceiling exceeded" in column_review_flags("4.0093", "0.99")
    assert "steel ceiling exceeded" in column_review_flags("4.0093", 1, 6)
    assert "steel ceiling exceeded" in column_review_flags("2.06057", 1, 2)
    assert column_review_flags(4, 1) == []
    assert column_review_flags(2, "1.16") == ["biaxial interaction exceeded"]
    assert len(column_review_flags("4.0093", "3.24")) == 2


def test_previous_factor_does_not_supply_final_interaction():
    assert "final biaxial interaction unverified" in column_review_flags("2.06057", None)
    assert len(column_review_flags(None, "NaN", None)) == 3


def test_invalid_text_and_column_dialog_stop(monkeypatch):
    import ctypes
    from types import SimpleNamespace
    import pytest
    import run_struds_pipeline as pipeline

    assert column_review_flags("unknown", "?")
    values = {1095: "230", 1096: "300", 1099: "4", 1100: "4.0093",
              1106: "Previous Biax.Factor : 3.24"}

    def read(handle, message, length, address, *args):
        assert message == 13
        (ctypes.c_wchar * length).from_address(address).value = values[handle]

    gui = SimpleNamespace(IsWindow=lambda h: True, GetWindowText=lambda h:
                          "Maximum percentage error", SendMessageTimeout=read)
    monkeypatch.setattr(pipeline, "win32gui", gui, raising=False)
    monkeypatch.setattr(pipeline, "ctrl", lambda h, i: i)
    monkeypatch.setattr(pipeline, "acknowledge_excel_driver_warning", lambda h: False)
    events = []
    monkeypatch.setattr(pipeline, "log_event", lambda *args, **kw: events.append(kw))
    with pytest.raises(RuntimeError, match="Column group review required"):
        pipeline.answer_design_dialog(100)
    assert events[0]["flags"] == ["steel ceiling exceeded", "final biaxial interaction unverified"]
