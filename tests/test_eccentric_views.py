"""Read back reinforcement counts, cover, scale and page geometry."""
import io
from zipfile import ZipFile

import pytest

import app_server
from struds.web import footing_views as views

fitz = pytest.importorskip("pymupdf")
PAD = dict(project="REVIEW", revision="R3", mark="F7", profile="flat",
           length=1800, width=2100, depth=650, column_x=300, column_y=450,
           left=50, front=825, cover=50,
           mesh_x=dict(count=15, diameter=12, pitch=142),
           mesh_y=dict(count=13, diameter=16, pitch=140))


def test_whole_mesh_and_clear_cover():
    (xs, xz, dx, px), (ys, yz, dy, py) = views.mesh(PAD)
    assert (len(xs), len(ys)) == (15, 13)
    assert (xs[0]-dx/2, xs[-1]+dx/2) == (50, 2050)
    assert (ys[0]-dy/2, ys[-1]+dy/2) == (50, 1750)
    assert xz-dx/2 == 50 and xz+dx/2 == yz-dy/2
    assert px == 142 and py == pytest.approx(1684/12)


def test_pages_and_mirrored_sections():
    records = [PAD, dict(PAD, mark="F8", left=1450)]
    pdf = views.render(records)
    views.check_submission(pdf, "REVIEW", "R3", ["F7", "F8"])
    for marks in (["F8", "F7"], ["F7"]):
        with pytest.raises(ValueError):
            views.check_submission(pdf, "REVIEW", "R3", marks)
    with pytest.raises(ValueError):
        views.check_submission(pdf, "REVIEW", "R4", ["F7", "F8"])
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        for page in doc:
            text = page.get_text()
            assert "BOTTOM MESH" in text and "140.33" in text
            assert "142.00" in text and "Y cut above X" in text
            bounds = page.get_drawings()
            for i, edge in enumerate((0, 0, 210, 297)):
                extents = [a["rect"][i]/views.PT for a in bounds]
                outer = min(extents) if i < 2 else max(extents)
                assert abs(outer-edge) == pytest.approx(15.2, abs=0.01)


def test_scaled_cad_rebar_and_column():
    ezdxf = pytest.importorskip("ezdxf")
    records = [PAD, dict(PAD, mark="F8", left=1450)]
    with ZipFile(io.BytesIO(views.render(records, True))) as archive:
        assert len(archive.namelist()) == 6
        for r in records:
            cad = ezdxf.read(io.StringIO(archive.read(r["mark"]+".dxf").decode()))
            assert not cad.audit().errors
            m = cad.modelspace()
            for axis, count, radius in (("X",15,6),("Y",13,8)):
                assert len(m.query(f'LINE[layer=="PLAN-{axis}"]')) == count
                circles = m.query(f'CIRCLE[layer=="BAR-{axis}"]')
                assert len(circles) == count
                assert all(c.dxf.radius == pytest.approx(radius) for c in circles)
            pads = m.query('LINE[layer=="CONCRETE"]')
            cols = m.query('LINE[layer=="COLUMN"]')
            for pad, col, offset in ((0,0,r["left"]),(4,4,r["left"]),(8,11,825),(12,18,r["left"])):
                assert cols[col].dxf.start.x-pads[pad].dxf.start.x == pytest.approx(offset)


@pytest.mark.parametrize("change", [
    {"profile":"sloped"}, {"left":750}, {"left":1550}, {"front":-1},
    {"mesh_x":None}, {"mesh_y":{"count":200,"diameter":16,"pitch":120}},
])
def test_rejects_misleading_drawings(change):
    with pytest.raises(ValueError):
        views.render([dict(PAD, **change)])


def test_apps_offer_supplementary_drawing():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from struds.web.app import app
    for client in (app_server.app.test_client(), TestClient(app)):
        assert client.get("/drafting/eccentric").status_code == 200
        assert client.post("/api/eccentric/pdf", json=[PAD]).status_code == 200
        assert client.post("/api/eccentric/pdf", json=[PAD, PAD]).status_code == 422

