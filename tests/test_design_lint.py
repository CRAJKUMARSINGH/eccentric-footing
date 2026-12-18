"""Offline tests for the DESIGN.md UI guardrail (``tools/design_lint.py``).

Covers the token reader (palette + corner radius straight from DESIGN.md), each
drift code, the HTML-entity false positive that the first cut tripped on, and
the ratchet baseline that lets the check land without first migrating all 134
pieces of pre-existing drift.
"""
from __future__ import annotations

from tools import design_lint as dl


# --------------------------------------------------------------- token reader

def test_palette_and_radius_come_from_design_md():
    palette, max_radius = dl.tokens()
    assert len(palette) >= 15                # the PlanetScale colour set
    assert "#f35815" in palette              # primary orange
    assert "#fafafa" in palette              # canvas
    assert max_radius == 2.0                 # rounded.xs, square corners


# ------------------------------------------------------------------ drift codes

def _scan(tmp_path, body: str):
    f = tmp_path / "page.html"
    f.write_text(body, encoding="utf-8")
    return dl.scan_file(f, dl.tokens()[0], dl.tokens()[1])


def test_off_palette_colour_is_d01(tmp_path):
    codes = {v["code"] for v in _scan(tmp_path, "a{color:#123456}")}
    assert codes == {"D01"}


def test_legacy_colour_is_d02(tmp_path):
    out = _scan(tmp_path, "a{color:#bf4b2a}")   # retired rajat orange
    assert [v["code"] for v in out] == ["D02"]


def test_html_numeric_entity_is_not_a_colour(tmp_path):
    # &#8862; once tripped D01 as the phantom hex #8862.
    assert _scan(tmp_path, "<span>&#8862;</span>") == []


def test_radius_beyond_the_token_is_d03(tmp_path):
    assert [v["code"] for v in _scan(tmp_path, "a{border-radius:8px}")] == ["D03"]
    assert _scan(tmp_path, "a{border-radius:2px}") == []       # at the token
    assert _scan(tmp_path, "a{border-radius:50%}") == []       # a circle, allowed


def test_shadow_is_d04_except_the_field_hint(tmp_path):
    assert [v["code"] for v in _scan(tmp_path, "a{box-shadow:0 2px 4px #000}")] == ["D04"]
    assert _scan(tmp_path, "a{box-shadow:none}") == []
    assert _scan(tmp_path, "a{box-shadow:0 1px 2px rgba(0,0,0,.1)}") == []


def test_gradient_is_d05(tmp_path):
    body = "a{background:linear-gradient(#fff,#000)}"
    assert [v["code"] for v in _scan(tmp_path, body)] == ["D05"]


def test_non_monospace_typeface_is_d06(tmp_path):
    assert [v["code"] for v in _scan(tmp_path, "a{font-family:Inter,sans-serif}")] == ["D06"]
    assert _scan(tmp_path, "a{font-family:ui-monospace,monospace}") == []


# ------------------------------------------------------------------- ratchet

def _result(path, code, detail):
    return {"files": [{"path": path, "status": "drift",
                       "violations": [{"code": code, "line": 1, "detail": detail}]}]}


def test_baseline_counts_known_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BASELINE", tmp_path / "base.json")
    old = _result("a.html", "D01", "off-palette colour #111111 — not in DESIGN.md")
    dl._write_baseline(old)
    assert dl._load_baseline() == dl._counts(old)


def test_baseline_flags_only_new_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BASELINE", tmp_path / "base.json")
    old = _result("a.html", "D01", "off-palette colour #111111 — not in DESIGN.md")
    dl._write_baseline(old)
    base = dl._load_baseline()
    # unchanged -> no regression
    assert not (dl._counts(old) - base)
    # a brand-new off-palette colour -> exactly one regression
    new = _result("a.html", "D01", "off-palette colour #222222 — not in DESIGN.md")
    assert sum((dl._counts(new) - base).values()) == 1


def test_baseline_clears_as_surfaces_are_migrated(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BASELINE", tmp_path / "base.json")
    dl._write_baseline(_result("a.html", "D01", "x"))
    base = dl._load_baseline()
    clean = {"files": [{"path": "a.html", "status": "ok", "violations": []}]}
    assert sum((base - dl._counts(clean)).values()) == 1      # one burned down


# -------------------------------------------------------- repo integrity

def test_repo_is_at_or_below_the_baseline():
    """The committed tree must not carry drift the baseline does not know."""
    r = dl.review(with_baseline=True)
    assert r["regressions"] == 0, r["new"]
    assert r["status"] in {"CLEAN", "BASELINED"}
