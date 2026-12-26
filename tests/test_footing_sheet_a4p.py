"""A4 portrait footing sheets: 210x297, exact 20 mm border, one footing per page, DXF layers."""
import re

import pytest

ezdxf = pytest.importorskip("ezdxf")
pytest.importorskip("reportlab")

import footing_sheet_a4p as fa  # noqa: E402

REQUIRED_LAYERS = {"BORDER", "PLAN", "SECTION", "DIMS", "REBAR", "TEXT", "TITLE"}


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("a4p")
    recs = fa.records_from_design()
    return out, recs, fa.write_all(recs, out, when="2026-12-23")


def _pdf_pages(path):
    data = path.read_bytes()
    boxes = re.findall(rb"/MediaBox\s*\[\s*([\d.\s]+)\]", data)
    return [tuple(float(v) for v in b.split()) for b in boxes]


def test_constants():
    assert (fa.PAGE_W, fa.PAGE_H, fa.MARGIN) == (210.0, 297.0, 20.0)
    assert (fa.FX0, fa.FY0, fa.FX1, fa.FY1) == (20.0, 20.0, 190.0, 277.0)


def test_one_page_per_footing_a4_portrait(run):
    out, recs, rep = run
    boxes = _pdf_pages(out / "FOOTINGS_A4P.pdf")
    assert rep["pages"] == len(recs) == 10 == len(boxes)
    for x0, y0, w, h in boxes:
        assert (round(w / fa.PT, 1), round(h / fa.PT, 1)) == (210.0, 297.0)


def test_border_is_exactly_20mm_and_content_inside(run):
    out, recs, rep = run
    for name, info in rep["dxf"].items():
        doc = ezdxf.readfile(info["path"])
        border = [e for e in doc.modelspace().query("LWPOLYLINE") if e.dxf.layer == "BORDER"]
        assert len(border) == 1
        pts = [(p[0], p[1]) for p in border[0].get_points()]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        assert (min(xs), min(ys), max(xs), max(ys)) == (20.0, 20.0, 190.0, 277.0)
        x0, y0, x1, y1 = info["extents"]
        assert x0 >= 19.95 and y0 >= 19.95 and x1 <= 190.05 and y1 <= 277.05


def test_dxf_layers_per_footing_and_combined(run):
    out, recs, rep = run
    assert set(rep["dxf"]) == {r["name"] for r in recs}
    for info in list(rep["dxf"].values()) + [{"path": rep["combined_dxf"]}]:
        names = {l.dxf.name for l in ezdxf.readfile(info["path"]).layers}
        assert REQUIRED_LAYERS <= names
    msp = ezdxf.readfile(rep["combined_dxf"]).modelspace()
    assert len([e for e in msp.query("LWPOLYLINE") if e.dxf.layer == "BORDER"]) == 10
    used = {e.dxf.layer for e in ezdxf.readfile(rep["dxf"]["FG1"]["path"]).modelspace()}
    assert REQUIRED_LAYERS <= used


def test_standard_scale_and_title_block(run):
    out, recs, rep = run
    for rec in recs:
        n = fa.choose_scale(rec)
        assert n in fa.SCALES and rep["scales"][rec["name"]] == f"1:{n}"
        if n != fa.SCALES[0]:       # largest standard scale that fits: next larger must not
            smaller = fa.SCALES[fa.SCALES.index(n) - 1]
            L, B = fa._mm(rec, "L"), fa._mm(rec, "B")
            lv = fa._levels(rec)
            aw, ah = fa.AREA[2] - fa.AREA[0], fa.AREA[3] - fa.AREA[1]
            fits = (L / smaller + 2 * fa.MX <= aw and
                    B / smaller + fa.PLAN_TOP + fa.PLAN_BOT +
                    (lv["col_top"] - lv["pcc"]) / smaller + fa.SEC_TOP + fa.SEC_BOT + fa.GAP <= ah)
            assert not fits
    texts = [e.dxf.text for e in ezdxf.readfile(rep["dxf"]["FG2"]["path"]).modelspace().query("TEXT")
             if e.dxf.layer == "TITLE"]
    assert "FG2" in texts and any(t.startswith("1:") for t in texts) and "2 of 10" in texts
    assert "2026-12-23" in texts


def test_border_violation_is_rejected():
    s = fa._Sheet()
    s.line((10, 100), (100, 100), "PLAN")        # 10 mm from the edge: inside the 20 mm margin
    with pytest.raises(fa.SheetError):
        s.verify()


def test_unfittable_record_raises():
    rec = dict(fa.records_from_design()[0], L=80.0, B=80.0)
    with pytest.raises(fa.SheetError):
        fa.choose_scale(rec)


def test_stub_records_are_skipped():
    assert fa.drawable([{"name": "FGx", "infeasible": True, "pos": "corner"}]) == []
