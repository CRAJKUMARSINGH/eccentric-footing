"""Regression guards for the agent-parity layer (import safety + fail-fast)."""
import platform

import pytest


def test_struds_ui_imports_on_any_platform():
    import struds_ui
    assert isinstance(struds_ui.WINDOWS_AUTOMATION, bool)


def test_require_windows_automation_matches_platform():
    import struds_ui
    if struds_ui.WINDOWS_AUTOMATION:
        struds_ui.require_windows_automation()
    else:
        with pytest.raises(RuntimeError, match="requires Windows"):
            struds_ui.require_windows_automation()


def test_preflight_report_shape():
    from tools.preflight import report
    data = report()
    assert set(data) >= {"platform", "live_ready", "blocking_reasons", "dry_run_ok"}
    assert data["dry_run_ok"] is True
    if data["live_ready"]:
        assert data["blocking_reasons"] == []


def test_execute_fails_fast_off_windows():
    if platform.system() == "Windows":
        pytest.skip("Windows can legitimately pass the platform check")
    import run_struds_pipeline
    with pytest.raises(SystemExit) as exc:
        run_struds_pipeline.main(["--phase", "1-3", "--execute"])
    assert exc.value.code == 2


def test_makefile_advertises_the_chain():
    text = open("Makefile", encoding="utf-8").read()
    for target in ("struds:", "struds-live:", "struds-list:", "struds-staad:", "aggregate:"):
        assert target in text
