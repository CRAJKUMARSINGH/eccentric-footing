import json, pytest
from peb.schema import validate
from peb.generator import build_std, wind_pressure, geometry
from peb.aggregate import parse_reactions
from peb.run import main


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

