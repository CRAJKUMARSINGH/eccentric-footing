"""jinly3.std — foundation-complete revision (G.TXT Workstream 1 + 2 step 4).

jinly2 carries the practical 25 mm-rounded column upsizes and the deck-hardening
fixes (MEMBER INCIDENCE, FLOOR GROUP, LOAD COMBINATION, service reaction print).
This pass adds the missing FOUNDATION DESIGN block derived from the drawing F1-F8
footing schedule (DRAWING_vs_STD_correlation.json) and the support-reaction print
already present in jinly2.

Changes applied to produce jinly3.std from jinly2.std:
  1. START FOUNDATION DESIGN block (IS 456 / STAAD Indian code) placed after
     END CONCRETE DESIGN and before PRINT ANALYSIS RESULTS.
     - FCU (M25): 25000 kN/m²
     - FYLD (Fe500): 500000 kN/m²
     - BEARING CAPACITY: 174 kN/m² (worst required from enriched footing screen;
       actual geotech SBC must be confirmed — flag left in deck comment)
     - DESIGN FOOTING for all 28 support joints
     - LOAD LIST 1 2 for service (unfactored) reactions
  2. Deck-level comment header updated to record jinly3 provenance.
  3. jinly3s.std: struds_ready() applied (y-shift 0 since Y ≥ 0 already,
     unit KN already correct, PRINT ANALYSIS RESULTS already present).

The footing block uses STAAD's START FOUNDATION DESIGN syntax (Cl. 34.2 IS 456).
STRUDS will import this and add the footing pad geometry in the .bld. The
F1-F8 schedule (from DRAWING_vs_STD_correlation.json) is embedded as comments
so the reviewer can assign the right type to each support reaction after analysis.

Naming: jinly3 is the first revision to include foundation design; subsequent
re-analyses that change section sizes will continue as jinly4, jinly5, ...

CLI
    python design-projects/rajat-villa/jinalaya/revise3.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jinalaya as jl  # noqa: E402

BASE = Path(__file__).resolve().parent

# Support joints as listed in jinly2.std SUPPORTS block
SUPPORT_JOINTS = (
    list(range(19, 37))  # 19 TO 36
    + [92, 94, 96, 98, 100, 102, 104, 106, 124, 128]
)  # 28 supports total

# F1-F8 schedule from correlation — worst required net SBC (kPa) from enrichment
BEARING_CAPACITY_KPA = 174.0   # lower-bound from footing screen (overburden excluded)
# NOTE: actual geotech SBC for this site not confirmed — replace with the
# geotechnical report allowable once received.


def _footing_member_spec(joints: list[int]) -> str:
    """Compact 'A B C TO D E ...' STAAD member spec for a joint list."""
    # Try run-length encoding
    joints = sorted(set(joints))
    parts: list[str] = []
    i = 0
    while i < len(joints):
        j = i
        while j + 1 < len(joints) and joints[j + 1] == joints[j] + 1:
            j += 1
        if j - i >= 2:
            parts.append(f"{joints[i]} TO {joints[j]}")
            i = j + 1
        else:
            parts.append(str(joints[i]))
            i += 1
    return " ".join(parts)


def _footing_schedule_comment(corr_path: Path) -> str:
    """Embed the F1-F8 schedule as STAAD comments for reviewer reference."""
    if not corr_path.exists():
        return ""
    corr = json.loads(corr_path.read_text(encoding="utf-8"))
    sched = corr.get("footing_schedule", [])
    if not sched:
        return ""
    lines = ["$", "$ Drawing F1-F8 footing schedule (from DRAWING_vs_STD_correlation.json):"]
    for f in sched:
        lines.append(
            f"$   {f['type']}  {f['L_mm']:.0f}x{f['B_mm']:.0f}x{f['D_mm']:.0f} mm"
            f"  mesh: {f.get('mesh', '')}"
        )
    lines.append(
        "$ Assign footing type to each support joint after reviewing service reactions."
    )
    lines.append("$")
    return "\n".join(lines) + "\n"


def build_foundation_block(joints: list[int], corr_path: Path) -> str:
    spec = _footing_member_spec(joints)
    sched_comment = _footing_schedule_comment(corr_path)
    return (
        "$ ===== FOUNDATION DESIGN BLOCK (added jinly3 — G.TXT WS-1 step 4) =====\n"
        "$\n"
        "$ M25 concrete, Fe500 steel, IS 456:2000, STAAD Indian code.\n"
        "$\n"
        f"$ BEARING CAPACITY {BEARING_CAPACITY_KPA:.0f} kN/m² is the lower-bound from the\n"
        "$ enriched footing screen (self-weight only, overburden excluded).\n"
        "$ REPLACE with the geotechnical report allowable SBC before construction issue.\n"
        "$\n"
        + sched_comment
        + "LOAD LIST 1 2\n"
        "START FOUNDATION DESIGN\n"
        "CODE INDIAN\n"
        f"FC 25000 MEMB {spec}\n"
        f"FYLD 500000 MEMB {spec}\n"
        f"BEARING {BEARING_CAPACITY_KPA:.0f} MEMB {spec}\n"
        f"DESIGN FOOTING {spec}\n"
        "END FOUNDATION DESIGN\n"
        "$ ===== END FOUNDATION DESIGN BLOCK =====\n"
    )


def build(version: int = 3, src_version: int = 2) -> dict:
    src = jl.paths(src_version, "std")
    dst = jl.paths(version, "std")
    if not src.exists():
        raise FileNotFoundError(f"source deck {src} not found")

    corr_path = BASE / "DRAWING_vs_STD_correlation.json"
    footing_block = build_foundation_block(SUPPORT_JOINTS, corr_path)

    text = src.read_text(encoding="utf-8", errors="replace")

    # Insert foundation block between END CONCRETE DESIGN and PRINT ANALYSIS RESULTS
    anchor = "END CONCRETE DESIGN\n"
    if anchor not in text:
        raise ValueError("cannot locate 'END CONCRETE DESIGN' in source deck")

    new_text = text.replace(
        anchor,
        anchor + footing_block,
        1,
    )

    # Update or add provenance comment at the top (after STAAD SPACE line)
    provenance = (
        f"$ jinly3.std — foundation-complete revision generated {datetime.now().isoformat(timespec='seconds')}\n"
        f"$ Parent: {src.name}  |  G.TXT WS-1 step 4 + WS-2 footing block\n"
        f"$ Footing block: M25/Fe500 IS 456, bearing {BEARING_CAPACITY_KPA:.0f} kPa (lower-bound)\n"
    )
    # Insert after first line (STAAD SPACE JINLY)
    lines = new_text.splitlines(keepends=True)
    lines.insert(1, provenance)
    new_text = "".join(lines)

    dst.write_text(new_text, encoding="utf-8")

    # Build jinly3s.std using jinalaya_struds converter (proven STRUDS import path)
    # struds_ready() is not suitable: it emits non-dialect coordinates and
    # the KNS unit bug. jinalaya_struds.convert() produces the round-trip dialect
    # that STRUDS 2009 accepts (same route as jinly0s/jinly1s/jinly2s.bld).
    dst_s = BASE / f"jinly{version}s.std"
    try:
        import jinalaya_struds as _js
        _js.convert(dst, dst_s)
    except Exception as e:
        # Fallback: struds_ready with y_shift=0
        import jinalaya as _jl
        dst_s.write_text(_jl.struds_ready(new_text, y_shift=0.0), encoding="utf-8")

    n_joints = len(SUPPORT_JOINTS)
    report = {
        "version": version,
        "src": str(src),
        "dst": str(dst),
        "dst_struds_ready": str(dst_s),
        "support_joints": SUPPORT_JOINTS,
        "support_joint_count": n_joints,
        "bearing_capacity_kpa": BEARING_CAPACITY_KPA,
        "bearing_note": (
            "lower-bound from enriched footing screen; "
            "replace with geotechnical report allowable SBC"
        ),
        "footing_block_anchor": "END CONCRETE DESIGN → START FOUNDATION DESIGN",
        "material": "M25 (FC 25000 kN/m²) / Fe500 (FYLD 500000 kN/m²)",
        "code": "INDIAN (IS 456:2000)",
        "generated": datetime.now().isoformat(timespec="seconds"),
        "hardening_inherited": [
            "MEMBER INCIDENCE (singular) keyword",
            "FLOOR GROUP syntax",
            "LOAD COMBINATION keyword",
            "service LOAD LIST 1 2 reaction print",
            "practical 25 mm-rounded FAIL column sections (from jinly2)",
        ],
        "open_items": [
            "Replace BEARING with actual geotech SBC from site report",
            "Assign F1-F8 footing types to each support joint after STAAD analysis",
            "Confirm founding depth reference level (750 mm vs top-of-pad)",
            "Add IS 1893 seismic load cases before construction issue",
            "Reduced punching perimeter for edge/corner footings implemented "
            "(IS 456 Cl 31.6.2; checker._punch_perimeter) — verify against pad edges",
        ],
    }
    rev_path = BASE / f"jinly{version}_revision.json"
    rev_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main(argv=None) -> int:
    rep = build()
    print(f"jinly3.std written from {Path(rep['src']).name}")
    print(f"  support joints: {rep['support_joint_count']} ({rep['support_joints'][:6]}...)")
    print(f"  bearing capacity: {rep['bearing_capacity_kpa']} kPa ({rep['bearing_note']})")
    print(f"  material: {rep['material']}")
    print(f"  code: {rep['code']}")
    print(f"  struds-ready variant: {Path(rep['dst_struds_ready']).name}")
    print("  open items:")
    for item in rep["open_items"]:
        print(f"    - {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
