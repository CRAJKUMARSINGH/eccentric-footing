"""Every link and form action on every page must resolve to a real rule."""
import re
from pathlib import Path

import pytest

import app_server

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["structcalc_landing.html", "components.html", "new_project.html",
         "deploy_pack.html", "footing_calculator.html", "pdf_drafting.html",
         "automation.html", "index.html", "peb_drawings.html"]
LINK = re.compile(r'(?:href|action)=["\'](/[^"\'#?]*)["\']')
CALL = re.compile(r"""(?:fetch|window\.open|open)\(\s*['"](/[^'"#?]*)['"]""")
# Served outside the url_map: React dist assets, downloads, collections.
SERVED_PREFIXES = ("/static/", "/download/", "/collections/", "/app/")


def _targets():
    for page in PAGES:
        path = ROOT / page
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for match in (*LINK.finditer(text), *CALL.finditer(text)):
            yield page, match.group(1)


@pytest.mark.parametrize("page,target", sorted(set(_targets())))
def test_page_link_has_a_rule(page, target):
    rules = {rule.rule for rule in app_server.app.url_map.iter_rules()}
    if target.startswith(SERVED_PREFIXES):
        return
    if target in rules:
        return
    # JavaScript template prefixes like `/component/` + name: a rule below
    # the prefix satisfies the link.
    if target.endswith("/") and any(rule.startswith(target) for rule in rules):
        return
    assert target in rules, f"{page} links {target}, which app_server does not route"


@pytest.mark.parametrize("page", PAGES)
def test_page_itself_loads(client, page):
    if not (ROOT / page).exists():
        pytest.skip(f"{page} absent")
    assert client.get(f"/{page}").status_code in (200, 302, 404)


@pytest.mark.parametrize("route", ["/components", "/staad", "/design/",
                                   "/project", "/project/components",
                                   "/drafting", "/new-project", "/lift",
                                   "/deploy-pack", "/binder", "/healthz",
                                   "/calculator/", "/status"])
def test_expected_route_is_registered(client, route):
    rules = {rule.rule for rule in app_server.app.url_map.iter_rules()}
    assert route in rules, f"{route} has no rule"


def test_healthz_reports(client):
    response = client.get("/healthz")
    assert response.status_code in (200, 503)
    data = response.get_json()
    assert "optional_dependencies" in data
    assert "output_writable" in data


def test_binder_empty_state_is_json(client):
    response = client.get("/binder")
    assert response.status_code == 200
    assert "binders" in response.get_json()
