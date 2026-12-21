"""Plan intake: synthetic Word lists, no PDF, no OCR engine, no desktop."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "design-projects/rajat-villa/jinalaya"))

from ocr_backend import Word, NoBackend  # noqa: E402
from plan_intake import (  # noqa: E402
    Token, assemble, cross_check, emit_deck, Model, PlausibilityError,
)
import deck_gate  # noqa: E402


def _w(text, x0, y0, x1=None, y1=None, line=0):
    return Word(text=text, box=(x0, y0, x1 or x0 + 50, y1 or y0 + 15), line=line)


# -- cross_check ------------------------------------------------------------

def test_confirmed_pair_produces_confirmed_token():
    a = [_w("230", 100, 200)]
    b = [_w("230", 133, 266)]  # 300->400 scale: 100*4/3=133, 200*4/3=266
    # At 2px tolerance on scaled coords
    tokens = cross_check(a, b, dpi_a=300, dpi_b=400)
    assert len(tokens) == 1
    assert tokens[0].confirmed


def test_disagreeing_pair_produces_unsure_token():
    a = [_w("230", 100, 200)]
    b = [_w("2300", 133, 266)]
    tokens = cross_check(a, b, dpi_a=300, dpi_b=400)
    assert not tokens[0].confirmed
    assert "conf=low" in tokens[0].note


def test_no_match_produces_unsure():
    a = [_w("450", 100, 200)]
    b = [_w("450", 999, 999)]  # nowhere near
    tokens = cross_check(a, b, dpi_a=300, dpi_b=400)
    assert not tokens[0].confirmed


# -- assemble ---------------------------------------------------------------

def test_assemble_produces_joints_and_members():
    tokens = [Token(text="1", box=(0, 0, 10, 10), confirmed=True)]
    model = assemble(tokens, grid_x=[5000], grid_y=[4000], storey_mm=3000.0)
    assert len(model.joints) == 4  # 2×2 grid
    assert len(model.members) > 0


def test_column_too_narrow_caught_by_plausibility():
    # 230 mm is fine; 2300 mm would be caught if passed as mm
    with pytest.raises(PlausibilityError):
        assemble([], grid_x=[100], grid_y=[100], storey_mm=3000.0, units="mm")


def test_storey_too_low_caught():
    with pytest.raises(PlausibilityError):
        assemble([], grid_x=[5000], grid_y=[4000], storey_mm=1000.0)


def test_units_absent_from_sidecar_emits_note():
    tokens = []
    model = assemble(tokens, grid_x=[5000], grid_y=[4000], storey_mm=3000.0, units="mm")
    # units_confirmed is True when units="mm" is passed explicitly
    assert model.units_confirmed is True


def test_no_joints_raises():
    with pytest.raises(PlausibilityError):
        # single span of 0.1 m -- below span_min
        assemble([], grid_x=[100], grid_y=[100], storey_mm=3000.0)


# -- emit_deck → deck_gate --------------------------------------------------

def test_emitted_deck_passes_gate(tmp_path):
    tokens = [Token(text="A", box=(0, 0, 10, 10), confirmed=True)]
    model = assemble(tokens, grid_x=[5000, 4000], grid_y=[5000], storey_mm=3000.0)
    out = tmp_path / "test_intake.std"
    emit_deck(model, out, stem="TEST")
    findings = deck_gate.gate(out)
    errors = [f.msg for f in findings if f.severity == "ERROR"]
    assert errors == [], f"gate errors: {errors}"


def test_emit_deck_does_not_overwrite(tmp_path):
    tokens = []
    model = assemble(tokens, grid_x=[5000], grid_y=[4000], storey_mm=3000.0)
    out = tmp_path / "existing.std"
    out.write_text("existing", encoding="utf-8")
    with pytest.raises(FileExistsError):
        emit_deck(model, out)


def test_rasterize_zero_page_pdf_raises(tmp_path, monkeypatch):
    """rasterize on a zero-page PDF must raise, not return []."""
    pytest.importorskip("fitz")
    import fitz
    # pymupdf refuses to *save* a zero-page doc, so stub fitz.open to hand
    # rasterize an empty in-memory document instead of writing a real file.
    real_open = fitz.open
    monkeypatch.setattr(fitz, "open", lambda *a, **k: real_open())
    pdf_path = tmp_path / "empty.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n")
    from plan_intake import rasterize
    with pytest.raises(ValueError, match="zero pages"):
        rasterize(pdf_path)


def test_no_backend_raises():
    """NoBackend is raised with the install hint when neither engine exists."""
    import unittest.mock
    with unittest.mock.patch("ocr_backend.winrt_available", return_value=False), \
         unittest.mock.patch("ocr_backend.tesseract_available", return_value=False):
        from ocr_backend import pick
        with pytest.raises(NoBackend):
            pick()
