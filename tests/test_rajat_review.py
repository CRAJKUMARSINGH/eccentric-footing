"""Acceptance tests for the Rajat (rjly) review system — CODE-JUNCTION ven.txt
imitation applied to the RAJAT VILLA footing package. Read-only: the review
never writes into ``RAJAT VILLA``; verdict artefacts are written under
``Rajat/04_review``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
RAJAT = REPO / "Rajat"
sys.path.insert(0, str(RAJAT / "src"))

from rjly.io import reader                 # noqa: E402
from rjly.review import rules as rules_mod # noqa: E402
from rjly.review.decide import decide      # noqa: E402
import rjly as _pkg                        # noqa: F401  (version import check)


CFG = {
    "fg_count": 10,
    "strap_rows": 10,
    "aspect_max": 2.0,
    "min_contact": 2.0 / 3.0,
    "assumed_front_setback_mm": 1300,
    "gross_sbc_kpa": 250 + 18.0 * 1.8,
}


@pytest.fixture(scope="module")
def ir():
    return reader.build_ir()


@pytest.fixture(scope="module")
def battery(ir):
    out = []
    for rid in sorted(rules_mod.REGISTRY):
        out.extend(rules_mod.REGISTRY[rid](ir, CFG))
    return out


def test_every_fg_maps_to_a_node_and_a_role(ir):
    assert len(ir["geometry"]["fg_nodes"]) == 10
    assert set(ir["geometry"]["roles"]) == {f"FG{i}" for i in range(1, 11)}
    assert ir["geometry"]["interior"] == ["FG2", "FG9"]
    assert ir["geometry"]["boundary_count"] == 8


def test_the_diagonal_straps_are_detected(ir):
    diag = [t for t in ir["geometry"]["topology"] if not t["aligned"]]
    assert {t["strap"] for t in diag} == {"FG4->FG2", "FG5->FG2",
                                         "FG6->FG2", "FG7->FG2"}
    by = {t["strap"]: t for t in diag}
    assert by["FG4->FG2"]["dist_mm"] == pytest.approx(5568, abs=5)
    assert by["FG6->FG2"]["dist_mm"] > 8900


def test_aligned_straps_match_their_node_distances(ir):
    aligned = [t for t in ir["geometry"]["topology"] if t["aligned"]]
    assert {t["strap"] for t in aligned} == {"FG1->FG4", "FG3->FG5",
                                            "FG8->FG6", "FG8->FG9",
                                            "FG10->FG7", "FG10->FG9"}
    for t in aligned:
        assert t["dist_mm"] in (3810, 4060)


def test_pads_and_straps_are_ingested(ir):
    assert len(ir["pads"]) == 10
    assert len(ir["straps"]) == 10


def test_interior_pads_stay_inside_the_plot_margin(ir):
    for fg, proj in ir["interior_projections"].items():
        assert proj["projection_past_grid_mm"] <= proj["available_plot_margin_mm"]
    fg2 = ir["interior_projections"]["FG2"]
    fg9 = ir["interior_projections"]["FG9"]
    assert fg2["projection_past_grid_mm"] == pytest.approx(1297.5, abs=5)
    assert fg2["projection_past_grid_mm"] <= 1300          # released front set-back
    assert fg9["projection_past_grid_mm"] == pytest.approx(1122.5, abs=5)
    assert fg9["projection_past_grid_mm"] <= 2820 - 1300   # residual rear margin


def test_historical_pads_exceed_confirmed_depth(ir):
    depth = ir["basis"]["founding_depth_mm"]
    assert depth == 750
    assert sum(d > depth for d in ir["basis"]["reference"]["pad_depths_mm"]) == 8


def test_rules_battery_runs_clean_and_flags_the_diagonals(ir, battery):
    ids = {f.rule_id for f in battery}
    # rules that fire on this package
    assert {"R-GEO-002", "R-SRC-002", "R-LOD-001", "R-COL-001",
            "R-RCC-003", "R-FND-004"} <= ids
    # rules that pass silently must not raise CRITICALs
    for rid in ("R-GEO-001", "R-FND-001", "R-FND-002", "R-FND-003",
                "R-GEO-003", "R-RCC-001", "R-REP-001"):
        assert not [f for f in battery
                    if f.rule_id == rid and f.severity == "CRITICAL"]
    diag = [f for f in battery if f.rule_id == "R-GEO-002"]
    assert len(diag) == 4
    assert all(f.severity == "CRITICAL" for f in diag)
    void = [f for f in battery
            if f.rule_id == "R-RCC-003" and f.severity == "MINOR"]
    assert len(void) == 1 and void[0].location == "10 straps"


def test_verdict_is_reject_with_the_diagonal_gate(ir, battery):
    verdict = decide(battery, 0.9)
    assert verdict["verdict"] == "REJECT"
    assert "R-GEO-002" in verdict["gates_tripped"]
    # R-SRC-002 was downgraded MAJOR -> MINOR (04_review/fds_cds_decode.md:
    # RAJATD.fds/.cds are decoded STRUDWIN TLV), so it is no longer blocking.
    assert {"R-LOD-001", "R-COL-001"} <= set(verdict["blocking_rules"])
    assert "R-SRC-002" not in verdict["blocking_rules"]
    src = [f for f in battery if f.rule_id == "R-SRC-002"]
    assert src and all(f.severity == "MINOR" for f in src)


def test_low_confidence_is_a_gate_battery(battery):
    verdict = decide(battery, 0.5)
    assert "PARSE_CONF" in verdict["gates_tripped"]


def test_version_module_refuses_to_hand_back_rev_zero(tmp_path):
    from rjly import version
    frozen = tmp_path / "RAJT0.REV.json"
    frozen.write_text("{}", encoding="utf-8")
    frozen.chmod(0o444)
    with pytest.raises(FileExistsError):
        version.stem(0, tmp_path)
    assert version.stem(3, tmp_path) == "RAJT3"


def test_cli_review_emits_the_verdict_artefacts(tmp_path, monkeypatch):
    sys.path.insert(0, str(RAJAT))
    import rjly_cli as cli  # noqa: E402  (Rajat/rjly_cli.py)
    monkeypatch.setattr(cli, "BASE", tmp_path)
    verdict = cli.cmd_review()
    rev = tmp_path / "04_review" / "RAJT0.REV.json"
    assert rev.exists()
    assert json.loads(rev.read_text(encoding="utf-8"))["verdict"] == verdict["verdict"]
    md = (tmp_path / "04_review" / "RAJT0.REV.md").read_text(encoding="utf-8")
    assert "R-GEO-002" in md
