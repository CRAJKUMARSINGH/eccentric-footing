"""jinly4.std — concrete-fix revision (review required-actions, G.TXT WS-1).

jinly3 carries the foundation block (F1-F8 schedule, BEARING 174) and the
practical 25 mm-rounded column upsizes inherited from jinly2. The review
still lists concrete fixes that are NOT in any deck (see
``jinly_verdict_enriched.json`` → ``required_actions``):

  1. Beam cover 25 -> 30 mm on the 218 designed beams (IS 456 Table 16,
     moderate exposure).  STAAD's IS 456 design parameter for the clear cover
     to the main reinforcement is ``CLEAR`` (default 30 mm beams / 40 mm
     columns); the submitted (STRUDS) design used 25 mm.  This pass pins the
     beam cover to 0.030 m explicitly.
  2. Column minimum steel 0.8 % (IS 456 Cl. 26.5.3.1): 66 submitted columns
     are below the minimum.  STAAD's IS 456 re-design enforces the code
     minimum automatically, so the actionable deck artefact is the correction
     schedule.  The per-section added-bar schedule (from the enrichment) is
     embedded as a ``$`` comment block so the drafter can apply it.
  3. IS 1893 seismic case (zone III / Banswara, temple I = 1.5) — the deck had
     no lateral-load case (board F-01 critical).  Adds ``DEFINE 1893 LOAD``
     and EQ-X / EQ-Z load cases 5, 6 with the IS 1893 gravity+seismic
     load combinations 7-14, and includes them in the concrete-design
     LOAD LIST.
  4. Footing types F1-F8 + SBC: augments the inherited foundation-block
     schedule comment with the required net SBC per type (from the enriched
     footing screen); BEARING stays at the 174 kPa lower bound.

Naming: jinly4 is the first deck to carry the review's concrete fixes.
CLI
    python design-projects/rajat-villa/jinalaya/revise4.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jinalaya as jl  # noqa: E402

BASE = Path(__file__).resolve().parent

VERSION = 4
SRC_VERSION = 3

# ---- designed member lists (from the jinly3 DESIGN BEAM/COLUMN commands) ----
BEAM_SPEC = ("73 TO 95 97 99 101 103 105 107 109 111 TO 162 171 TO 192 201 202 "
             "207 219 TO 234 239 TO 242 245 TO 335")
COLUMN_SPEC = "1 TO 72 96 98 100 102 104 106 108 110 164 165 168 169 212 TO 217"

# ---- IS 1893 (Banswara, seismic zone III; temple importance factor) ----------
ZONE_FACTOR = 0.16       # IS 1893-1:2016 Table 3, zone III
RESPONSE_REDUCTION = 5.0  # SMRF, IS 1893 Table 9
IMPORTANCE = 1.5         # temple, IS 1893 Table 8

# ---- beam cover (IS 456 Table 16, moderate exposure) ------------------------
BEAM_COVER_M = 0.030     # 30 mm clear cover to the main reinforcement

# ---- footing bearing capacity (enriched footing screen lower bound) ---------
BEARING_CAPACITY_KPA = 174.0


def _range_tokens(mems: list[int]) -> list[str]:
    """Sorted member ids -> 'A TO B' / 'C' run-length tokens."""
    mems = sorted(set(mems))
    toks: list[str] = []
    i = 0
    while i < len(mems):
        j = i
        while j + 1 < len(mems) and mems[j + 1] == mems[j] + 1:
            j += 1
        if j - i >= 2:
            toks.append(f"{mems[i]} TO {mems[j]}")
            i = j + 1
        else:
            toks.extend(str(m) for m in mems[i:j + 1])
            i = j + 1
    return toks


def wrap_spec(head: str, members: list[int], width: int = 76) -> str:
    """STAAD statement with '-' line continuation kept within INPUT WIDTH."""
    lines: list[str] = []
    cur = head
    for tok in _range_tokens(members):
        if len(cur) + len(tok) + 1 > width and cur.strip() != head.strip():
            lines.append(cur.rstrip() + " -")
            cur = ""
        cur += tok + " "
    if cur.strip():
        lines.append(cur.rstrip())
    return "\n".join(lines)


def seismic_define_block() -> str:
    return (
        "$ ===== IS 1893 SEISMIC LOAD DEFINITION (added jinly4 — board F-01) =====\n"
        f"$ Zone III, Z = {ZONE_FACTOR}, R = {RESPONSE_REDUCTION} (SMRF), "
        f"I = {IMPORTANCE} (temple).\n"
        "$\n"
        "DEFINE 1893 LOAD\n"
        f"ZONE {ZONE_FACTOR} RF {RESPONSE_REDUCTION} I {IMPORTANCE} "
        "SS 1.0 ST 1.0 DM 0.05 DT 1.0\n"
        "END DEFINE 1893 LOAD\n"
    )


def seismic_load_cases() -> str:
    return (
        "$ ===== IS 1893 seismic load cases 5 (EQ-X) / 6 (EQ-Z) =====\n"
        "LOAD 5 LOADTYPE SEISMIC TITLE EQ X\n"
        "1893 LOAD X 1.0\n"
        "LOAD 6 LOADTYPE SEISMIC TITLE EQ Z\n"
        "1893 LOAD Z 1.0\n"
    )


def seismic_combinations() -> str:
    return (
        "$ ===== IS 1893 gravity + seismic load combinations 7-14 =====\n"
        "LOAD COMBINATION 7 1.5(DL+EQX)\n"
        "1 1.5 5 1.5\n"
        "LOAD COMBINATION 8 1.5(DL-EQX)\n"
        "1 1.5 5 -1.5\n"
        "LOAD COMBINATION 9 1.5(DL+EQZ)\n"
        "1 1.5 6 1.5\n"
        "LOAD COMBINATION 10 1.5(DL-EQZ)\n"
        "1 1.5 6 -1.5\n"
        "LOAD COMBINATION 11 1.2(DL+LL+EQX)\n"
        "1 1.2 2 1.2 5 1.2\n"
        "LOAD COMBINATION 12 1.2(DL+LL-EQX)\n"
        "1 1.2 2 1.2 5 -1.2\n"
        "LOAD COMBINATION 13 1.2(DL+LL+EQZ)\n"
        "1 1.2 2 1.2 6 1.2\n"
        "LOAD COMBINATION 14 1.2(DL+LL-EQZ)\n"
        "1 1.2 2 1.2 6 -1.2\n"
    )


def _min_steel_groups() -> list[dict]:
    """Group the below-minimum columns by (section, bars to add)."""
    p = BASE / "jinly_verdict_enriched.json"
    if not p.exists():
        return []
    cols = (json.loads(p.read_text(encoding="utf-8"))
            .get("corrections", {}).get("columns", []))
    groups: dict[tuple, dict] = {}
    for c in cols:
        key = (c.get("section_mm"), c.get("add_bars_dia_mm"),
               c.get("add_bars_count"), c.get("steel_pct"))
        g = groups.setdefault(key, {"members": [], "deficit": c.get("deficit_mm2"),
                                    "options": c.get("bar_options") or []})
        g["members"].append(c["member"])
    return [{"key": k, **v} for k, v in groups.items()]


def _comment_members(prefix: str, members: list[int], width: int = 79) -> str:
    """Wrap a member list as ``$`` comment line(s) within INPUT WIDTH."""
    lines: list[str] = []
    cur = prefix
    for tok in _range_tokens(members):
        if len(cur) + len(tok) + 1 > width and cur.strip() != prefix.strip():
            lines.append(cur.rstrip())
            cur = prefix
        cur += tok + " "
    if cur.strip():
        lines.append(cur.rstrip())
    return "\n".join(lines)


def min_steel_schedule() -> str:
    """STAAD comment block documenting the column min-steel correction."""
    groups = _min_steel_groups()
    lines = [
        "$ ===== COLUMN MINIMUM STEEL CORRECTION (IS 456 Cl. 26.5.3.1, 0.8%) =====",
        "$ The STAAD IS 456 re-design enforces the 0.8% minimum automatically.",
        "$ The submitted sections below are under the minimum; apply the added",
        "$ bars in the schedule while detailing.",
    ]
    for g in groups:
        sec, dia, cnt, pct = g["key"]
        if sec is None:
            lines.append(_comment_members("$   memb ", g["members"]))
            lines.append("$      section not parsed, re-check vs the drawing schedule")
            continue
        add = f"add {cnt} x {dia:.0f}\u00f8" if cnt else "add bars"
        per = g["options"][0] if g["options"] else ""
        lines.append(
            f"$   {sec}  steel {pct:.2f}%  deficit {g['deficit']} mm\u00b2  "
            f"{add} ({per})")
        lines.append(_comment_members("$   memb ", g["members"]))
    lines.append("$ ===== END COLUMN MINIMUM STEEL CORRECTION =====")
    return "\n".join(lines) + "\n"


def footing_sbc_note() -> str:
    """Per-type required net SBC rows appended to the footing schedule."""
    p = BASE / "jinly_verdict_enriched.json"
    rows = []
    if p.exists():
        fs = (json.loads(p.read_text(encoding="utf-8")).get("footing_screen", {}))
        rows = fs.get("rows", [])
    if not rows:
        return ""
    out = ["$ Required net SBC per footing type (worst reaction, no overburden):"]
    for r in rows:
        out.append(f"$   {r['type']}  {r['size_mm']} mm  ->  "
                   f"{r['required_sbc_kpa_under_worst_reaction']} kPa")
    return "\n".join(out) + "\n"


def build(version: int = VERSION, src_version: int = SRC_VERSION) -> dict:
    src = jl.paths(src_version, "std")
    dst = jl.paths(version, "std")
    if not src.exists():
        raise FileNotFoundError(f"source deck {src} not found")
    text = src.read_text(encoding="utf-8", errors="replace")

    beams = jl.expand_members(BEAM_SPEC)
    columns = jl.expand_members(COLUMN_SPEC)

    # 1. seismic definition (before the first load case)
    anchor_load = "LOAD 1 LOADTYPE DEAD  TITLE DL"
    if anchor_load not in text:
        raise ValueError("cannot locate 'LOAD 1 LOADTYPE DEAD' anchor")
    text = text.replace(anchor_load, seismic_define_block() + anchor_load, 1)

    # 2. seismic load cases (after LOAD 2, before the first combination)
    anchor_comb1 = "LOAD COMBINATION 3 1.1(DL+LL)"
    if anchor_comb1 not in text:
        raise ValueError("cannot locate 'LOAD COMBINATION 3' anchor")
    text = text.replace(anchor_comb1, seismic_load_cases() + anchor_comb1, 1)

    # 3. seismic combinations (after the 1.5(DL+LL) combination)
    anchor_comb2 = "LOAD COMBINATION 4 1.5(DL+LL)\n1 1.5 2 1.5\n"
    if anchor_comb2 not in text:
        raise ValueError("cannot locate 'LOAD COMBINATION 4' anchor")
    text = text.replace(anchor_comb2, anchor_comb2 + seismic_combinations(), 1)

    # 4. beam cover 30 mm + column min-steel schedule inside the design block
    anchor_fysec = "FYSEC 500000 ALL\n"
    if anchor_fysec not in text:
        raise ValueError("cannot locate 'FYSEC 500000 ALL' anchor")
    cover_stmt = wrap_spec(f"CLEAR {BEAM_COVER_M:.3f} MEMB ", beams)
    text = text.replace(
        anchor_fysec,
        anchor_fysec
        + f"$ Beam clear cover {BEAM_COVER_M*1000:.0f} mm (IS456 T16 moderate) "
        "25->30 mm\n"
        + cover_stmt + "\n",
        1,
    )

    # 5. include the seismic combinations in the design load list
    anchor_design = "LOAD LIST 3 4\nSTART CONCRETE DESIGN"
    if anchor_design not in text:
        raise ValueError("cannot locate 'LOAD LIST 3 4' design anchor")
    text = text.replace(
        anchor_design,
        min_steel_schedule() + "LOAD LIST 3 4 7 TO 14\nSTART CONCRETE DESIGN",
        1,
    )

    # 6. augment the footing schedule with the per-type required SBC
    anchor_foot = ("$ Assign footing type to each support joint after "
                   "reviewing service reactions.\n")
    if anchor_foot in text:
        text = text.replace(anchor_foot, anchor_foot + footing_sbc_note(), 1)

    # 7. provenance header (after 'STAAD SPACE JINLY')
    provenance = (
        f"$ jinly4.std — concrete-fix revision generated "
        f"{datetime.now().isoformat(timespec='seconds')}\n"
        f"$ Parent: {src.name}  |  review required-actions (jinly_verdict_enriched)\n"
        f"$ Fixes: beam cover {BEAM_COVER_M*1000:.0f} mm; column min steel 0.8 % "
        "schedule;\n"
        f"$        IS 1893 seismic (zone III, Z={ZONE_FACTOR}, I={IMPORTANCE}, "
        f"R={RESPONSE_REDUCTION}); footing F1-F8 + SBC\n"
    )
    lines = text.splitlines(keepends=True)
    lines.insert(1, provenance)
    text = "".join(lines)

    dst.write_text(text, encoding="utf-8")

    # struds-ready dialect variant (same proven route as jinly0s/jinly3s)
    dst_s = BASE / f"jinly{version}s.std"
    struds_dropped = None
    try:
        import jinalaya_struds as _js
        struds_dropped = _js.convert(dst, dst_s)
    except Exception:
        dst_s.write_text(jl.struds_ready(text, y_shift=0.0), encoding="utf-8")

    report = {
        "version": version,
        "src": str(src),
        "dst": str(dst),
        "dst_struds_ready": str(dst_s),
        "struds_variant": {
            "path": str(dst_s),
            "note": "STRUDS .std dialect has no IS 1893 seismic equivalent; the "
                    "seismic cases/combo are carried only in jinly4.std",
            "dropped": struds_dropped,
        },
        "generated": datetime.now().isoformat(timespec="seconds"),
        "fixes": {
            "beam_cover": {
                "members": len(beams),
                "was_mm": 25.0,
                "now_mm": BEAM_COVER_M * 1000,
                "statement": f"CLEAR {BEAM_COVER_M:.3f} MEMB <{len(beams)} beams>",
                "basis": "IS 456 Table 16 moderate exposure; STAAD IS456 "
                         "design parameter CLEAR (default 30 mm beams)",
            },
            "column_min_steel": {
                "designed_columns": len(columns),
                "below_minimum": sum(len(g["members"])
                                     for g in _min_steel_groups()),
                "minimum_pct": 0.8,
                "basis": "IS 456 Cl. 26.5.3.1; STAAD IS 456 re-design enforces "
                         "the minimum, correction schedule embedded as comments",
                "schedule_source": "jinly_verdict_enriched.json corrections.columns",
            },
            "seismic": {
                "code": "IS 1893-1:2016",
                "zone": "III",
                "zone_factor": ZONE_FACTOR,
                "response_reduction": RESPONSE_REDUCTION,
                "importance_factor": IMPORTANCE,
                "load_cases": [5, 6],
                "combinations": list(range(7, 15)),
                "basis": "board F-01; temple I=1.5; SMRF R=5.0",
            },
            "footing": {
                "types": ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"],
                "bearing_capacity_kpa": BEARING_CAPACITY_KPA,
                "note": "per-type required SBC added to the schedule comment; "
                        "BEARING stays at the 174 kPa lower bound",
            },
        },
        "open_items": [
            "Replace BEARING with the actual geotechnical allowable SBC",
            "Assign F1-F8 footing types to each support joint after analysis "
            "(support -> type map unknown)",
            "Confirm the IS 1893 zone/importance with the designer "
            "(Banswara zone III, temple I=1.5 assumed)",
            "Include seismic service combinations in footing sizing "
            "(footings currently sized on gravity LOAD LIST 1 2)",
            "Reconcile the deck grid with the drawing grid (3 bays drift)",
        ],
    }
    (BASE / f"jinly{version}_revision.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    return report


def main(argv=None) -> int:
    rep = build()
    print(f"jinly4.std written from {Path(rep['src']).name}")
    for name, fx in rep["fixes"].items():
        print(f"  fix: {name}")
        for k, v in fx.items():
            print(f"    {k}: {v}")
    print("  struds-ready variant:", Path(rep["dst_struds_ready"]).name)
    print("  open items:")
    for item in rep["open_items"]:
        print(f"    - {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
