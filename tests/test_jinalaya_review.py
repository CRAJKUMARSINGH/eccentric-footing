"""Offline tests for the Jinalaya review/revision layer.

Covers revise2 (practical sizes + deck hardening), review_enrich (steel
corrections, footing screen, grid drift) and the jinly_lint design-coverage
check that exposed the FC/FYMAIN gap for members 333-335. Real-artifact
tests skip cleanly when the Jinalaya decks are not present.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)


# ------------------------------------------------------------------ revise2

def test_round_up_m_is_25mm_and_never_below_target():
    import revise2
    assert revise2.round_up_m(0.0) == 0.0
    assert revise2.round_up_m(0.531) == 0.55
    assert revise2.round_up_m(0.957) == 0.975
    assert revise2.round_up_m(0.392) == 0.4
    assert revise2.round_up_m(0.5) == 0.5          # already practical
    assert revise2.round_up_m(0.501) == 0.525


def test_harden_deck_adds_service_reactions_and_canonicalizes():
    import revise2
    deck = "\n".join([
        "MEMBER INCIDENCES",
        "1 1 2",
        "START GROUP DEFINITION",
        "FLOOR",
        "_A 1",
        "END GROUP DEFINITION",
        "PERFORM ANALYSIS",
        "LOAD LIST 3",
        "PRINT SUPPORT REACTION ALL",
        "LOAD COMB 3 1.5(DL+LL)",
        "FC 25000 MEMB 1 TO 162 245 TO 332",
        "DESIGN BEAM 1 TO 335",
        "FINISH",
    ]) + "\n"
    out, notes = revise2.harden_deck(deck)
    assert "MEMBER INCIDENCE\n" in out and "MEMBER INCIDENCES" not in out
    assert re_line(out, "FLOOR GROUP")
    assert "LOAD COMBINATION 3" in out and "LOAD COMB 3" not in out
    assert "LOAD LIST 1 2\nPRINT SUPPORT REACTION ALL" in out
    assert "245 TO 335" in out and "245 TO 332" not in out
    joined = " | ".join(notes)
    assert "MEMBER INCIDENCE" in joined and "FLOOR GROUP" in joined


def re_line(text: str, needle: str) -> bool:
    return any(ln.strip() == needle for ln in text.splitlines())


# ------------------------------------------------------------ review enrich

def test_steel_corrections_quantify_deficit_bars():
    import review_enrich as re_
    report = {"columns": [
        {"member": 7, "steel_pct": 0.37, "b_mm": 300.0, "d_mm": 450.0,
         "main_bars": {"count": 4, "dia": 16.0}},
        {"member": 8, "steel_pct": 1.2, "b_mm": 300.0, "d_mm": 450.0,
         "main_bars": {"count": 8, "dia": 16.0}},
        {"member": 9, "steel_pct": 0.4},
    ], "beams": [
        {"member": 90, "cover_mm": 25.0, "d_mm": 400.0},
        {"member": 91, "cover_mm": 40.0, "d_mm": 400.0},
    ]}
    out = re_.steel_corrections(report)
    row = out["columns"][0]
    assert row["member"] == 7
    required = 0.008 * 300 * 450
    assert row["required_mm2"] == round(required)
    provided = 4 * re_.bar_area_mm2(16.0)
    assert row["provided_mm2"] == round(provided)
    assert row["deficit_mm2"] == round(required - provided)
    assert row["add_bars_count"] == pytest.approx(
        -(-(required - provided) // re_.bar_area_mm2(16.0)))
    assert row["bar_options"]                 # diameter escalation offered
    unparsed = [c for c in out["columns"] if c["member"] == 9]
    assert len(out["columns"]) == 2            # 1.2 % column passes
    assert unparsed and unparsed[0]["section_mm"] is None
    assert "re-check" in unparsed[0]["note"]
    assert out["beam_cover"]["members"] == 1
    assert out["beam_cover"]["required_mm"] == 30.0


def test_footing_screen_bounds_required_sbc():
    import review_enrich as re_
    corr = {"footing_schedule": [
        {"type": "F1", "L_mm": 762.0, "B_mm": 762.0, "D_mm": 203.0},
        {"type": "F8", "L_mm": 2438.0, "B_mm": 2819.0, "D_mm": 610.0},
    ]}
    report = {"reactions": [
        {"load": 3, "fy": 1100.0},      # worst, service = 1000 kN
        {"load": 3, "fy": 220.0},
    ]}
    out = re_.footing_screen(report, corr)
    assert out["available"] is True
    assert out["worst_service_reaction_kN"] == 1000.0
    by_type = {r["type"]: r for r in out["rows"]}
    f1 = by_type["F1"]
    area = 0.762 * 0.762
    pad = 25.0 * 0.203 * area
    assert f1["required_sbc_kpa_under_worst_reaction"] == round(
        (1000.0 + pad) / area)
    f8 = by_type["F8"]
    assert f8["required_sbc_kpa_under_worst_reaction"] < f1[
        "required_sbc_kpa_under_worst_reaction"]
    assert out["min_required_sbc_kpa"] == f8[
        "required_sbc_kpa_under_worst_reaction"]


def test_grid_findings_report_only_mismatched_bays():
    import review_enrich as re_
    corr = {"bay_correlation_V_vs_X": [
        {"grid": "1-2", "drawing_m": 4.267, "std_m": 4.275, "delta_m": 0.008,
         "ok": True},
        {"grid": "5-6", "drawing_m": 4.267, "std_m": 3.65, "delta_m": -0.617,
         "ok": False},
    ]}
    out = re_.grid_findings(corr)
    assert len(out) == 1 and "5-6" in out[0] and "-0.617" in out[0]


# ---------------------------------------------------------------- lint layer

JINLY0 = JIN / "jinly0.std"
JINLY2 = JIN / "jinly2.std"


@pytest.mark.skipif(not JINLY0.exists(), reason="jinly0.std not present")
def test_design_lists_see_continuation_lines_and_the_fc_gap():
    import jinly_lint as lint
    text = JINLY0.read_text(encoding="utf-8", errors="replace")
    dl = lint.design_lists(text)
    assert 333 in dl["design_beam"]             # continuation line is read
    assert 333 not in dl["fc"] and 333 not in dl["fymain"]   # the jinly0 gap
    assert dl["design_beam"] & dl["fc"]         # and the bulk is covered


@pytest.mark.skipif(not JINLY2.exists(), reason="jinly2.std not present")
def test_jinly2_closes_the_gap_and_carries_service_reactions():
    text = JINLY2.read_text(encoding="utf-8", errors="replace")
    assert "MEMBER INCIDENCES" not in text
    assert "245 TO 335" in text and "245 TO 332" not in text
    assert "LOAD LIST 1 2" in text
    assert "LOAD COMBINATION" in text


@pytest.mark.skipif(not JINLY2.exists(), reason="jinly2.std not present")
def test_jinly2_rounded_sizes_are_practical():
    text = JINLY2.read_text(encoding="utf-8", errors="replace")
    import jinalaya as jl
    import revise2
    props = jl.member_properties(text)
    for m in (38, 44, 53, 58, 59, 63, 65, 164, 165):
        yd, zd = props[m]
        assert abs(yd * 1000 % 25) < 1e-6, (m, yd)
        assert abs(zd * 1000 % 25) < 1e-6, (m, zd)
        assert (yd, zd) != (0.45, 0.825) and (yd, zd) != (0.35, 0.35)


# --------------------------------------------------------------- review runner

def test_overall_status_rolls_verdict_and_lint():
    import review_runner as rr
    assert rr.overall_status("NOT OK", {"status": "PASS", "checks": []}) == "NOT OK"
    assert rr.overall_status("OK", {"status": "FAIL", "checks": []}) == "NOT OK"
    warned = {"status": "PASS", "checks": [{"severity": "WARN"}]}
    assert rr.overall_status("OK", warned) == "CONDITIONAL"
    assert rr.overall_status("CONDITIONAL", {"status": "PASS", "checks": []}) == "CONDITIONAL"
    assert rr.overall_status("OK", {"status": "PASS", "checks": []}) == "OK"


def test_review_runner_sequences_the_spine_without_touching_the_repo(
        monkeypatch, tmp_path):
    """One command, one artefact — orchestration only, no analysis, no writes
    outside the output stem."""
    import review_runner as rr

    monkeypatch.setattr(rr, "BASE", tmp_path)
    monkeypatch.setattr(rr, "dr", types.SimpleNamespace(
        verdict=lambda a, **k: {"status": "OK", "counts": {"FAIL": 0, "WARN": 0},
                                "blocking_members": [], "required_actions": []},
        compare=lambda **k: {"counts": {"changed": 0}}))
    monkeypatch.setattr(rr, "lint_mod", types.SimpleNamespace(
        err_report=lambda v: None,
        lint=lambda v: {"version": v, "status": "PASS", "checks": []}))
    monkeypatch.setattr(rr, "en", types.SimpleNamespace(
        enrich=lambda: {"required_actions": ["do x"]}))
    monkeypatch.setattr(rr.jl, "current_version", lambda: 2)

    out = rr.review()
    assert out["status"] == "OK"
    assert out["version"] == 2
    assert out["required_actions"] == ["do x"]
    assert out["artefacts"]["enriched"] == "jinly_verdict_enriched.json"
    assert (tmp_path / "jinly_review.json").exists()
    assert (tmp_path / "jinly_review.md").exists()


# ------------------------------------------------------------- deck pre-flight

def _good_deck() -> str:
    return "\n".join([
        "STAAD SPACE JINLY",
        "JOINT COORDINATES",
        "1 0 0 0; 2 4 0 0",
        "MEMBER INCIDENCES",
        "1 1 2",
        "SUPPORTS",
        "1 2 FIXED",
        "FINISH",
    ]) + "\n"


def test_deck_preflight_accepts_well_formed_deck():
    import jinly_lint as lint_mod
    out = lint_mod.deck_preflight(_good_deck())
    assert out["ok"] is True
    assert out["issues"] == []
    assert out["counts"] == {"joints": 2, "members": 1, "supports": 2}


def test_deck_preflight_rejects_missing_header():
    import jinly_lint as lint_mod
    bad = _good_deck().replace("STAAD SPACE JINLY\n", "")
    out = lint_mod.deck_preflight(bad)
    assert out["ok"] is False
    assert any("STAAD SPACE" in i for i in out["issues"])


def test_deck_preflight_rejects_zero_members():
    import jinly_lint as lint_mod
    bad = "\n".join([
        "STAAD SPACE JINLY",
        "JOINT COORDINATES",
        "1 0 0 0; 2 4 0 0",
        "SUPPORTS",
        "1 2 FIXED",
        "FINISH",
    ]) + "\n"
    out = lint_mod.deck_preflight(bad)
    assert out["ok"] is False
    assert any("no members" in i for i in out["issues"])


def test_deck_preflight_rejects_dangling_member_nodes():
    import jinly_lint as lint_mod
    bad = _good_deck().replace("1 1 2", "1 1 99")
    out = lint_mod.deck_preflight(bad)
    assert out["ok"] is False
    assert any("undefined nodes" in i for i in out["issues"])


def test_deck_preflight_rejects_undefined_support_nodes():
    import jinly_lint as lint_mod
    bad = _good_deck().replace("1 2 FIXED", "1 98 FIXED")
    out = lint_mod.deck_preflight(bad)
    assert out["ok"] is False
    assert any("supports reference undefined nodes" in i for i in out["issues"])


def test_deck_preflight_accepts_singular_incidence_header():
    import jinly_lint as lint_mod
    deck = _good_deck().replace("MEMBER INCIDENCES", "MEMBER INCIDENCE")
    out = lint_mod.deck_preflight(deck)
    assert out["ok"] is True
