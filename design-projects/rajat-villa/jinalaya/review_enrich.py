"""Workstream-1 enrichment: fold every Jinalaya review artefact into one verdict.

Inputs (all offline, already in ``design-projects/rajat-villa/jinalaya/``):
  DESIGN_REPORT_01.assessment.json   IS 456 screening of the submitted report
  jinly_verdict.json                 OK / NOT-OK screening (design_review.py)
  pdj_report.json                   parsed STAAD report (sections, steel, reactions)
  DRAWING_vs_STD_correlation.json   drawing-vs-deck grid/section/footing data
  jinly0.err.report.json            STRUDS import-loss analysis (jinly_lint)

Outputs ``jinly_verdict_enriched.{json,md}`` with:
  * corrected-practice schedule — column minimum-steel deficits in bars and
    the beam cover revision, quantified from the parsed report;
  * footing pressure screen — the drawing's F1-F8 schedule checked against
    every service support reaction (bearing pressure including pad
    self-weight, so the required net SBC per footing type is on the table);
  * drawing-vs-deck grid drift (the deck is ~0.84 m short of the drawing);
  * import-loss status for the STRUDS .bld workstream.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

MIN_STEEL_PCT = 0.8           # IS 456 Cl. 26.5.3.1 columns
COVER_MIN_MM = 30.0           # moderate exposure screen (matches staad_assess)
GAMMA_CONCRETE_KNM3 = 25.0    # pad self-weight only; overburden unknown -> note


def _load(name: str) -> dict | None:
    p = BASE / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def bar_area_mm2(dia_mm: float) -> float:
    return math.pi * dia_mm * dia_mm / 4.0


def steel_corrections(report: dict) -> dict:
    """Column min-steel deficits (bars to add, with diameter options) +
    beam cover cluster. Columns whose section/bars the report parser could
    not read are still listed (flagged) so the schedule count matches the
    screening verdict exactly."""
    rows = []
    for c in report.get("columns", []):
        pct = c.get("steel_pct")
        if pct is None or pct >= MIN_STEEL_PCT:
            continue
        b, d = c.get("b_mm"), c.get("d_mm")
        mb = c.get("main_bars") or {}
        dia = mb.get("dia") or c.get("tie_dia_mm") or 16.0
        provided = (mb.get("count") or 0) * bar_area_mm2(dia)
        if b and d:
            required = MIN_STEEL_PCT / 100.0 * b * d
            deficit = max(0.0, required - provided)
            options = []
            for opt_dia in (dia, 16.0, 20.0, 25.0):
                n = math.ceil(deficit / bar_area_mm2(opt_dia))
                options.append(f"{n} x {opt_dia:.0f}ø" if n else "-")
            row = {
                "member": c["member"],
                "section_mm": f"{b:.0f}x{d:.0f}",
                "steel_pct": pct,
                "provided_mm2": round(provided),
                "required_mm2": round(required),
                "deficit_mm2": round(deficit),
                "add_bars_dia_mm": dia,
                "add_bars_count": math.ceil(deficit / bar_area_mm2(dia)) or None,
                "bar_options": options,
                "note": None if mb else "main-bar schedule not parsed — "
                                     "verify provided steel on the drawing",
            }
        else:
            row = {
                "member": c["member"],
                "section_mm": None,
                "steel_pct": pct,
                "provided_mm2": None,
                "required_mm2": None,
                "deficit_mm2": None,
                "add_bars_dia_mm": None,
                "add_bars_count": None,
                "bar_options": [],
                "note": "column section not parsed from the report — "
                        "re-check this column against the drawing schedule",
            }
        rows.append(row)
    beams = report.get("beams", [])
    cover = [b for b in beams if b.get("cover_mm") is not None
             and b["cover_mm"] < COVER_MIN_MM]
    ds = [b["d_mm"] for b in cover if b.get("d_mm")]
    return {
        "columns": sorted(rows, key=lambda r: -(r["deficit_mm2"] or 0)),
        "beam_cover": {
            "members": len(cover),
            "cover_mm": 25.0 if cover else None,
            "required_mm": COVER_MIN_MM,
            "mean_d_mm": round(sum(ds) / len(ds), 1) if ds else None,
            "capacity_effect": ("5 mm extra cover lowers effective depth ~"
                               f"{(5.0 / (sum(ds) / len(ds)) * 100):.1f} % "
                               "moment capacity if not re-checked"
                               ) if ds else None,
        },
    }


# ---------------------------------------------------------------- footings

def _footing_schedule(corr: dict | None) -> list[dict]:
    if not corr:
        return []
    raw = corr.get("footing_schedule") or []
    out = []
    for f in raw:
        if isinstance(f, dict):
            out.append({"type": f.get("type") or f.get("name"),
                        "L_mm": f.get("L_mm") or f.get("size_mm", [None])[0],
                        "B_mm": f.get("B_mm"),
                        "D_mm": f.get("D_mm")})
        elif isinstance(f, (list, tuple)) and len(f) >= 4:
            out.append({"type": f[0], "L_mm": f[1], "B_mm": f[2], "D_mm": f[3]})
    return [f for f in out if f["L_mm"] and f["B_mm"]]


def footing_screen(report: dict, corr: dict | None) -> dict:
    """Required net SBC per footing type under the worst support reaction."""
    schedule = _footing_schedule(corr)
    reactions = [r for r in report.get("reactions", []) if r.get("load") == 3]
    if not schedule:
        return {"available": False,
                "note": "footing schedule not correlated yet"}
    if not reactions:
        return {"available": False,
                "note": "no parsed service-combination reactions"}

    # load case 3 = 1.1(DL+LL): back out the unfactored service reaction
    worst = max(r["fy"] for r in reactions) / 1.1
    rows = []
    for f in schedule:
        L, B, D = f["L_mm"] / 1000.0, f["B_mm"] / 1000.0, f["D_mm"] / 1000.0
        area = L * B
        pad = GAMMA_CONCRETE_KNM3 * D * area          # kN, self-weight only
        q = (worst + pad) / area                        # kN/m² (kPa)
        rows.append({
            "type": f["type"],
            "size_mm": f"{f['L_mm']:.0f}x{f['B_mm']:.0f}x{f['D_mm']:.0f}",
            "area_m2": round(area, 2),
            "required_sbc_kpa_under_worst_reaction": round(q),
        })
    smallest = min(r["required_sbc_kpa_under_worst_reaction"] for r in rows)
    return {
        "available": True,
        "worst_service_reaction_kN": round(worst, 1),
        "assumptions": [
            "service reaction = parsed load-case-3 (1.1 DL+LL) reaction / 1.1",
            "pad self-weight 25 kN/m³ x depth; soil overburden above the pad "
            "NOT included (founding depth unconfirmed) — required SBC is a "
            "lower bound",
            "support -> footing-type mapping unknown: every type is screened "
            "against the worst reaction, so per-type values are bounds, not "
            "assignments",
            "soil report / allowable SBC for THIS project unconfirmed — "
            "compare the required values with the geotechnical report",
        ],
        "rows": sorted(rows, key=lambda r: r[
            "required_sbc_kpa_under_worst_reaction"]),
        "min_required_sbc_kpa": smallest,
    }


# ------------------------------------------------------------------ verdict

def grid_findings(corr: dict | None) -> list[str]:
    if not corr:
        return []
    out = []
    bays = corr.get("bay_correlation_V_vs_X") or []
    bad = [b for b in bays if isinstance(b, dict) and not b.get("ok", True)]
    for b in bad:
        out.append(f"drawing bay {b.get('grid')}: drawing {b.get('drawing_m')} m "
                   f"vs deck {b.get('std_m')} m "
                   f"(delta {b.get('delta_m')} m)")
    return out


def enrich() -> dict:
    assessment = _load("DESIGN_REPORT_01.assessment.json") or {}
    verdict = _load("jinly_verdict.json") or {}
    report = _load("pdj_report.json") or {}
    corr = _load("DRAWING_vs_STD_correlation.json")
    err = _load("jinly0.err.report.json")

    steel = steel_corrections(report)
    foot = footing_screen(report, corr)
    grid = grid_findings(corr)

    status = verdict.get("status", "NOT OK")
    blockers = list(verdict.get("blocking_members") or [])
    actions = list(verdict.get("required_actions") or [])

    actions.append(
        "Adopt jinly2.std practical sizes for the FAIL columns (25 mm-rounded "
        "jinly1 growth) pending STRUDWIN re-analysis; jinly1's raw sizes "
        "(0.531x0.974 m etc.) are not buildable as-is.")
    if steel["columns"]:
        actions.append(
            f"Provide the column minimum-steel deficits in the schedule "
            f"({len(steel['columns'])} columns below 0.8 % — see "
            f"jinly_verdict_enriched.json corrections.columns for the exact "
            f"bar counts).")
    bc = steel["beam_cover"]
    if bc["members"]:
        actions.append(
            f"Revise beam cover 25 -> 30 mm on {bc['members']} designed beams "
            f"(moderate exposure) and re-check moment capacity "
            f"({bc['capacity_effect']}).")
    if foot.get("available"):
        actions.append(
            "Confirm the geotechnical allowable SBC against the footing "
            f"screen: the smallest pad still needs ~"
            f"{foot['min_required_sbc_kpa']} kPa net under the worst service "
            "reaction (lower bound, overburden excluded).")
    if grid:
        actions.append(
            "Reconcile the deck grid with the drawing grid — the deck runs "
            "~0.84 m short overall and three bays drift (see correlation "
            "report); confirm with the designer which grid governs.")
    actions.append(
        "Confirm lateral-load applicability (no seismic/wind case exists in "
        "the submitted analysis).")
    actions.append(
        "Re-import through jinly2.std only: the deck canonicalizes the "
        "import blockers seen in jinly0.err (MEMBER INCIDENCE header, FLOOR "
        "GROUP syntax, LOAD COMBINATION keyword) in addition to the "
        "'STAAD SPACE' header repair — jinly0's translator run lost every "
        "member and section.")

    result = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "status": status,
        "reason": verdict.get("reason"),
        "blocking_members": blockers,
        "counts": {
            "fail": verdict.get("counts", {}).get("FAIL"),
            "warn": verdict.get("counts", {}).get("WARN"),
            "columns_below_min_steel": len(steel["columns"]),
            "beams_below_cover": steel["beam_cover"]["members"],
        },
        "corrections": steel,
        "footing_screen": foot,
        "grid_drift": grid,
        "struds_import": ({
            "ignored_statements": err["ignored_statements"],
            "beam_ids_unresolved": err["missing_beam_count"],
            "members_losing_sections": len(err["members_losing_sections"]),
            "cod_codes_used": err["cod_codes_used"],
            "reading": err["reading"],
        } if err else "no import-error report parsed yet"),
        "required_actions": actions,
    }
    (BASE / "jinly_verdict_enriched.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    (BASE / "jinly_verdict_enriched.md").write_text(_md(result), encoding="utf-8")
    return result


def _md(r: dict) -> str:
    lines = [
        f"# Jinalaya — enriched submitted-design verdict: **{r['status']}**",
        "",
        f"{r['reason']}",
        "",
        f"- FAIL members: {r['blocking_members']}",
        f"- Columns below 0.8 % steel: "
        f"{r['counts']['columns_below_min_steel']}",
        f"- Beams below 30 mm cover: {r['counts']['beams_below_cover']}",
        "",
        "## Required actions",
        "",
    ]
    lines += [f"{i}. {a}" for i, a in enumerate(r["required_actions"], 1)]

    st = r["corrections"]["columns"]
    if st:
        lines += ["", "## Column minimum-steel corrections",
                  "", "| Member | Section mm | Steel % | Provided mm² | "
                  "Required mm² | Deficit mm² | Bars to add (options) |",
                  "|--------|-----------|---------|--------------|--------------|"
                  "-------------|--------------------------|"]
        for c in st[:100]:
            opts = " or ".join(dict.fromkeys(
                o for o in (c.get("bar_options") or []) if o != "-")) or "-"
            lines.append(
                f"| {c['member']} | {c['section_mm'] or '-'} | "
                f"{c['steel_pct']} | {c['provided_mm2'] if c['provided_mm2'] is not None else '-'} | "
                f"{c['required_mm2'] if c['required_mm2'] is not None else '-'} | "
                f"{c['deficit_mm2'] if c['deficit_mm2'] is not None else '-'} | "
                f"{opts} |")
        unparsed = [c for c in st if c["section_mm"] is None]
        if unparsed:
            lines += ["",
                      f"_Plus {len(unparsed)} column(s) whose section the "
                      "report parser could not read (members "
                      f"{[c['member'] for c in unparsed]}); re-check those "
                      "against the drawing schedule._"]

    f = r["footing_screen"]
    if f.get("available"):
        lines += ["", "## Footing pressure screen (drawing schedule F1-F8)",
                  "", f"Worst service reaction: "
                  f"{f['worst_service_reaction_kN']} kN", "",
                  "| Type | Size mm | Area m² | Required net SBC kPa |",
                  "|------|---------|--------|-----------------------|"]
        for row in f["rows"]:
            lines.append(f"| {row['type']} | {row['size_mm']} | "
                         f"{row['area_m2']} | "
                         f"{row['required_sbc_kpa_under_worst_reaction']} |")
        lines += ["", "Assumptions:"]
        lines += [f"- {a}" for a in f["assumptions"]]

    if r["grid_drift"]:
        lines += ["", "## Drawing-vs-deck grid drift", ""]
        lines += [f"- {g}" for g in r["grid_drift"]]

    imp = r["struds_import"]
    if isinstance(imp, dict):
        lines += ["", "## STRUDS import status (workstream 2)", "",
                  f"- {imp['ignored_statements']} statements ignored, "
                  f"{imp['beam_ids_unresolved']} beam ids unresolved, "
                  f"{imp['members_losing_sections']} members lose their "
                  f"sections; .cod codes used {imp['cod_codes_used']}.",
                  "", imp["reading"]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = enrich()
    print(f"enriched verdict: {res['status']}")
    print(f"  steel corrections: {res['counts']['columns_below_min_steel']}"
          f" columns; cover: {res['counts']['beams_below_cover']} beams")
    fs = res["footing_screen"]
    if fs.get("available"):
        print(f"  footing screen: min required SBC "
              f"{fs['min_required_sbc_kpa']} kPa under worst reaction "
              f"{fs['worst_service_reaction_kN']} kN")
    print(f"  actions: {len(res['required_actions'])}")
