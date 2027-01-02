"""Offline checks for the Windows OCR backend selection."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = ROOT / "design-projects" / "rajat-villa" / "jinalaya"
sys.path.insert(0, str(BACKEND_ROOT))

import ocr_backend  # noqa: E402


@pytest.mark.offline
def test_winrt_is_not_selected_off_windows(monkeypatch):
    monkeypatch.setattr(ocr_backend.sys, "platform", "linux")
    assert ocr_backend.winrt_available() is False


@pytest.mark.offline
def test_winrt_availability_checks_each_pywinrt_namespace(monkeypatch):
    monkeypatch.setattr(ocr_backend.sys, "platform", "win32")
    imported = []

    def import_module(name):
        imported.append(name)
        return object()

    monkeypatch.setattr(ocr_backend.importlib, "import_module", import_module)

    assert ocr_backend.winrt_available() is True
    assert imported == list(ocr_backend._WINRT_MODULES)


@pytest.mark.offline
def test_winrt_availability_falls_back_when_a_namespace_is_missing(monkeypatch):
    monkeypatch.setattr(ocr_backend.sys, "platform", "win32")

    def import_module(name):
        if name == "winrt.windows.storage.streams":
            raise ImportError("missing PyWinRT streams projection")
        return object()

    monkeypatch.setattr(ocr_backend.importlib, "import_module", import_module)

    assert ocr_backend.winrt_available() is False


@pytest.mark.offline
def test_pick_prefers_pywinrt_then_tesseract(monkeypatch):
    monkeypatch.setattr(ocr_backend, "winrt_available", lambda: True)
    monkeypatch.setattr(ocr_backend, "tesseract_available", lambda: True)
    assert ocr_backend.pick() == "winrt"

    monkeypatch.setattr(ocr_backend, "winrt_available", lambda: False)
    assert ocr_backend.pick() == "tesseract"
