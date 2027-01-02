"""patch 012 (patch 010 §C5.1/§C5.2) — the route-coverage gate.

The safe half of §C5.2. §C5.2's ``test_no_legacy_html_served`` may only land
*with* the §C5.3 deletion commit (it fails while legacy pages are still served
on purpose), so it is deliberately absent. What is asserted here passes today
and keeps passing after that deletion:

* every SPA nav entry in ``src/pages/Shell.jsx`` resolves to a ``<Route>`` in
  ``src/main.jsx`` (the SPA renders what its own nav advertises);
* the SPA nav and the React router agree, both directions;
* every legacy escape hatch in the shell resolves to a registered Flask rule;
* ``/app/`` serves the built shell, and the §C2 ``/preview`` endpoint is real
  and degrades with a typed code when ``ezdxf`` is absent.

This is the machine half of ``docs/migration-parity.md``.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import app_server

ROOT = Path(__file__).resolve().parent.parent
SHELL = ROOT / "src" / "pages" / "Shell.jsx"
MAIN = ROOT / "src" / "main.jsx"
PARITY_DOC = ROOT / "docs" / "migration-parity.md"

# Served outside the url_map: React dist assets, downloads, collections.
SERVED_PREFIXES = ("/static/", "/download/", "/collections/", "/app/")


def _array_literal(text: str, name: str) -> str:
    """The ``[...]`` literal assigned to ``const NAME =``, brackets balanced."""
    start = text.index(f"{name} = [") + len(f"{name} = ")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "[":
            depth += 1
        elif text[i] == "]":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise AssertionError(f"{name} array literal is unterminated")


def _shell_routes() -> list[str]:
    block = _array_literal(SHELL.read_text("utf-8"), "ROUTES")
    return re.findall(r"\[['\"]([^'\"]+)['\"]", block)


def _shell_legacy() -> list[str]:
    block = _array_literal(SHELL.read_text("utf-8"), "LEGACY")
    return re.findall(r"['\"](/[^'\"]+)['\"]", block)


def _react_routes() -> list[str]:
    return re.findall(r'<Route\s+path="([^"]+)"', MAIN.read_text("utf-8"))


def _rules() -> set[str]:
    return {rule.rule for rule in app_server.app.url_map.iter_rules()}


# --------------------------------------------------------------- nav ↔ router

@pytest.mark.parametrize("route", _shell_routes())
def test_every_nav_route_has_a_react_page(route):
    assert route in _react_routes(), (
        f"Shell nav '{route}' has no <Route> in main.jsx — the SPA would 404")


@pytest.mark.parametrize("route", _react_routes())
def test_every_react_page_is_reachable_from_nav(route):
    assert route in _shell_routes(), (
        f"main.jsx renders '{route}' but the shell nav never links it")


def test_nav_and_router_agree():
    assert set(_shell_routes()) == set(_react_routes())


# ------------------------------------------------------------- legacy escapes

@pytest.mark.parametrize("href", _shell_legacy())
def test_every_legacy_link_has_a_server_rule(href):
    assert href in _rules(), (
        f"Shell legacy link '{href}' is not routed by app_server")


# ---------------------------------------------------------------- the surface

def test_app_prefix_serves_the_spa(client):
    response = client.get("/app/")
    assert response.status_code in (200, 503)
    if response.status_code == 200:
        # dist/ is gitignored, so on a fresh clone (and in the Python CI jobs)
        # the server answers 200 with its "not built yet" page instead of the
        # shell. Both are correct; anything else is not. (patch 012b)
        assert (b'id="root"' in response.data
                or b"not built yet" in response.data)


def test_preview_route_is_registered():
    assert "/preview/<path:artifact>" in _rules()


# ------------------------------------------------------------------ /preview

def test_preview_unknown_artifact_is_typed_404(client, monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "_preview_roots", lambda: (tmp_path,))
    response = client.get("/preview/nope/missing.dxf")
    assert response.status_code == 404
    assert response.get_json()["code"] == "NOT_FOUND"


def test_preview_unsupported_type_is_typed_415(client, monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "_preview_roots", lambda: (tmp_path,))
    (tmp_path / "a.txt").write_bytes(b"text")
    response = client.get("/preview/a.txt")
    assert response.status_code == 415
    assert response.get_json()["code"] == "UNSUPPORTED"


def test_preview_streams_a_stored_svg(client, monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "_preview_roots", lambda: (tmp_path,))
    (tmp_path / "sheet.svg").write_text("<svg/>", encoding="utf-8")
    response = client.get("/preview/sheet.svg")
    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"


def test_preview_degrades_typed_when_dxf_engine_absent(client, monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "_preview_roots", lambda: (tmp_path,))
    (tmp_path / "plan.dxf").write_bytes(b"0\nSECTION\n0\nEOF\n")
    app_server._PREVIEW_CACHE.clear()

    def _missing(_path):
        raise ImportError("No module named 'ezdxf'")

    monkeypatch.setattr(app_server, "_dxf_to_svg", _missing)
    response = client.get("/preview/plan.dxf")
    assert response.status_code == 503
    assert response.get_json()["code"] == "EZ_DXF_UNAVAILABLE"


def test_preview_refuses_path_traversal(client, monkeypatch, tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "secret.dxf").write_bytes(b"0\nEOF\n")
    monkeypatch.setattr(app_server, "_preview_roots", lambda: (root,))
    response = client.get("/preview/../secret.dxf")
    assert response.status_code in (400, 404)


# ------------------------------------------------------------------ the doc

def test_parity_doc_covers_every_legacy_surface():
    assert PARITY_DOC.exists(), "docs/migration-parity.md is missing (C5.1)"
    text = PARITY_DOC.read_text(encoding="utf-8")
    for page in ("structcalc_landing.html", "components.html", "new_project.html",
                 "new_building.html", "ecc_console.html", "peb_drawings.html",
                 "pdf_drafting.html", "deploy_pack.html", "footing_calculator.html"):
        assert page in text, f"{page} absent from docs/migration-parity.md"


def test_build_uses_app_absolute_assets_for_deep_links():
    # Relative ./assets paths resolve under /app/peb/ on a direct deep link.
    import json
    package = json.loads((ROOT / "package.json").read_text())
    assert "--base=./" not in package["scripts"]["build"]
    config = (ROOT / "vite.config.js").read_text()
    assert "command === 'build' ? '/app/' : '/'" in config
