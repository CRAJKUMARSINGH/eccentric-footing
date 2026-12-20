"""End-force parsing and per-mark reduction."""
import json

import pytest

import staad_actions as act

SAMPLE = """MEMBER END FORCES

   44   1  12.5  -180.0  3.0  0.0  0.0  95.0
   44   2  11.0  -210.0  2.0  0.0  0.0  61.0
   45   1   8.0  -140.0  1.0  0.0  0.0  44.0

JOINT DISPLACEMENT
"""


def test_reduces_to_magnitudes():
    forces = act.parse_end_forces(SAMPLE, govern="envelope")
    assert forces[44]["Pu_kN"] == 210.0
    assert forces[44]["Mu_kNm"] == 95.0
    assert forces[44]["Vu_kN"] == 12.5


def test_aggregates_per_mark_and_reports_missing():
    forces = act.parse_end_forces(SAMPLE, govern="envelope")
    result = act.aggregate(forces, {"SW-1": [44, 45], "SW-2": [99]})
    assert result["actions"]["SW-1"]["Pu_kN"] == 210.0
    assert "SW-2" not in result["actions"]
    assert result["missing_members"] == [99]


def test_cli_writes_actions(tmp_path):
    out = tmp_path / "run.out"
    out.write_text(SAMPLE, encoding="utf-8")
    mark_map = tmp_path / "map.json"
    mark_map.write_text(json.dumps({"SW-1": [44, 45]}), encoding="utf-8")
    assert act.main(["--out", str(out), "--map", str(mark_map),
                     "--allow-proposed", "-o", str(tmp_path)]) == 0
    assert json.loads((tmp_path / "actions.json").read_text())["SW-1"]["Vu_kN"] == 12.5


def test_parse_columns_rejects_a_missing_axis():
    with pytest.raises(SystemExit):
        act.parse_columns("FX,FZ,MX")


def test_parse_columns_rejects_an_unknown_label():
    with pytest.raises(SystemExit):
        act.parse_columns("FX,FY,FZ,MX,MY,MZ,QQ")


def test_alternate_layout_reads_the_declared_positions():
    text = ("MEMBER END FORCES\n"
            "   44   1  -180.0  12.5  3.0  95.0  0.0  0.0\n"
            "JOINT DISPLACEMENT\n")
    forces = act.parse_end_forces(text, act.parse_columns("FY,FX,FZ,MZ,MY,MX"))
    assert forces[44]["Pu_kN"] == 180.0
    assert forces[44]["Vu_kN"] == 12.5
    assert forces[44]["Mu_kNm"] == 95.0


def test_sample_rows_names_the_values():
    lines = act.sample_rows(SAMPLE)
    assert lines[0].startswith("layout:")
    assert "member 44" in lines[1]
    assert "FY=" in lines[1]


def test_governing_case_keeps_one_consistent_row():
    text = ("MEMBER END FORCES\n"
            "   44   1  90.0  -180.0  0.0  0.0  0.0  20.0\n"
            "   44   2   8.0  -140.0  0.0  0.0  0.0  95.0\n"
            "JOINT DISPLACEMENT\n")
    forces = act.parse_end_forces(text, govern="moment")
    assert forces[44]["Mu_kNm"] == 95.0
    assert forces[44]["Vu_kN"] == 8.0        # from case 2, not the max of both
    assert forces[44]["case"] == 2


def test_envelope_still_mixes_cases():
    text = ("MEMBER END FORCES\n"
            "   44   1  90.0  -180.0  0.0  0.0  0.0  20.0\n"
            "   44   2   8.0  -140.0  0.0  0.0  0.0  95.0\n")
    forces = act.parse_end_forces(text, govern="envelope")
    assert forces[44]["Vu_kN"] == 90.0 and forces[44]["Mu_kNm"] == 95.0


def test_unconfirmed_map_is_refused(tmp_path):
    out = tmp_path / "run.out"
    out.write_text(SAMPLE, encoding="utf-8")
    mark_map = tmp_path / "map.json"
    mark_map.write_text(json.dumps({"SW-1": [44]}), encoding="utf-8")
    assert act.main(["--out", str(out), "--map", str(mark_map),
                     "--require-confirmed", "-o", str(tmp_path)]) == 2


def test_allow_proposed_proceeds_with_a_warning(tmp_path, capsys):
    out = tmp_path / "run.out"
    out.write_text(SAMPLE, encoding="utf-8")
    mark_map = tmp_path / "map.json"
    mark_map.write_text(json.dumps({"SW-1": [44]}), encoding="utf-8")
    assert act.main(["--out", str(out), "--map", str(mark_map),
                     "--allow-proposed", "-o", str(tmp_path)]) == 0
    assert "UNCONFIRMED" in capsys.readouterr().err


def test_edited_map_is_refused_then_allowed(tmp_path):
    out = tmp_path / "run.out"
    out.write_text(SAMPLE, encoding="utf-8")
    mark_map = tmp_path / "map.json"
    mark_map.write_text(json.dumps({"_meta": {"confirmed": True, "sha256": "deadbeef"},
                                    "marks": {"SW-1": {"members": [44]}}}),
                        encoding="utf-8")
    assert act.main(["--out", str(out), "--map", str(mark_map),
                     "-o", str(tmp_path)]) == 2
    assert act.main(["--out", str(out), "--map", str(mark_map),
                     "--allow-edited", "-o", str(tmp_path)]) == 0


def test_auto_governs_shear_on_a_short_lever_arm():
    text = ("MEMBER END FORCES\n"
            "   44   1  95.0  -60.0  0.0  0.0  0.0  30.0\n"
            "JOINT DISPLACEMENT\n")
    reductions = {g: act.parse_end_forces(text, govern=g)
                  for g in ("moment", "shear", "axial", "envelope")}
    result = act.aggregate_auto(reductions, {"SW-1": [44]})
    assert result["actions"]["SW-1"]["govern"] == "shear"


def test_auto_governs_axial_on_a_heavy_wall():
    text = ("MEMBER END FORCES\n"
            "   44   1   10.0  -400.0  0.0  0.0  0.0  60.0\n")
    reductions = {g: act.parse_end_forces(text, govern=g)
                  for g in ("moment", "shear", "axial", "envelope")}
    assert act.aggregate_auto(reductions, {"SW-1": [44]})["actions"]["SW-1"]["govern"] == "axial"
