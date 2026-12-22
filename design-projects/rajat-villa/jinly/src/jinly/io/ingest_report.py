"""07_runs ingestion: STAAD/STRUDS analysis+design output -> ir.checks.
Reads the parsed report JSON (tools/staad_report.py output) and emits the
checks block the review rules consume."""
from __future__ import annotations
import json
import pathlib


def ingest(pdj_report_path, out_path, rev=0):
    d = json.loads(pathlib.Path(pdj_report_path).read_text(encoding="utf-8"))

    columns = []
    for c in d.get("columns", []):
        irs = c.get("interaction_ratios") or []
        ir_max = max(irs) if irs else c.get("reqd_ir")
        columns.append({
            "id": c["member"],
            "ir": ir_max,
            "reqd_ir": c.get("reqd_ir"),
            "steel_pct": c.get("steel_pct"),
            "cover_mm": c.get("cover_mm"),
            "section": f"{c.get('b_mm')}x{c.get('d_mm')}",
            "guiding_load_case": c.get("guiding_load_case"),
            "confidence": 0.9,
        })

    beams = []
    for b in d.get("beams", []):
        beams.append({
            "id": b["member"],
            "vy_max_kN": b.get("vy_max_kN"),
            "mx_max_kNm": b.get("mx_max_kNm"),
            "cover_mm": b.get("cover_mm"),
            "b_mm": b.get("b_mm"), "d_mm": b.get("d_mm"),
            "confidence": 0.9,
        })

    checks = {
        "columns": columns,
        "beams": beams,
        "reactions": d.get("reactions", []),
        "drift": [],
        "source": str(pdj_report_path),
        "rev": rev,
    }
    pathlib.Path(out_path).write_text(json.dumps(checks, indent=1),
                                      encoding="utf-8")
    return checks


if __name__ == "__main__":
    import sys
    ingest(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0)
    print("ingested ->", sys.argv[2])
