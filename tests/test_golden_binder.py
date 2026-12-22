"""G3 migration: canonical twin of struds-design-automation/tests/golden/test_binder.py.

Binder golden test: A4 landscape, 15 mm print margin, black-and-white.
"""
from __future__ import annotations

from pathlib import Path

import pytest

_GOLDEN_DIR = Path(__file__).resolve().parent.parent / "struds-design-automation" / "tests" / "golden"
_HARNESS_OK = _GOLDEN_DIR.is_dir()

if _HARNESS_OK:
    import sys
    sys.path.insert(0, str(_GOLDEN_DIR.parent))
    try:
        from tests.golden.model import fixture_model
    except ImportError:
        _HARNESS_OK = False


@pytest.mark.golden
@pytest.mark.parametrize("code", ["A", "B"])
def test_binder_is_a4_landscape_bw(code, tmp_path):
    if not _HARNESS_OK:
        pytest.skip("golden harness not available in canonical tree")

    import pymupdf as fitz
    from struds.binder import compile as binder_compile
    from struds.binder.page_layout import HEIGHT, MARGIN, WIDTH
    from struds.binder.registry import CALC_TYPES, Registry, SheetRecord
    from struds.draw.dispatch import render_all

    MM = 72 / 25.4
    TOL = 1.0

    KINDS = ("GEN_NOTES", "DESIGN_BASIS", "COL_SCHEDULE", "FOOTING_PLAN")

    def _page_is_gray(page) -> bool:
        pix = page.get_pixmap()
        s = pix.samples
        n = pix.n
        if n < 3:
            return True
        return all(s[i] == s[i + 1] == s[i + 2] for i in range(0, len(s) - 2, n))

    model = fixture_model()
    reg = Registry()
    for kind in KINDS:
        if code == "B" and kind in CALC_TYPES:
            continue
        reg.add(SheetRecord(kind, "ALL", "P-1042", (code,), "1:100", 0, "R3", ""))
    render_all(reg, model, tmp_path / "sheets", code)
    req = binder_compile.BuildRequest(
        code=code, project="P-1042", rev="R3", title="Test Binder",
        approver="A. Singh", pdfa="none", sign=False, out_dir=tmp_path,
    )
    doc = fitz.open(binder_compile.build(req, reg)["binder"])

    assert abs(MARGIN - 15 * MM) < 1e-9, "print margin must be 15 mm"
    assert doc.page_count >= 2

    for i, page in enumerate(doc):
        assert abs(page.rect.width - WIDTH) < TOL and abs(page.rect.height - HEIGHT) < TOL, (
            f"page {i} not A4 landscape: {page.rect}"
        )
        assert _page_is_gray(page), f"page {i} contains colour — binder must be B&W"
