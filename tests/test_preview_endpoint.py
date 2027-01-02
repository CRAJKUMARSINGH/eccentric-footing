"""Server-side DXF->SVG preview endpoint (patch-010 C2).

Covers ``/preview/<artifact>``: a DXF renders to SVG, path traversal is
rejected, and a missing artifact is a 404. The artifact root is redirected to a
private temp directory so no repository file is read.

Only this module is run in the task's targeted pytest invocation; the shared
``client`` fixture comes from ``tests/conftest.py``.
"""
from pathlib import Path

import ezdxf
import pytest

import app_server


def _write_dxf(directory: Path, name: str = "sample.dxf") -> Path:
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (100, 100))
    msp.add_circle((50, 50), 25)
    path = directory / name
    doc.saveas(str(path))
    return path


@pytest.fixture
def preview_root(tmp_path, monkeypatch):
    """Serve previews only from a private temp dir, so no repo file is read."""
    monkeypatch.setattr(app_server, "ARTIFACT_ROOTS", (tmp_path,))
    return tmp_path


def test_dxf_renders_to_svg(client, preview_root):
    _write_dxf(preview_root)
    response = client.get("/preview/sample.dxf")
    assert response.status_code == 200, response.data
    assert response.mimetype == "image/svg+xml"
    assert response.data.strip()
    assert b"<svg" in response.data


def test_path_traversal_is_rejected(client, preview_root):
    response = client.get("/preview/../../etc/passwd")
    assert response.status_code == 400
    assert b"<svg" not in response.data


def test_missing_artifact_is_404(client, preview_root):
    response = client.get("/preview/absent.dxf")
    assert response.status_code == 404
