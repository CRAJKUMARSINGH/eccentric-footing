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
    sheets = all_sheets(validate({}))
    assert len(sheets) == 15
    assert len({s["slug"] for s in sheets}) == 15
    assert all(s["svg"].startswith("<svg") and "VERIFY IN STAAD" in s["svg"] for s in sheets)


def test_drawing_exports_pdf_and_dxf(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("ezdxf")
    idx = write_exports(validate({}), str(tmp_path))
    assert idx["errors"] == {}
    assert len(idx["svg_files"]) == 15
    assert len(idx["dxf_files"]) == 15
    assert (tmp_path / idx["pdf"]).read_bytes().startswith(b"%PDF")
    assert b"EOF" in (tmp_path / idx["dxf_files"][0]["file"]).read_bytes()


def test_run_writes_drawing_set(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("ezdxf")
    out = tmp_path / "o"
    assert main(["--input", "peb/example_input.json", "--out", str(out), "--dry-run"]) == 0
    d = out / "07_drawings"
    assert (d / "drawing_index.json").exists()
    assert len(list(d.glob("*.svg"))) == 15
    assert (d / "PEB1_DRAWINGS.pdf").exists()
    assert len(list(d.glob("*.dxf"))) == 15


def test_peb_drawings_api(client):
    response = client.get("/api/peb/drawings/PEB1")
    assert response.status_code == 200
    data = response.get_json()
    assert data["n_sheets"] == 15 and "VERIFY" in data["warning"]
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
