from src.jinly.review.decide import decide
from src.jinly.review.rules import Finding

def F(sev, rid="R-X"): return Finding(rid, sev, "c", "loc", "o", "r", "m")

def test_critical_rejects():
    assert decide([F("CRITICAL")], 1.0, True)["verdict"] == "REJECT"
def test_parse_conf_gate():
    assert "PARSE_CONF" in decide([], 0.5, True)["gates_tripped"]
def test_roundtrip_gate():
    assert "ROUNDTRIP" in decide([], 1.0, False)["gates_tripped"]
def test_clean_ok():
    assert decide([], 1.0, True)["verdict"] == "OK"
def test_boundary_65_revise():
    # 100 - 6*5 - 2*2 = 66 -> REVISE ; 100 - 6*6 = 64 -> REJECT
    fs = [F("MAJOR")] * 5 + [F("MINOR")] * 2
    assert decide(fs, 1.0, True)["verdict"] == "REVISE"
    fs = [F("MAJOR")] * 6
    assert decide(fs, 1.0, True)["verdict"] == "REJECT"
