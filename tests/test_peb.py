import json, pytest
from peb.schema import validate
from peb.generator import build_std, wind_pressure, geometry
from peb.aggregate import parse_reactions
from peb.run import main
from peb.drawings import all_sheets, write_exports


def test_wind_pressure():
    p = validate({})
    assert wind_pressure(p)["pz"] == pytest.approx(0.6 * 39**2 / 1000, abs=1e-3)


def test_geometry_rise():
    p = validate({"span": 20, "roof_slope_deg": 10})
    assert geometry(p)["rise"] == pytest.approx(1.7633, abs=1e-3)


def test_validation_rejects():
    with pytest.raises(ValueError):
        validate({"span": 2})
    with pytest.raises(ValueError):
        validate({"column": "NOPE"})
    with pytest.raises(ValueError):
        validate({"bogus": 1})


def test_deterministic_std():
    assert build_std(validate({})) == build_std(validate({}))
    assert "PERFORM ANALYSIS" in build_std(validate({}))


def test_crane_mandatory():
    with pytest.raises(ValueError):
        validate({"crane": {"capacity_kn": 0}})
    s = build_std(validate({}))
    assert "CRANE VERTICAL (EOT)" in s and "CRANE SURGE" in s


def test_seismic_ah():
    from peb.generator import seismic
    e = seismic(validate({"eave_height": 8}))
    assert e["sa_g"] == 2.5 and e["ah"] == pytest.approx(0.16 / 2 / 3 * 2.5, abs=1e-4)
    assert e["base_shear_kn"] > 0
    assert "SEISMIC EL +X" in build_std(validate({}))


def test_is800_combinations():
    from peb.generator import combinations
    names = [n for n, _ in combinations()]
    assert len(names) == len(set(names)) == 17
    assert "0.9DL+1.5EL-" in names and "1.2(DL+LL+CL+WL2)" in names
    std = build_std(validate({}))
    assert "LOAD COMB 12 1.5(DL+WL1)" in std


def test_parse_reactions():
    assert parse_reactions("   1   1  2.5  30.0  0.0 0 0 0")[0]["fy"] == 30.0


def test_dry_run_layout(tmp_path):
    out = tmp_path / "o"
    assert main(["--input", "peb/example_input.json", "--out", str(out), "--dry-run"]) == 0
    assert (out / "02_model" / "PEB1.std").exists()
    rep = json.loads((out / "05_report" / "results.json").read_text())
    assert rep["status"] == "dry-run"
    first = (out / "02_model" / "PEB1.std").read_bytes()
    main(["--input", "peb/example_input.json", "--out", str(out), "--dry-run"])
    assert first == (out / "02_model" / "PEB1.std").read_bytes()


def test_bad_input_exit(tmp_path):
    f = tmp_path / "b.json"; f.write_text('{"span": 1}')
    assert main(["--input", str(f), "--out", str(tmp_path / "o"), "--dry-run"]) == 2


def test_asce_code():
    from peb.generator import combinations, seismic
    p = validate({"design_code": "ASCE", "loads": {"wind_vb": 40}})
    assert wind_pressure(p)["pz"] == pytest.approx(0.613 * 0.85 * 1600 / 1000, abs=1e-3)
    assert seismic(p)["ah"] == pytest.approx(0.4 / 3, abs=1e-4)
    assert "1.2D+1.6L" in [n for n, _ in combinations("ASCE")]
    assert "ASCE 7" in build_std(p)
    with pytest.raises(ValueError):
        validate({"design_code": "EN"})


def test_flat_csv_and_json_roundtrip(tmp_path):
    from peb.schema import load_file, flat_template
    c = tmp_path / "s.csv"
    c.write_text("key,value\n# note\nspan,30\nloads.wind_vb,44\ndesign_code,ASCE\ncrane.capacity_kn,\n")
    p = load_file(str(c))
    assert (p.span, p.loads.wind_vb, p.design_code, p.crane.capacity_kn) == (30, 44, "ASCE", 100.0)
    j = tmp_path / "s.json"
    j.write_text(json.dumps(flat_template()))
    assert load_file(str(j)).span == 24.0


def test_write_template(tmp_path):
    t = tmp_path / "t.csv"
    assert main(["--write-template", str(t)]) == 0
    assert main(["--input", str(t), "--out", str(tmp_path / "o"), "--dry-run"]) == 0


def test_optimizer_picks_lightest_passing():
    from peb.optimize import optimize
    r = optimize(validate({}))
    assert r["n_candidates"] == 5 * 5 * 3 * 4
    passing = [x for x in r["ranked"] if x["passed"]]
    assert r["best"]["passed"] and r["best"]["steel_kg"] == min(x["steel_kg"] for x in passing)
    assert r["ranked"][0] is r["best"] and r["ranked"][0]["rank"] == 1
    assert "SIMPLIFIED" in r["disclaimer"]


def test_optimizer_deterministic_and_limit():
    from peb.optimize import optimize
    a = optimize(validate({}))["best"]["name"]
    assert a == optimize(validate({}))["best"]["name"]
    tight = optimize(validate({"optimization": {"utilization_limit": 0.05}}))
    assert tight["n_passing"] == 0 and not tight["best"]["passed"]


def test_optimize_cli_outputs(tmp_path):
    out = tmp_path / "o"
    assert main(["--input", "peb/example_input.json", "--out", str(out), "--optimize", "--dry-run"]) == 0
    d = out / "06_optimization"
    best = json.loads((d / "best.json").read_text())
    assert (d / "candidates_ranked.csv").exists() and (d / f"best_{best['name']}.std").exists()
    assert "SIMPLIFIED" in best["disclaimer"]


def test_samples_all(tmp_path):
    from peb import samples
    rows = samples.run_all(str(tmp_path))
    assert len(rows) == 15 and len({r["key"] for r in rows}) == 15
    assert all(12 <= r["span"] <= 40 for r in rows)
    assert sum(1 for r in rows if r["crane"]) >= 4 and all(r["passed"] for r in rows)
    assert all((tmp_path / r["key"] / "06_optimization" / "best.json").exists() for r in rows)
    doc = tmp_path / "doc.md"
    samples.write_doc(rows, str(doc))
    t = doc.read_text()
    assert "ILLUSTRATIVE" in t and t.count("\n| ") >= 16


def test_staad_inputs_export(tmp_path):
    from peb import staad_inputs
    n = len(staad_inputs.collect_inputs())
    assert n == 16  # 15 portfolio samples + the example input
    idx = staad_inputs.export(out=str(tmp_path))
    assert idx["n_projects"] == n and idx["n_errors"] == 0
    assert (tmp_path / "INDEX.md").exists() and (tmp_path / "INDEX.json").exists()
    std = (tmp_path / "s01_warehouse.std").read_text()
    assert std.startswith("STAAD PLANE s01_warehouse") and "PERFORM ANALYSIS" in std


def test_staad_inputs_cli(tmp_path):
    from peb.staad_inputs import main as si_main
    assert si_main(["--out", str(tmp_path)]) == 0
    assert (tmp_path / "PEB1.std").exists() and (tmp_path / "INDEX.md").exists()


def test_drawing_sheets_are_screening_svg():
    from peb.drawing_catalog import CORE, CATALOG, resolve_selection
    p = validate({})
    sheets = all_sheets(p)
    chosen, _skipped, _unknown = resolve_selection(p, "all")
    assert {s["slug"] for s in sheets} == {d.slug for d in chosen}
    assert len(sheets) == len({s["slug"] for s in sheets}) <= len(CATALOG)
    assert len(CORE) <= len(sheets)
    assert all(s["svg"].startswith("<svg") and "VERIFY IN STAAD" in s["svg"] for s in sheets)
    assert any(s["slug"] == "sheet_register" for s in sheets)
    assert any(s["title"].startswith(f"Sheet {i:02d} of {len(sheets):02d}")
               for i, s in enumerate(sheets, 1))


def test_drawing_selection_all_adds_optional_sheets():
    from peb.drawing_catalog import resolve_selection
    p = validate({"span": 40, "crane": {"capacity_kn": 100, "bracket_height": 7}})
    chosen, skipped, unknown = resolve_selection(p, "all")
    assert not unknown and any(d.slug == "crane_runway" for d in chosen)
    core_only, _s, _u = resolve_selection(validate({}), "core")
    assert len(chosen) > len(core_only)
    small = validate({"crane": {"capacity_kn": 10}})
    _sel, skipped_small, _unk = resolve_selection(small, "all")
    assert any(row["slug"] == "crane_runway" for row in skipped_small)


def test_foundation_layout_marks_undesignable_nodes(monkeypatch):
    from peb import foundation as bridge
    from peb import drawings as dr

    def boom(_p, *_a, **_k):
        raise ImportError("struds.api missing")

    monkeypatch.setattr(bridge, "design_footings_for_peb", boom)
    svg = dr.foundation_layout(validate({}))
    assert svg.startswith("<svg") and "VERIFY IN STAAD" in svg
    assert "not designed" in svg and "no design returned" in svg
    assert 'stroke-dasharray="4,3"' in svg


def test_footing_detail_defaults_to_governing_node(monkeypatch):
    from types import SimpleNamespace as NS

    from peb import foundation as bridge
    from peb import drawings as dr

    def fake(_p, *_a, **_k):
        loads = [NS(node=1, N_kN=100.0), NS(node=2, N_kN=300.0)]
        results = [
            NS(B=1800.0, L=1800.0, D=400.0,
               pressure=NS(q_max_kpa=120.0, q_min_kpa=40.0, contact_fraction=1.0,
                           status="FULL"),
               shear=NS(one_way_ok=True, punching_ok=True, v_ed_one_way=10.0,
                        v_rd_one_way=20.0, v_ed_punch=30.0, v_rd_punch=40.0),
               rebar=NS(As_x_mm2=500.0, As_y_mm2=500.0, bar_suggestion="T12@150"),
               iterations=2, strap_recommended=False, warnings=[]),
            NS(B=2200.0, L=2200.0, D=450.0,
               pressure=NS(q_max_kpa=400.0, q_min_kpa=10.0, contact_fraction=0.9,
                           status="PARTIAL"),
               shear=NS(one_way_ok=True, punching_ok=False, v_ed_one_way=15.0,
                        v_rd_one_way=25.0, v_ed_punch=60.0, v_rd_punch=50.0),
               rebar=NS(As_x_mm2=700.0, As_y_mm2=700.0, bar_suggestion="T16@150"),
               iterations=3, strap_recommended=True, warnings=["kern exceeded"]),
        ]
        return {"support_loads": loads, "results": results, "errors": []}

    monkeypatch.setattr(bridge, "design_footings_for_peb", fake)
    svg = dr.footing_detail(validate({}))
    assert "F2" in svg and "Footing Detail" in svg
    assert "qmax 400 kPa" in svg and "punching" in svg and "FAIL" in svg
    bare = dr.footing_detail(validate({}), node=1)
    assert "qmax 120 kPa" in bare


def test_drawing_receipt_records_selection_and_skips(tmp_path):
    import json as _json

    from peb.drawing_receipt import canonical, digest, record
    from peb.drawing_catalog import CORE

    p = validate({"crane": {"capacity_kn": 10}})
    manifest = canonical(p, "all")
    assert manifest["count"] >= len(CORE)
    assert any(row["slug"] == "crane_runway" for row in manifest["skipped"])
    assert digest(manifest).startswith("sha256:")
    run = tmp_path / "run"
    run.mkdir()
    (run / "receipt.json").write_text(_json.dumps({"run_id": "x"}), encoding="utf-8")
    assert record(str(run), p, "all")["selection"] == "all"
    saved = _json.loads((run / "receipt.json").read_text(encoding="utf-8"))
    assert saved["drawings"]["manifest_digest"].startswith("sha256:")


def test_drawing_exports_pdf_and_dxf(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("ezdxf")
    idx = write_exports(validate({}), str(tmp_path))
    expect = len(all_sheets(validate({}), "core"))
    assert idx["errors"] == {}
    assert len(idx["svg_files"]) == len(idx["dxf_files"]) == expect
    assert (tmp_path / idx["pdf"]).read_bytes().startswith(b"%PDF")
    assert b"EOF" in (tmp_path / idx["dxf_files"][0]["file"]).read_bytes()


def test_run_writes_drawing_set(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("ezdxf")
    out = tmp_path / "o"
    assert main(["--input", "peb/example_input.json", "--out", str(out), "--dry-run"]) == 0
    d = out / "07_drawings"
    assert (d / "drawing_index.json").exists()
    assert len(list(d.glob("*.svg"))) == len(all_sheets(validate({}), "core"))
    assert (d / "PEB1_DRAWINGS.pdf").exists()
    assert len(list(d.glob("*.dxf"))) == len(all_sheets(validate({}), "core"))


def test_peb_drawings_api(client):
    response = client.get("/api/peb/drawings/PEB1")
    assert response.status_code == 200
    data = response.get_json()
    assert data["n_sheets"] == len(all_sheets(validate({}))) and "VERIFY" in data["warning"]
    assert client.get("/peb/drawings").status_code == 200
    pytest.importorskip("pymupdf")
    pdf = client.get("/api/peb/drawings/PEB1.pdf")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")


def test_peb_optimize_api(client):
    response = client.get("/api/peb/optimize/PEB1")
    assert response.status_code == 200
    data = response.get_json()
    assert data["n_candidates"] == len(data["ranked"]) > 0
    assert data["n_passing"] == sum(1 for r in data["ranked"] if r["passed"])
    assert data["ranked"][0]["rank"] == 1
    assert "utilization" in data["best"] and data["best"]["name"] == data["ranked"][0]["name"]
    assert "SIMPLIFIED" in data["disclaimer"]
    csv = client.get("/api/peb/optimize/PEB1.csv")
    assert csv.status_code == 200 and csv.data.startswith(b"rank,")
    assert client.get("/api/peb/optimize/nope").status_code == 404



def test_bridge_checks_and_staadfile():
    from peb.bridge import as_staad_file, check_std
    assert check_std(build_std(validate({}))) == []
    assert check_std("STAAD PLANE X\n") != []
    f = as_staad_file(validate({}))
    if f is not None:
        assert f.filename == "PEB1.std" and f.as_dict()["text"].startswith("STAAD PLANE")


def test_std_lines_within_staad_72_char_limit():
    """STAAD.Pro CONNECT splits lines > ~79 chars and aborts JOINT COORDINATES."""
    std = build_std(validate({}))
    assert all(len(ln) <= 72 for ln in std.splitlines()), [
        (i + 1, len(ln), ln) for i, ln in enumerate(std.splitlines()) if len(ln) > 72
    ]


def test_parse_multiline_staad_anl_reactions_and_forces():
    from peb.aggregate import parse_anl_diagnostics, parse_member_forces
    sample = """
   SUPPORT REACTIONS -UNIT KN   METE    STRUCTURE TYPE = PLANE
   -----------------
 JOINT  LOAD   FORCE-X   FORCE-Y   FORCE-Z     MOM-X     MOM-Y     MOM Z
      1    1      9.05     30.71      0.00      0.00      0.00      0.00
          13    -68.86   -111.53      0.00      0.00      0.00      0.00
      5    1     -9.05     30.71      0.00      0.00      0.00      0.00
          13     20.11     45.10      0.00      0.00      0.00      0.00
   MEMBER END FORCES    STRUCTURE TYPE = PLANE
  MEMBER  LOAD  JT     AXIAL   SHEAR-Y  SHEAR-Z   TORSION     MOM-Y      MOM-Z
      1    1     1     30.71     -9.05     0.00      0.00      0.00       0.00
                 6    -24.71      9.05     0.00      0.00      0.00     -45.27
          13     1   -111.53     68.86     0.00      0.00      0.00       0.00
                 6    116.93    -60.65     0.00      0.00      0.00     323.79
      2   13     2     80.00     50.00     0.00      0.00      0.00     200.00
                 3    -80.00    -50.00     0.00      0.00      0.00      40.00
   *********** END OF THE STAAD.Pro RUN ***********
"""
    rx = parse_reactions(sample)
    assert len(rx) == 4
    assert min(r["fy"] for r in rx) == pytest.approx(-111.53)
    mf = parse_member_forces(sample)
    assert len(mf) == 6
    assert max(abs(m["mom_z"]) for m in mf) == pytest.approx(323.79)
    diag = parse_anl_diagnostics(sample)
    assert diag["completed"] and diag["n_errors"] == 0


def test_hold_register_never_fakes_missing_inputs(tmp_path):
    from peb.checks import evaluate_holds
    out = tmp_path / "o"
    assert main(["--input", "peb/example_input.json", "--out", str(out), "--dry-run"]) == 0
    reg = json.loads((out / "05_report" / "hold_register.json").read_text())
    # example_input.json now has foundation defaults and signoff → REVIEW-READY
    assert reg["issue_status"] in ("REVIEW-READY", "SCREENING-ONLY")
    assert reg["holds"]["staad_verification"]["status"] == "OPEN_STAAD_PENDING"
    # Foundation uses defaults → OPEN_ENGINEER_SIGNOFF (not faked clear, not OPEN_INPUT_MISSING)
    sf = reg["holds"]["soil_foundation"]["status"]
    assert sf in ("OPEN_ENGINEER_SIGNOFF", "OPEN_INPUT_MISSING", "OPEN_FAIL")
    assert (out / "05_report" / "HOLD_REGISTER.md").exists()
    idx = json.loads((out / "07_drawings" / "drawing_index.json").read_text())
    assert idx["issue_status"] in ("REVIEW-READY", "SCREENING-ONLY")
    assert idx["hold_register_file"] == "05_report/hold_register.json"
    # Standalone evaluate_holds without STAAD dir still stays honest (not FOR-CONSTRUCTION)
    assert evaluate_holds(validate({}))["issue_status"] in ("SCREENING-ONLY", "REVIEW-READY")


def test_hold_register_promotes_only_when_verified_and_signed(tmp_path):
    from peb.checks import evaluate_holds
    res = tmp_path / "04_staad_results"
    res.mkdir()
    (res / "PEB1.ANL").write_text("""
   SUPPORT REACTIONS -UNIT KN   METE    STRUCTURE TYPE = PLANE
      1    1      9.05     30.71      0.00      0.00      0.00      0.00
          11     10.00    120.00      0.00      0.00      0.00      0.00
          13    -12.00    -20.00      0.00      0.00      0.00      0.00
      5    1     -9.05     30.71      0.00      0.00      0.00      0.00
          11    -10.00    120.00      0.00      0.00      0.00      0.00
          13     12.00     30.00      0.00      0.00      0.00      0.00
   MEMBER END FORCES    STRUCTURE TYPE = PLANE
      1   11     1    120.00     10.00     0.00      0.00      0.00       0.00
                 6   -120.00    -10.00     0.00      0.00      0.00      80.00
      2   11     2     40.00     50.00     0.00      0.00      0.00      90.00
                 3    -40.00    -50.00     0.00      0.00      0.00      40.00
   *********** END OF THE STAAD.Pro RUN ***********
""", encoding="utf-8")
    base = {
        "foundation": {
            "sbc_kpa": 200.0,
            "sbc_basis": "net",
            "founding_depth_m": 1.8,
            "source_ref": "GEO-2026-01",
            "verified": True,
        },
        "connection": {
            "bolt_dia_mm": 24, "bolt_grade": "8.8", "bolt_type": "bearing",
            "anchor_dia_mm": 24, "anchor_grade": "8.8", "anchor_embed_mm": 600.0,
            "n_anchor_bolts": 4, "base_plate_thk_mm": 25.0, "end_plate_thk_mm": 22.0,
            "weld_size_mm": 6.0, "weld_type": "butt",
            "knee_bolt_rows": 4, "ridge_bolt_rows": 3,
        },
    }
    p_unsigned = validate(base)
    r1 = evaluate_holds(p_unsigned, str(tmp_path))
    assert r1["holds"]["staad_verification"]["status"] == "CLEARED"
    assert r1["holds"]["soil_foundation"]["status"] == "CLEARED"
    assert r1["issue_status"] == "REVIEW-READY"
    assert not r1["signed_off"]

    signoff = {"engineer": "A. Engineer", "licence": "PE-1234", "date": "2026-12-22",
               "status": "PE"}
    p_signed = validate({**base, "signoff": signoff})
    r2 = evaluate_holds(p_signed, str(tmp_path))
    # fabrication hold clears when signed + no fails (butt weld, IS808 sections)
    assert r2["signed_off"]
    # issue_status is FOR-CONSTRUCTION when all holds clear AND signed
    assert r2["issue_status"] == "FOR-CONSTRUCTION"
    assert r2["open_holds"] == []
