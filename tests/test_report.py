"""Phase F - calculation report / binder.

Checks that ``design-projects/rajat-villa/jinalaya/report.py`` composes a deterministic Markdown report
from plain dicts (never crashing when the optional inputs are absent), renders
pipe tables, and converts the Markdown to a self-contained DESIGN.md-styled
HTML page that escapes untrusted cell text.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import building  # noqa: E402
import report  # noqa: E402


def test_markdown_has_all_sections_without_optional_inputs():
    md = report.build_report_markdown(building.default_brief())
    assert isinstance(md, str) and md
    for title in ("Project & basis", "Structural model", "Loads",
                  "Member schedules", "Foundation", "Summary & status"):
        assert title in md


def test_markdown_table_has_separator_and_values():
    rows = [{"member": "B1", "dl": 12.5, "ll": 4.0}]
    out = report.markdown_table(rows, ["member", "dl", "ll"])
    assert "|---|" in out
    assert "B1" in out
    assert "12.5" in out
    assert "4.0" in out


def test_report_markdown_is_deterministic():
    brief = building.default_brief()
    assert report.build_report_markdown(brief) == report.build_report_markdown(brief)


def test_html_is_self_contained_and_escapes_cell_text():
    rows = [{"note": "<script>alert(1)</script>"}]
    md = report.build_report_markdown(building.default_brief(), load_table=rows)
    doc = report.build_report_html(md)
    assert "<html" in doc
    assert "<table" in doc
    assert "#fafafa" in doc
    assert "<script>" not in doc


def test_write_report_writes_both_files(tmp_path):
    res = report.write_report(building.default_brief(), tmp_path)
    assert res["markdown"].exists()
    assert res["html"].exists()
    assert res["markdown"].name == "report.md"
    assert res["html"].name == "report.html"
