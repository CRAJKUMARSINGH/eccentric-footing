"""Patch 012a — the /preview DXF path, exercised with the real renderer.

Patch 012 tested /preview only through mocks (the ImportError branch, the SVG
passthrough, 404 and 415). The one call that actually turns a DXF into an SVG
was never run, and it was wrong: ``SVGBackend.get_string()`` requires a page.
These tests draw a real DXF and render it, so that cannot regress silently.

``ezdxf`` is in the ``ci`` extra, so this runs in CI; it skips where absent.
"""
from __future__ import annotations

import pytest

import app_server

ezdxf = pytest.importorskip("ezdxf")


@pytest.fixture()
def client():
    app_server.app.config.update(TESTING=True)
    return app_server.app.test_client()


@pytest.fixture()
def drawing(tmp_path, monkeypatch):
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (2400, 0), (2400, 1800), (0, 1800)], close=True)
    msp.add_circle((1200, 900), 150)
    msp.add_text("F1", dxfattribs={"height": 120})
    path = tmp_path / "footing.dxf"
    doc.saveas(path)
    monkeypatch.setattr(app_server, "_preview_roots", lambda: (tmp_path,))
    app_server._PREVIEW_CACHE.clear()
    return path


def test_a_real_dxf_renders_to_svg(client, drawing):
    response = client.get("/preview/footing.dxf")
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.mimetype == "image/svg+xml"
    body = response.get_data(as_text=True)
    assert "<svg" in body
    assert "<path" in body or "<polyline" in body or "<circle" in body


def test_second_request_is_served_from_the_cache(client, drawing, monkeypatch):
    assert client.get("/preview/footing.dxf").status_code == 200

    def _must_not_render(_path):
        raise AssertionError("an unchanged drawing was rendered twice")

    monkeypatch.setattr(app_server, "_dxf_to_svg", _must_not_render)
    assert client.get("/preview/footing.dxf").status_code == 200


def test_a_corrupt_dxf_is_a_typed_500_not_a_crash(client, drawing):
    drawing.write_bytes(b"this is not a drawing")
    response = client.get("/preview/footing.dxf")
    assert response.status_code == 500
    assert response.get_json()["code"] == "RENDER_FAILED"


def test_an_oversized_dxf_is_refused(client, drawing, monkeypatch):
    monkeypatch.setattr(app_server, "_PREVIEW_MAX_BYTES", 10)
    response = client.get("/preview/footing.dxf")
    assert response.status_code == 413
    assert response.get_json()["code"] == "TOO_LARGE"


def test_svg_previews_cannot_run_script(client, drawing):
    for name in ("footing.dxf",):
        headers = client.get(f"/preview/{name}").headers
        assert "default-src 'none'" in headers["Content-Security-Policy"]
        assert headers["X-Content-Type-Options"] == "nosniff"
    (drawing.parent / "stored.svg").write_text("<svg/>", encoding="utf-8")
    headers = client.get("/preview/stored.svg").headers
    assert "default-src 'none'" in headers["Content-Security-Policy"]


def test_other_file_types_are_refused_without_a_disk_lookup(client, drawing):
    # Same answer whether or not the file exists: no existence oracle.
    (drawing.parent / "here.py").write_text("x = 1", encoding="utf-8")
    assert client.get("/preview/here.py").status_code == 415
    assert client.get("/preview/not-here.py").status_code == 415


def test_repository_relative_deliverable_stays_inside_output(client, tmp_path, monkeypatch):
    out = tmp_path / "output"
    out.mkdir()
    (out / "stored.svg").write_text("<svg/>")
    (tmp_path / "private.svg").write_text("<svg/>")
    monkeypatch.setattr(app_server, "BASE", tmp_path)
    monkeypatch.setattr(app_server, "ARTIFACT_ROOTS", (out,))
    assert client.get("/preview/output/stored.svg").status_code == 200
    assert client.get("/preview/private.svg").status_code == 404


def test_legacy_pdf_and_png_passthrough_kept(client, drawing):
    (drawing.parent / "report.pdf").write_bytes(b"%PDF-1.4")
    (drawing.parent / "sheet.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    assert client.get("/preview/report.pdf").mimetype == "application/pdf"
    assert client.get("/preview/sheet.png").mimetype == "image/png"
