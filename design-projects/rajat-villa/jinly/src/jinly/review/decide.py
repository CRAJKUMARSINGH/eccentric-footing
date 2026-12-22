from src.jinly.review.rules import SEV, Finding

HARD_GATES = {"R-EQ-001","R-LOD-001","R-LOD-003","R-COL-001","R-EQ-008",
              "PARSE_CONF","ROUNDTRIP"}

def decide(findings, parse_conf, roundtrip_ok):
    gates = [f.rule_id for f in findings if f.severity == "CRITICAL"]
    if parse_conf < 0.85: gates.append("PARSE_CONF")
    if not roundtrip_ok:  gates.append("ROUNDTRIP")
    score = 100 - sum(SEV[f.severity] for f in findings)
    majors = sum(f.severity == "MAJOR" for f in findings)
    if gates:                                v = "REJECT"
    elif score >= 92 and majors == 0:        v = "OK"
    elif score >= 80 and majors == 0:        v = "OK-WITH-NOTES"
    elif score >= 65:                        v = "REVISE"
    else:                                    v = "REJECT"
    return {"verdict": v, "score": round(max(score, 0), 1),
            "gates_tripped": gates,
            "blocking_rules": sorted({f.rule_id for f in findings
                                      if f.severity in ("MAJOR","CRITICAL")}),
            "confidence_floor": parse_conf}
