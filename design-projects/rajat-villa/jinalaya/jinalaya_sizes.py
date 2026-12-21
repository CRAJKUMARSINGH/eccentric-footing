#!/usr/bin/env python3
"""Extract the remediation input (sizes.json + findings.json) from a STAAD report.

`jinalaya_remediate.py` needs a sizes map and the finding behind each change.
Both already exist in the parsed report and the assessor output, so this module
joins them into the two files the remediation consumes. No hand transcription.

Usage:
    python jinalaya_sizes.py "design-projects/rajat-villa/input" -o output/jinalaya
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.staad_report import find_staad_report, parse_report  # noqa: E402
import staad_assess  # noqa: E402


BEAM_COVER_MM = 30.0


def extract(report: dict, assessment: dict) -> tuple[dict, dict, dict]:
    """Build the column sizes, the beam cover map and the FAIL finding map."""
    fail = {str(f["member"]): f["issue"]
            for f in assessment["findings"] if f["severity"] == "FAIL"}
    sizes = {}
    for column in report["columns"]:
        member = str(column["member"])
        if member not in fail:
            continue
        entry = {"b_mm": column.get("b_mm"), "d_mm": column.get("d_mm"),
                 "steel_pct": column.get("steel_pct"),
                 "cover_mm": column.get("cover_mm")}
        if entry["b_mm"] and entry["d_mm"]:
            sizes[member] = entry

    beams = {}
    for beam in report.get("beams", []):
        member = str(beam["member"])
        cover = beam.get("cover_mm")
        # objective rule: every beam under 30 mm moderate cover, finding or not
        if cover is not None and float(cover) < BEAM_COVER_MM:
            beams[member] = {"cover_mm": float(cover),
                             "finding": fail.get(member, "cover below 30 mm moderate minimum")}
    return sizes, beams, fail


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="STAAD report PDF or the sample folder")
    ap.add_argument("-o", "--outdir", type=Path, default=Path("output/jinalaya"))
    args = ap.parse_args(argv)

    source = Path(args.input)
    pdf = find_staad_report(source) if source.is_dir() else source
    if pdf is None:
        print(f"no STAAD report found in {source}", file=sys.stderr)
        return 2

    report = parse_report(pdf)
    assessment = staad_assess.assess(report)
    sizes, beams, fail = extract(report, assessment)
    if not sizes and not beams:
        print("no FAIL column and no under-cover beam carried a parseable "
              "section — check the report text layer", file=sys.stderr)
        return 2

    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / "sizes.json").write_text(json.dumps(sizes, indent=2) + "\n",
                                            encoding="utf-8")
    (args.outdir / "beam_cover.json").write_text(json.dumps(beams, indent=2) + "\n",
                                                 encoding="utf-8")
    (args.outdir / "findings.json").write_text(json.dumps(fail, indent=2) + "\n",
                                               encoding="utf-8")
    print(f"{len(sizes)} FAIL column(s) -> {args.outdir / 'sizes.json'}")
    print(f"{len(beams)} under-cover beam(s) -> {args.outdir / 'beam_cover.json'}")
    for member, entry in sorted(sizes.items(), key=lambda kv: int(kv[0])):
        print(f"  {member}: {entry['b_mm']:.0f} x {entry['d_mm']:.0f} mm, "
              f"steel {entry['steel_pct']}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
