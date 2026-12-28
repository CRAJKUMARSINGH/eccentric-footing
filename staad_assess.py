"""Assess a completed STAAD.Pro concrete-design report against IS 456:2000.

Reads the parsed report (tools/staad_report.py), screens every designed
member for the usual correction triggers — interaction ratio > 1, steel
percentage outside IS 456 limits, cover below exposure minimums, shear
tie/spacing beyond maxima — and emits a findings list plus a correction
plan as JSON and Markdown.

Usage:
    python staad_assess.py "F:/PADAMPRABHU JINALAY" [-o output/staad_assessment]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.staad_report import find_staad_report, parse_report  # noqa: E402

# IS 456:2000 screening limits (design-office practice, not code clauses)
COLUMN_STEEL_MIN_PCT = 0.8     # min steel, columns (Cl. 26.5.3.1 area rule)
COLUMN_STEEL_MAX_PCT = 4.0     # practical max for ductile detailing
COLUMN_TIE_MAX_SPACING_MM = 300.0
BEAM_SHEAR_MAX_SPACING_MM = 300.0   # also <= 0.75d checked per member
MIN_BEAM_MM = 200.0
MIN_COLUMN_MM = 200.0
COVER_MIN_EXPOSURE_MM = {"mild": 20.0, "moderate": 30.0, "severe": 45.0}

SEVERITY_ORDER = {"FAIL": 0, "WARN": 1, "INFO": 2}


def _finding(sev, member, kind, issue, correction):
    return {"severity": sev, "member": member, "kind": kind,
            "issue": issue, "correction": correction}


def assess_columns(cols: list[dict]) -> list[dict]:
    out = []
    for c in cols:
        mid = c["member"]
        irs = c.get("interaction_ratios") or []
        req_ir = c.get("reqd_ir")
        worst = max(irs) if irs else req_ir
        if worst is not None and worst > 1.0:
            out.append(_finding(
                "FAIL", mid, "column",
                f"interaction ratio {worst:.2f} > 1.0 "
                f"(reqd {req_ir}, provided IR {irs})",
                "increase section, raise concrete grade, or add compression steel"))
        pct = c.get("steel_pct")
        if pct is not None:
            if pct < COLUMN_STEEL_MIN_PCT:
                out.append(_finding(
                    "WARN", mid, "column",
                    f"steel {pct:.2f}% below min {COLUMN_STEEL_MIN_PCT}%",
                    "provide minimum reinforcement per IS 456"))
            elif pct > COLUMN_STEEL_MAX_PCT:
                out.append(_finding(
                    "WARN", mid, "column",
                    f"steel {pct:.2f}% above practical max {COLUMN_STEEL_MAX_PCT}%",
                    "check congestion/lap details or enlarge section"))
        ts = c.get("tie_spacing_mm")
        if ts and ts > COLUMN_TIE_MAX_SPACING_MM:
            out.append(_finding(
                "WARN", mid, "column",
                f"tie spacing {ts:.0f} mm > {COLUMN_TIE_MAX_SPACING_MM:.0f} mm",
                "reduce tie spacing"))
        for dim_key, dim in (("b_mm", c.get("b_mm")), ("d_mm", c.get("d_mm"))):
            if dim and dim < MIN_COLUMN_MM:
                out.append(_finding(
                    "WARN", mid, "column",
                    f"{dim_key} {dim:.0f} mm below min {MIN_COLUMN_MM:.0f} mm",
                    "enlarge section"))
        cov = c.get("cover_mm")
        if cov is not None and cov < COVER_MIN_EXPOSURE_MM["moderate"]:
            out.append(_finding(
                "WARN", mid, "column",
                f"cover {cov:.0f} mm below 30 mm moderate-exposure minimum",
                "increase cover or verify exposure class"))
    return out


def assess_beams(beams: list[dict]) -> list[dict]:
    out = []
    for b in beams:
        mid = b["member"]
        shear = b.get("shear") or {}
        sp = shear.get("spacing_mm")
        d = b.get("d_mm")
        if sp:
            limit = BEAM_SHEAR_MAX_SPACING_MM
            if d:
                limit = min(limit, 0.75 * d)
            if sp > limit:
                out.append(_finding(
                    "WARN", mid, "beam",
                    f"shear spacing {sp:.0f} mm > limit {limit:.0f} mm "
                    f"(min(300, 0.75d))",
                    "reduce shear reinforcement spacing"))
        for dim_key, dim in (("b_mm", b.get("b_mm")), ("d_mm", b.get("d_mm"))):
            if dim and dim < MIN_BEAM_MM:
                out.append(_finding(
                    "WARN", mid, "beam",
                    f"{dim_key} {dim:.0f} mm below min {MIN_BEAM_MM:.0f} mm",
                    "enlarge section"))
        cov = b.get("cover_mm")
        if cov is not None and cov < COVER_MIN_EXPOSURE_MM["moderate"]:
            out.append(_finding(
                "WARN", mid, "beam",
                f"cover {cov:.0f} mm below 30 mm moderate-exposure minimum",
                "increase cover or verify exposure class"))
        # no provided bars parsed at all -> design output incomplete
        if not b.get("provided_bars") and b.get("top_area_sqmm"):
            out.append(_finding(
                "INFO", mid, "beam",
                "provided-bar schedule not parsed (check report text layer)",
                "verify bar marks on drawings"))
    return out


def assess_model(model: dict, beams: list, cols: list,
                 reactions: list) -> list[dict]:
    out = []
    total = model.get("members")
    designed = len({b["member"] for b in beams} | {c["member"] for c in cols})
    if total and designed < total:
        out.append(_finding(
            "INFO", "-", "model",
            f"{designed}/{total} members have concrete design results",
            "confirm remaining members are non-structural or covered by groups"))
    # reaction sanity: large net uplift on any support joint
    for r in reactions:
        if r["fy"] < -50:  # FY is vertical in STAAD space (kN)
            out.append(_finding(
                "WARN", r["joint"], "support",
                f"net uplift reaction {r['fy']:.1f} kN (load {r['load']})",
                "verify hold-down / tension capacity at this support"))
    return out


def assess(report: dict) -> dict:
    findings = (assess_columns(report["columns"])
                + assess_beams(report["beams"])
                + assess_model(report["model"], report["beams"],
                               report["columns"], report["reactions"]))
    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]],
                                 f["kind"], f["member"]))
    counts = {s: sum(1 for f in findings if f["severity"] == s)
              for s in SEVERITY_ORDER}
    return {
        "source": report["source"],
        "generated": datetime.now().isoformat(timespec="seconds"),
        "summary": {
            "members": report["model"].get("members"),
            "joints": report["model"].get("joints"),
            "beams_designed": len(report["beams"]),
            "columns_designed": len(report["columns"]),
            "reactions": len(report["reactions"]),
            "concrete_fc_kNm2": report["model"].get("concrete_fc_kNm2"),
            "fy_main": report["model"].get("fy_main"),
            "findings": counts,
        },
        "findings": findings,
    }


def to_markdown(result: dict) -> str:
    s = result["summary"]
    lines = [
        f"# STAAD design assessment — {Path(result['source']).name}",
        "",
        f"Generated {result['generated']}",
        "",
        "## Summary",
        "",
        f"- Members: {s['members']} (joints {s['joints']})",
        f"- Beam designs parsed: {s['beams_designed']}",
        f"- Column designs parsed: {s['columns_designed']}",
        f"- Support reactions: {s['reactions']}",
        f"- Concrete: FC {s['concrete_fc_kNm2']} kN/m², "
        f"FY main {s['fy_main']}",
        f"- Findings: {s['findings']}",
        "",
        "## Findings",
        "",
        "| Sev | Member | Kind | Issue | Correction |",
        "|-----|--------|------|-------|------------|",
    ]
    for f in result["findings"]:
        lines.append(f"| {f['severity']} | {f['member']} | {f['kind']} | "
                     f"{f['issue']} | {f['correction']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="STAAD report PDF or sample folder")
    ap.add_argument("-o", "--outdir", default="output/staad_assessment",
                    help="output directory for JSON + Markdown report")
    args = ap.parse_args(argv)
    src = Path(args.input)
    pdf = find_staad_report(src) if src.is_dir() else src
    if pdf is None:
        outdir = Path(args.outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        receipt = {
            "code": 10,
            "code_name": "SOLVER_UNAVAILABLE",
            "message": f"no STAAD report (.out/.std/PDF) found in {src}",
            "source": str(src),
            "ts": datetime.now().isoformat(timespec="seconds"),
        }
        (outdir / "staad_unavailable.receipt.json").write_text(
            json.dumps(receipt, indent=2), encoding="utf-8")
        print(receipt["message"], file=sys.stderr)
        return 10
    result = assess(parse_report(pdf))
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    stem = pdf.stem.replace(" ", "_")
    (outdir / f"{stem}.assessment.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    (outdir / f"{stem}.assessment.md").write_text(
        to_markdown(result), encoding="utf-8")
    f = result["summary"]["findings"]
    print(f"{pdf.name}: {result['summary']['beams_designed']} beams, "
          f"{result['summary']['columns_designed']} columns -> "
          f"FAIL={f['FAIL']} WARN={f['WARN']} INFO={f['INFO']}")
    print(f"reports in {outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
