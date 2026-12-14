"""Example, edge-case and integration tests for ``footing_drafting`` (tasks 6.x).

The fixture reproduces the REAL RAJAT VILLA record set exactly as
``_generate_reports()`` leaves it: ``design_pad()`` for every FOOTINGS entry
plus FG2, then the strap-review ``ok_all`` downgrade.  On the real data only
FG2, FG4, FG5, FG6, FG7 and FG9 pass — FG1/FG3/FG8/FG10 are REVIEW (strap
anchorage/shear failures) and must appear as HOLD rows with no detail sheet.
"""
import contextlib
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

# Module-level skip guard (Req 6.1): the whole drafting feature is optional on
# ezdxf, so without it every test in this module skips cleanly.
ezdxf = pytest.importorskip("ezdxf")

import footing_drafting as fd
from scripts import generate_edge_footing_designs as generator

# All 10 groups pass since 2026-12-14: strap-endpoint pads carry the
# STRAP_ANCHOR_D_MIN = 0.80 m depth floor and strap_design caps stirrup
# spacing at 0.75·d, so every strap check (incl. anchorage + shear) passes
# and no footing is held.  Synthetic held records are still exercised by
# the edge-case tests below.
EXPECTED_PASSING = {"FG1", "FG2", "FG3", "FG4", "FG5", "FG6", "FG7", "FG8", "FG9", "FG10"}
EXPECTED_HELD: set = set()
BBS_HEADER_LABELS = 9  # len(fd.BBS_DXF_COLUMNS) header TEXT entities


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def rajat_records():
    """Real RAJAT design records after the strap-review ok_all downgrade.

    Mirrors ``_generate_reports()``: design_pad() for FOOTINGS + FG2, then
    ``checked_strap_rows`` and the ``strap_review`` ok_all=False downgrade.
    """
    pads = []
    with contextlib.redirect_stdout(io.StringIO()):
        for name, l, b, P1, WMx, WMy, pos in generator.FOOTINGS:
            pads.append(generator.design_pad(
                name, l, b, P1, WMx, WMy, pos, generator.STRAPS.get(name, [])))
        n2, l2, b2, P1_2, WMx2, WMy2, mode2 = generator.FG2
        pads.append(generator.design_pad(
            n2, l2, b2, P1_2, WMx2, WMy2, mode2, []))
    strap_results = generator.checked_strap_rows(pads)
    review = {row["source"] for row in strap_results
              if not row["ok_all"] or row.get("over")}
    for rec in pads:
        if rec["name"] in review:
            rec["ok_all"] = False
    return pads


@pytest.fixture(scope="module")
def dxf_run(rajat_records, tmp_path_factory):
    """One generate_all() run over the real records into a temp dir."""
    out = tmp_path_factory.mktemp("footing_dxf")
    report = fd.generate_all(rajat_records, out)
    return out / "DXF", report


def _closed_polylines(doc, layer):
    return [e for e in doc.modelspace().query("LWPOLYLINE")
            if e.dxf.layer == layer and e.closed]


def _texts(doc, layer=None):
    out = []
    for e in doc.modelspace():
        if e.dxftype() not in ("TEXT", "MTEXT"):
            continue
        if layer is not None and e.dxf.layer != layer:
            continue
        out.append(e.dxf.text)
    return out


# ---------------------------------------------------------------------------
# Task 6.1 — fixture smoke (covered implicitly by dxf_run)
# ---------------------------------------------------------------------------

def test_fixture_record_set_shape(rajat_records):
    """6.1 — the RAJAT fixture carries the real 10-record pass/hold pattern."""
    assert len(rajat_records) == 10
    passing = {r["name"] for r in rajat_records
               if r.get("ok_all") and not r.get("infeasible")}
    assert passing == EXPECTED_PASSING
    held = {r["name"] for r in rajat_records
            if not (r.get("ok_all") and not r.get("infeasible"))}
    assert held == EXPECTED_HELD
    # Every record carries the fields drafting consumes (pre-adaptation the
    # mesh counts live in nx/ny/spx/spy; _adapt_record bridges them).
    for rec in rajat_records:
        for field in ("name", "pos", "L", "B", "D", "xp", "yp",
                      "l", "b", "nx", "ny", "spx", "spy",
                      "ok_all", "infeasible"):
            assert field in rec, f"{rec.get('name')} missing {field}"


# ---------------------------------------------------------------------------
# Task 6.2 — example tests on the RAJAT record set
# ---------------------------------------------------------------------------

def test_layout_dxf_version_layers_and_counts(dxf_run):
    """6.2 — R2010, all LAYERS, 10 pad + 10 column closed LWPOLYLINEs,
    grid dimension text, strap rectangles."""
    dxf_dir, _report = dxf_run
    path = dxf_dir / "FOOTING_LAYOUT.dxf"
    assert path.is_file()
    doc = ezdxf.readfile(path)
    # ezdxf.new("R2010") writes the AC1024 version stamp.
    assert doc.dxfversion == "AC1024" and fd.DXF_VERSION == "R2010"
    assert doc.header.get("$INSUNITS") == 4  # millimetres

    layer_names = {lay.dxf.name for lay in doc.layers}
    assert set(fd.LAYERS) <= layer_names

    assert len(_closed_polylines(doc, "FOOT-PAD")) == 10
    assert len(_closed_polylines(doc, "FOOT-COL")) == 10
    # RAJAT strap map has 10 straps total (FG8/FG10 carry two each).
    assert len(_closed_polylines(doc, "FOOT-STRAP")) == 10

    # Grid lines with bubbles exist on GRID; overall dims 7620 / 12180 on DIMS.
    assert any(e.dxftype() == "CIRCLE" and e.dxf.layer == "GRID"
               for e in doc.modelspace())
    dim_texts = set(_texts(doc, "DIMS"))
    assert "7620" in dim_texts and "12180" in dim_texts


def test_detail_sheets_only_for_passing_groups(dxf_run):
    """6.2/3.1/3.4 — exactly the six passing groups get detail sheets, each
    stamped PASS and carrying X/Y mesh callouts."""
    dxf_dir, _ = dxf_run
    sheets = sorted(p.name for p in dxf_dir.glob("*_DETAIL.dxf"))
    assert sheets == sorted(f"{g}_DETAIL.dxf" for g in EXPECTED_PASSING)
    for name in EXPECTED_HELD:
        assert not (dxf_dir / f"{name}_DETAIL.dxf").exists()
    for sheet in sheets:
        doc = ezdxf.readfile(dxf_dir / sheet)
        group = sheet.split("_")[0]
        all_text = "\n".join(_texts(doc))
        assert f"{group} STATUS: PASS" in all_text
        assert "NOT FOR CONSTRUCTION ISSUE" in all_text
        assert f"{group}-X1" in all_text and f"{group}-Y1" in all_text


def test_bbs_csv_schema_rows_and_hold_members(dxf_run):
    """6.2/4.2/3.3 — CSV header, one row per BarItem, HOLD rows for held groups."""
    dxf_dir, report = dxf_run
    csv_path = dxf_dir / "FOOTING_BBS.csv"
    assert csv_path.is_file()
    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = list(reader)
    assert tuple(header) == fd.BBS_CSV_HEADER

    # Row count must equal the orchestrator's bar_row_count.
    assert len(rows) == report["bar_row_count"]

    by_group = {}
    for row in rows:
        by_group.setdefault(row[0], []).append(row)
    for held in EXPECTED_HELD:
        members = {r[1] for r in by_group[held]}
        assert members == {"HOLD"}, f"{held} should only have a HOLD row"
        assert by_group[held][0][2] == f"{held}-HOLD"
    for passed in EXPECTED_PASSING:
        members = {r[1] for r in by_group[passed]}
        assert {"X-MESH", "Y-MESH"} <= members


def test_bbs_csv_dxf_row_parity(dxf_run):
    """6.2/4.3 — BBS DXF carries the same row count as the CSV."""
    dxf_dir, report = dxf_run
    doc = ezdxf.readfile(dxf_dir / "FOOTING_BBS.dxf")
    table_texts = _texts(doc, "BBS-TABLE")
    n_rows = report["bar_row_count"]
    # One header label per column plus one TEXT entity per cell per row.
    assert len(table_texts) == (BBS_HEADER_LABELS
                                + n_rows * len(fd.BBS_DXF_COLUMNS))
    # Every CSV mark appears as a TEXT entity in the DXF table.
    with (dxf_dir / "FOOTING_BBS.csv").open(encoding="utf-8", newline="") as fh:
        marks = [r[2] for r in list(csv.reader(fh))[1:]]
    assert set(marks) <= set(table_texts)


def test_verification_report_fields(dxf_run):
    """6.2/7.3 — verification_report.json lists every output with status."""
    dxf_dir, _ = dxf_run
    report = json.loads((dxf_dir / "verification_report.json")
                        .read_text(encoding="utf-8"))
    assert report["status"] == "PASS"
    assert report["record_count"] == 10
    assert report["bar_row_count"] > 0
    assert report["dxf_dir"] == str(dxf_dir)
    names = {e["file"] for e in report["files"]}
    assert "FOOTING_LAYOUT.dxf" in names
    assert "FOOTING_BBS.csv" in names
    assert "FOOTING_BBS.dxf" in names
    for entry in report["files"]:
        assert entry["status"] == "PASS"
        assert entry["checks"].get("parse") == "ok" or "present" in entry["checks"]
    layout = next(e for e in report["files"]
                  if e["file"] == "FOOTING_LAYOUT.dxf")
    assert layout["entities"]["FOOT-PAD"]["closed_lwpolyline"] == 10
    assert layout["entities"]["FOOT-COL"]["closed_lwpolyline"] == 10


def test_all_outputs_inside_dxf_subfolder(dxf_run):
    """6.2/6.3 — every deliverable lives under <out>/DXF; no staged files."""
    dxf_dir, report = dxf_run
    assert dxf_dir.name.upper() == "DXF"
    for name in report["outputs"]:
        # report["outputs"] stores bare final filenames
        assert (dxf_dir / name).is_file()
    assert not list(dxf_dir.glob("*.tmp"))
    assert not list(dxf_dir.glob("*.tmpwrite"))


# ---------------------------------------------------------------------------
# Task 6.3 — edge cases
# ---------------------------------------------------------------------------

def test_boundary_projection_error_names_group_and_side(rajat_records):
    """6.3/2.2 — oversized boundary projection aborts with group + side."""
    rec = dict(next(r for r in rajat_records if r["name"] == "FG1"))
    rec["L"] = rec["L"] + 0.30  # boundary projection grows by 150 mm
    with pytest.raises(fd.BoundaryProjectionError) as excinfo:
        fd.pad_geometry(rec)
    err = excinfo.value
    assert err.group == "FG1"
    assert err.side == "x0"          # FG1 = node (0,0) corner, x-side first
    assert err.measured_mm == pytest.approx(200.0, abs=1.0)
    assert "FG1" in str(err) and "x0" in str(err)


def test_held_record_gets_no_sheet_but_hold_row(rajat_records, tmp_path):
    """6.3/3.3 — ok_all=False and infeasible records: no sheet, HOLD row."""
    base = dict(next(r for r in rajat_records if r["name"] == "FG4"))

    held = dict(base)
    held["ok_all"] = False
    sheet = tmp_path / "FG4_DETAIL.dxf"
    assert fd.write_detail_sheet(held, sheet) is None
    assert not sheet.exists()
    items = fd.bar_items([fd._adapt_record(held)])
    assert len(items) == 1
    assert items[0].member == "HOLD" and items[0].mark == "FG4-HOLD"

    infeasible = dict(base)
    infeasible["infeasible"] = True
    assert fd.write_detail_sheet(infeasible, tmp_path / "x.dxf") is None
    items = fd.bar_items([fd._adapt_record(infeasible)])
    assert [i.member for i in items] == ["HOLD"]


def test_geometryless_stub_becomes_hold_row_only(rajat_records, tmp_path):
    """6.3 — {'name','infeasible','pos'} stub: BBS HOLD row, not drawn."""
    fg2 = dict(next(r for r in rajat_records if r["name"] == "FG2"))
    stub = {"name": "FG5", "infeasible": True, "pos": "edge_x"}
    report = fd.generate_all([fg2, stub], tmp_path)
    assert report["status"] == "PASS"
    assert report["record_count"] == 1  # only the drawable record
    with (tmp_path / "DXF" / "FOOTING_BBS.csv").open(
            encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    hold = [r for r in rows[1:] if r[0] == "FG5"]
    assert len(hold) == 1
    assert hold[0][1] == "HOLD" and hold[0][2] == "FG5-HOLD"
    # Layout drew only the one real pad.
    doc = ezdxf.readfile(tmp_path / "DXF" / "FOOTING_LAYOUT.dxf")
    assert len(_closed_polylines(doc, "FOOT-PAD")) == 1


def test_missing_field_names_field_and_group(rajat_records, tmp_path):
    """6.3/5.2 — MissingDesignFieldError names the field and the group."""
    rec = {k: v for k, v in
           next(r for r in rajat_records if r["name"] == "FG2").items()
           if k != "B"}
    with pytest.raises(fd.MissingDesignFieldError) as excinfo:
        fd.generate_all([rec], tmp_path)
    err = excinfo.value
    assert err.group == "FG2"
    assert err.field == "B"
    assert "FG2" in str(err) and "'B'" in str(err)
    # Staged files cleaned up on the failure path.
    dxf_dir = tmp_path / "DXF"
    assert not list(dxf_dir.glob("*.tmp")) if dxf_dir.exists() else True


def test_ezdxf_absent_skips_drafting_but_completes_reports(
        tmp_path, monkeypatch):
    """6.3/6.1 — patched ezdxf ImportError: skip line, non-DXF outputs done."""
    monkeypatch.setattr(generator, "OUT_DIR", tmp_path)
    monkeypatch.setitem(sys.modules, "ezdxf", None)  # forces ImportError
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        generator._generate_reports()
    out = buf.getvalue()
    assert "DXF drafting skipped" in out
    assert "ezdxf" in out
    # Non-DXF deliverables are complete; no DXF folder was created.
    assert (tmp_path / "FOOTING_DESIGN_SUMMARY.html").is_file()
    assert (tmp_path / "edge_corner_summary.csv").is_file()
    assert (tmp_path / "STRAP_BEAM_DESIGN.html").is_file()
    assert (tmp_path / "STRAP_BEAM_DESIGN.csv").is_file()
    assert not (tmp_path / "DXF").exists()


def test_corrupted_staged_dxf_raises_and_cleans_up(
        rajat_records, tmp_path, monkeypatch):
    """6.3/7.2 — corrupt staged DXF -> DraftingVerificationError, no survivors."""
    def bad_layout(records, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(b"this is not a DXF file")
        return Path(path)

    monkeypatch.setattr(fd, "write_layout_dxf", bad_layout)
    with pytest.raises(fd.DraftingVerificationError) as excinfo:
        fd.generate_all(rajat_records[:2], tmp_path)
    err = excinfo.value
    assert err.file.name == "FOOTING_LAYOUT.dxf.tmp"
    assert "parse" in err.check
    dxf_dir = tmp_path / "DXF"
    assert not list(dxf_dir.glob("*.tmp"))       # staged set fully removed
    assert not list(dxf_dir.glob("*.dxf"))       # no final outputs either
    assert not (dxf_dir / "verification_report.json").exists()


# ---------------------------------------------------------------------------
# Task 6.4 — integration: _generate_reports() end-to-end in temp dirs
# ---------------------------------------------------------------------------

def _top_level_checksums(directory):
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(directory).iterdir()) if p.is_file()
    }


def test_generate_reports_integration_dxf_and_determinism(
        tmp_path, monkeypatch):
    """6.4/5.3 — _generate_reports() runs drafting once, after all records,
    into OUT_DIR/DXF; HTML/CSV outputs are byte-identical across runs."""
    run1, run2 = tmp_path / "run1", tmp_path / "run2"
    calls = []
    real_generate_all = fd.generate_all

    def spy(results, out_dir):
        calls.append((list(results), Path(out_dir), Path(generator.OUT_DIR)))
        return real_generate_all(results, out_dir)

    monkeypatch.setattr(fd, "generate_all", spy)
    for out in (run1, run2):
        monkeypatch.setattr(generator, "OUT_DIR", out)
        with contextlib.redirect_stdout(io.StringIO()):
            generator._generate_reports()

    # Drafting invoked exactly once per run, after all 10 records exist.
    assert len(calls) == 2
    assert [c[2] for c in calls] == [run1, run2]  # one call per run, in order
    for results, out_dir, out_root in calls:
        assert len(results) == 10
        assert out_dir.name.upper() == "DXF"
        # Drafting targets <OUT_DIR>/DXF for the run that invoked it.
        assert out_dir == out_root / "DXF"
        assert out_root in (run1, run2)
        for rec in results:
            assert {"name", "L", "B", "D", "ok_all", "infeasible",
                    "straps"} <= set(rec)

    # DXF deliverables exist in both runs.
    for out in (run1, run2):
        dxf_dir = out / "DXF"
        assert (dxf_dir / "FOOTING_LAYOUT.dxf").is_file()
        assert (dxf_dir / "FOOTING_BBS.csv").is_file()
        assert (dxf_dir / "FOOTING_BBS.dxf").is_file()
        assert (dxf_dir / "verification_report.json").is_file()
        assert len(list(dxf_dir.glob("*_DETAIL.dxf"))) == len(EXPECTED_PASSING)

    # HTML/CSV design outputs checksum-identical to the reference run.
    c1, c2 = _top_level_checksums(run1), _top_level_checksums(run2)
    assert c1.keys() == c2.keys()
    footing_names = {n for n in c1
                     if n.startswith("FG") or n in (
                         "FOOTING_DESIGN_SUMMARY.html",
                         "edge_corner_summary.csv",
                         "STRAP_BEAM_DESIGN.html",
                         "STRAP_BEAM_DESIGN.csv")}
    assert len(footing_names) >= 13
    for name in footing_names:
        assert c1[name] == c2[name], f"output changed between runs: {name}"
