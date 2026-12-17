"""Positive + negative fixtures for the Part D rule catalog (VEN.txt H)."""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.jinly.review.rules import REGISTRY, Finding

CFG = {"seismic": {"zone_factor": 0.16, "drift_limit": 0.004,
                   "importance_i": 1.5, "response_factor": 5.0},
       "materials": {"fck": 25},
       "loads": {"ll_congregation_kNm2": 5.0},
       "foundation": {"sbc": None}}


def base_ir():
    return {
        "job": {"id": "T", "rev": 0, "jurisdiction": "Test"},
        "codes": {"concrete": {"fck": 25}, "steel": {"fy": 500},
                  "design_code": "IS456:2000",
                  "seismic": {"z": 0.16, "i": 1.5, "r": 5.0}},
        "geometry": {"units": "M", "roof_rl": 10.0,
                     "nodes": [{"id": 1, "x": 0, "y": 0, "z": 0},
                               {"id": 2, "x": 4, "y": 0, "z": 0},
                               {"id": 3, "x": 0, "y": 0, "z": 4},
                               {"id": 4, "x": 4, "y": 0, "z": 4}],
                     "members": [{"id": 1, "i": 1, "j": 2, "length": 4.0,
                                  "dx": 4, "dy": 0, "dz": 0, "y_top": 0},
                                 {"id": 2, "i": 1, "j": 3, "length": 4.0,
                                  "dx": 0, "dy": 0, "dz": 4, "y_top": 0}],
                     "supports": [{"joint": 1, "type": "FIXED"}],
                     "groups": [], "slabs": []},
        "loads": {"cases": [{"id": 1, "type": "DEAD", "title": "DL",
                             "assignments": []},
                            {"id": 2, "type": "LIVE", "title": "LL",
                             "assignments": []},
                            {"id": 3, "type": "EQ", "title": "EQ",
                             "assignments": []}],
                  "combinations": [{"id": 1, "desc": "1.2DL+1.6LL",
                                    "factors": {1: 1.2, 2: 1.6, 3: 1.0}}],
                  "assignments": []},
        "sections": {"1": {"YD": 0.4, "ZD": 0.3}, "2": {"YD": 0.4, "ZD": 0.3}},
        "checks": {},
        "design": {"beams": [1], "columns": []},
        "provenance": {"confidence": {"geometry": 1.0, "loads": 1.0,
                                      "codes": 1.0}, "unbound_fields": []},
    }


def run(rule_id, ir, cfg=CFG):
    return REGISTRY[rule_id](ir, cfg)


# ---- R-EQ-001 zone ----
def test_r_eq_001_negative_clean():
    assert run("R-EQ-001", base_ir()) == []

def test_r_eq_001_positive_absent():
    ir = base_ir(); ir["codes"]["seismic"]["z"] = None
    assert any(f.severity == "MAJOR" for f in run("R-EQ-001", ir))

def test_r_eq_001_positive_wrong():
    ir = base_ir(); ir["codes"]["seismic"]["z"] = 0.10
    assert any(f.severity == "CRITICAL" for f in run("R-EQ-001", ir))


# ---- R-COL-001 ----
def test_r_col_001_negative():
    ir = base_ir(); ir["geometry"]["members"].append(
        {"id": 9, "i": 4, "j": 4, "length": 3.0, "dz": 3.0, "y_top": 3})
    ir["design"]["columns"] = [2, 9]
    assert run("R-COL-001", ir) == []

def test_r_col_001_positive():
    assert any(f.severity == "CRITICAL" for f in run("R-COL-001", base_ir()))


# ---- R-LOD-001 ----
def test_r_lod_001_negative():
    ir = base_ir()  # has EQ case -> no finding for seismic; wind still absent
    # remove wind absence by adding WL title
    ir["loads"]["cases"].append({"id": 4, "type": "WIND", "title": "WL",
                                 "assignments": []})
    assert run("R-LOD-001", ir) == []

def test_r_lod_001_positive():
    fs = run("R-LOD-001", base_ir())
    assert any("wind" in f.observed for f in fs)


# ---- R-LOD-002 ----
def test_r_lod_002_positive():
    ir = base_ir()
    ir["loads"]["cases"][1]["assignments"] = [
        {"kind": "floor", "group": "_FLOOR", "value": -4.0, "dir": "GY"}]
    assert any(f.rule_id == "R-LOD-002" for f in run("R-LOD-002", ir))

def test_r_lod_002_negative():
    ir = base_ir()
    ir["loads"]["cases"][1]["assignments"] = [
        {"kind": "floor", "group": "_FLOOR", "value": -5.0, "dir": "GY"}]
    assert run("R-LOD-002", ir) == []


# ---- R-GEO-001 ----
def test_r_geo_001_positive_dangling():
    ir = base_ir(); ir["geometry"]["members"][0]["j"] = 999
    assert any(f.severity == "CRITICAL" for f in run("R-GEO-001", ir))

def test_r_geo_001_negative():
    assert run("R-GEO-001", base_ir()) == []


# ---- R-GEO-002 ----
def test_r_geo_002_positive_orphan():
    ir = base_ir()
    ir["geometry"]["members"].append(
        {"id": 5, "i": 1, "j": 2, "length": 1.0})  # fine
    ir["geometry"]["nodes"].append({"id": 9, "x": 9, "y": 9, "z": 9})
    ir["geometry"]["members"].append(
        {"id": 6, "i": 9, "j": 9, "length": 0.0})
    # member 6 self-loop at unsupported node 9 -> orphan? 9 not grounded
    assert run("R-GEO-002", ir) != []

def test_r_geo_002_negative():
    assert run("R-GEO-002", base_ir()) == []


# ---- R-RCC-005 ----
def test_r_rcc_005_positive():
    ir = base_ir(); ir["codes"]["concrete"]["fck"] = 15
    assert any(f.rule_id == "R-RCC-005" for f in run("R-RCC-005", ir))

def test_r_rcc_005_negative():
    assert run("R-RCC-005", base_ir()) == []


# ---- R-LOD-003 ----
def test_r_lod_003_positive_no_eq_combo():
    ir = base_ir()
    ir["loads"]["combinations"] = [{"id": 1, "desc": "g",
                                    "factors": {1: 1.2, 2: 1.6}}]
    assert any(f.rule_id == "R-LOD-003" for f in run("R-LOD-003", ir))

def test_r_lod_003_negative():
    assert run("R-LOD-003", base_ir()) == []


# ---- R-FND-001 / R-REP-001 ----
def test_r_fnd_001_positive():
    assert any(f.rule_id == "R-FND-001" for f in run("R-FND-001", base_ir()))

def test_r_fnd_001_negative():
    cfg = dict(CFG); cfg["foundation"] = {"sbc": 200}
    assert run("R-FND-001", base_ir(), cfg) == []

def test_r_rep_001_negative():
    assert run("R-REP-001", base_ir()) == []

def test_decide_rejects_on_fixtures():
    from src.jinly.review.decide import decide
    ir = base_ir()
    findings = []
    for rid in ("R-COL-001", "R-LOD-001", "R-EQ-008"):
        findings.extend(run(rid, ir))
    assert decide(findings, 1.0, True)["verdict"] == "REJECT"
