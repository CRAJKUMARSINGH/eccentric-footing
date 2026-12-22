"""Cross-item coverage for the five expedited pending capabilities."""
from __future__ import annotations

import warnings
from pathlib import Path

import pytest

from struds import parser, pipeline
from struds.binder import pdfa
from struds.design import per_floor_loads
from struds.design.strap_footing import design_combined, design_strap
from struds.ir import transform

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "fixtures" / "rajat_villa.txt"


# ── ITEM 2: MILP optimiser wired into pipeline.run() ──────────────────────────
def _nodes():
    return transform(parser.parse(FIXTURE.read_text(encoding="utf-8")))


def test_opt_solve_picks_code_checked_candidate():
    from struds.opt import solve as opt_solve
    from struds.opt.checks_is456 import Candidate

    groups = [opt_solve.Group(id="SLAB-BAND-2000", max_span=2000, kind="SLAB",
                              load=10.0)]
    baseline = {"SLAB-BAND-2000": Candidate(
        group="SLAB-BAND-2000", thick=125, grade="M25", dia=12, spacing=150,
        span=2000, load=10.0)}
    sol = opt_solve.solve(groups, baseline, allow_thick_var=25,
                          allow_grade_up=False, seed=0)
    assert set(sol.picks) == {"SLAB-BAND-2000"}
    assert sol.steel_kg <= sol.baseline_kg * 1.5   # never wildly heavier
    assert sol.trace and "T" in sol.trace[0]


def test_pipeline_run_emits_binders_and_opt_report(tmp_path):
    nodes = _nodes()
    res = pipeline.run(nodes, "RV", "R2", "RAJAT VILLA test", "A. Singh",
                       tmp_path, codes=("A", "B"), pdfa="none")
    assert isinstance(res["sheets"], int) and res["sheets"] >= 3
    assert set(res["binders"]) == {"A", "B"}
    for code in ("A", "B"):
        assert Path(res["binders"][code]["binder"]).is_file()
        assert Path(res["binders"][code]["manifest"]).is_file()
    opt = res["optimisation"]
    assert opt["status"] in {"optimised", "skipped", "infeasible", "no-slabs",
                             "not-run"}
    if opt["status"] in {"optimised", "skipped", "infeasible"}:
        assert Path(opt["report"]).is_file()
        assert Path(opt["report"]).name == "OPTIMISATION.txt"
    if opt["status"] == "optimised":
        recs = {(r.type, r.scope) for r in res["registry"].records()}
        assert ("BBS_SUMMARY", "OPT") in recs


def test_pipeline_optimiser_failure_never_blocks(tmp_path, monkeypatch):
    import struds.pipeline as pl

    def boom(*a, **kw):
        raise RuntimeError("solver exploded")

    monkeypatch.setattr(pl, "slab_opt_inputs", boom)
    res = pipeline.run(_nodes(), "RV", "R3", "title", "A. Singh", tmp_path,
                       codes=("A",), pdfa="none")
    assert res["optimisation"]["status"] == "skipped"
    assert (tmp_path / "OPTIMISATION.txt").read_text(encoding="utf-8").startswith(
        "SLAB OPTIMISATION —")
    assert Path(res["binders"]["A"]["binder"]).is_file()


# ── ITEM 3: PDF/A ICC stub + graceful fallback ────────────────────────────────
def test_pdfa_ensure_icc_writes_stub():
    if pdfa.ICC.exists():
        pdfa.ICC.unlink()
    p = pdfa.ensure_icc()
    assert p == pdfa.ICC and p.is_file()
    # Profile is a minimal structurally-valid sRGB v2 ICC (not the old 128-byte
    # zero-filled stub), so size is > 128.  The header still carries 'mntr'.
    assert p.stat().st_size > 128
    assert b"mntr" in p.read_bytes()[:16]


def test_pdfa_convert_copies_through_without_ghostscript(tmp_path,
                                                         monkeypatch):
    src = tmp_path / "in.pdf"
    dst = tmp_path / "out.pdf"
    src.write_bytes(b"%PDF-1.4 stub")
    monkeypatch.setattr(pdfa.shutil, "which", lambda _n: None)
    out = pdfa.convert(src, dst)
    assert out == dst
    assert dst.read_bytes() == src.read_bytes()
    assert "ghostscript" in pdfa.LAST_NOTE


# ── ITEM 4: per-floor STAAD loads ─────────────────────────────────────────────
def test_extract_reactions_falls_back_with_warning(tmp_path):
    std = tmp_path / "model.std"
    std.write_text("SUPPORTS\n1 FIXED\nPRINT SUPPORT REACTION\n", encoding="utf-8")
    with pytest.warns(RuntimeWarning):
        rows = per_floor_loads.extract_support_reactions(std)
    assert rows["_source"] == "fallback-60/40-estimate"
    assert "C1" in rows and rows["C1"]["Pu"] > 0


def test_extract_reactions_parses_anl_table(tmp_path):
    std = tmp_path / "model.std"
    std.write_text("SUPPORTS\n1 FIXED\n", encoding="utf-8")
    anl = tmp_path / "model.ANL"
    anl.write_text(
        "COMBINATION 1.5(DL+LL)\n"
        "SUPPORT REACTIONS\n"
        "JOINT FX FY FZ MX MY MZ\n"
        "3 -0.00 694.227 0.0 7.33 5.81 0.0\n"
        "7 0.00 1250.567 0.0 6.61 35.50 0.0\n",
        encoding="utf-8")
    rows = per_floor_loads.extract_support_reactions(std)
    assert rows["3"]["Pu"] == pytest.approx(694.227)
    assert rows["3"]["Mx"] == pytest.approx(7.33)
    assert rows["3"]["My"] == pytest.approx(5.81)
    assert rows["7"]["Pu"] == pytest.approx(1250.567)
    assert rows["3"]["combo"] == "1.5(DL+LL)"


def test_rajat_floor_loads_are_struds_verified():
    data = per_floor_loads.floor_loads_for_rajat()
    assert set(data["groups"]) == {"A", "B", "C", "D", "E"}
    assert data["groups"]["A"]["Pu_kN"] == pytest.approx(1019.858)
    assert data["groups"]["B"]["Pu_kN"] == pytest.approx(1917.451)
    assert data["groups"]["E"]["Pu_kN"] == pytest.approx(1628.669)
    assert data["gf_ff_split"] is None
    assert "not a 60/40 percentage estimate" in data["load_basis"]


def test_root_design_data_uses_verified_floor_loads():
    import importlib.util

    root = REPO / "design_data.py"
    spec = importlib.util.spec_from_file_location("dd_check", root)
    mod = importlib.util.module_from_spec(spec)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        spec.loader.exec_module(mod)
    assert mod.GROUPS["A"]["GF"]["Pu_kN"] == pytest.approx(1019.858)
    # FF no longer applies a 0.60 factor — same verified total, flagged as such.
    assert mod.GROUPS["A"]["FF"]["Pu_kN"] == pytest.approx(
        mod.GROUPS["A"]["GF"]["Pu_kN"])
    assert "NOT a 60/40 percentage estimate" in mod.LOAD_BASIS_NOTE


# ── ITEM 5: combined footing replaces the FG9→FG2 strap ──────────────────────
def test_combined_footing_beats_long_strap():
    res = design_combined(
        P1_kN=1079.369, P2_kN=1611.517,
        col1_b=230, col1_l=450, col2_b=300, col2_l=450,
        span_cc_mm=12180, sbc_kPa=300.0)
    assert res["arrangement"] == "COMBINED"
    assert res["L"] > 12180                     # covers both columns
    assert res["B"] >= 300 + 2 * 50
    assert 0 < res["q_avg"] <= 300.0 + 25.0    # self-weight keeps it near SBC
    assert "T" in res["bars_long"]

    strap = design_strap("FG9", "FG2", "y", 12180, 1079.369, 612, 35.684, 230)
    assert "REVIEW" in strap.status            # long-span strap stays flagged


def test_tutorial16_script_writes_report(tmp_path, capsys):
    src = REPO / "docs" / "tutorial_16_test" / "combined_footing_FG2_FG9.py"
    if not src.is_file():
        pytest.skip("tutorial script not present")
    # Run a tmp copy so the report lands outside the repo tree.
    script = tmp_path / src.name
    script.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    ns = {"__name__": "__main__", "__file__": str(script)}
    exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), ns)
    printed = capsys.readouterr().out
    assert "uniform pressure" in printed
    out = tmp_path / "combined_FG2_FG9_result.txt"
    text = out.read_text(encoding="utf-8")
    assert "COMBINED FOOTING" in text
    assert "NOT a construction document" in text


# ── ITEM 1: web endpoint ───────────────────────────────────────────────────────
def test_api_column_biaxial_endpoint():
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from struds.web.app import app

    client = TestClient(app)
    body = {"Pu_kN": 1019.858, "Mux_kNm": 7.33, "Muy_kNm": 5.814,
            "b_mm": 230, "h_mm": 300, "n_bars": 6, "bar_dia": 16}
    r = client.post("/api/column/biaxial", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True and "alpha_n" in data and "Puz_kN" in data

    bad = dict(body, Pu_kN=99999.0)
    assert client.post("/api/column/biaxial", json=bad).status_code == 422
