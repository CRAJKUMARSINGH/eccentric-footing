"""Fail-closed verdict engine (jinly Part D.3 port).

Hard gates — any one forces REJECT regardless of score:
  * any CRITICAL finding
  * parse confidence below 0.85 on geometry or loads
  * pad/strap schedule incomplete (missing deliverable rows)

Score (reached only when the gates pass):
  S = 100 − Σ w_s · n_s,  w = {MAJOR: 6, MINOR: 2, INFO: 0.5}

  ≥ 92 and no MAJOR  -> OK
  ≥ 80 and no MAJOR  -> OK-WITH-NOTES
  ≥ 65               -> REVISE
  otherwise          -> REJECT
"""
from __future__ import annotations

from .rules import SEV_W

HARD_GATE_IDS = {"R-GEO-001", "R-GEO-002", "R-FND-001", "R-FND-002",
                 "R-RCC-003", "R-REP-001", "PARSE_CONF"}


def decide(findings, conf_floor: float) -> dict:
    gates = [f.rule_id for f in findings if f.severity == "CRITICAL"]
    if conf_floor < 0.85:
        gates.append("PARSE_CONF")
    score = 100 - sum(SEV_W[f.severity] for f in findings)
    score = max(score, 0.0)
    majors = sum(1 for f in findings if f.severity == "MAJOR")
    if gates:
        verdict = "REJECT"
    elif score >= 92 and majors == 0:
        verdict = "OK"
    elif score >= 80 and majors == 0:
        verdict = "OK-WITH-NOTES"
    elif score >= 65:
        verdict = "REVISE"
    else:
        verdict = "REJECT"
    return {
        "verdict": verdict,
        "score": round(score, 1),
        "gates_tripped": sorted(set(gates)),
        "blocking_rules": sorted({f.rule_id for f in findings
                                  if f.severity in ("MAJOR", "CRITICAL")}),
        "confidence_floor": conf_floor,
        "findings": [f.__dict__ for f in findings],
    }
