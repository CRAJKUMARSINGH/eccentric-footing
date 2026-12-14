"""Combined footing FG2 + FG9 — replacement for the flagged 12.19 m strap.

Run from anywhere: inserts the package src/ on sys.path itself.

    python docs/tutorial_16_test/combined_footing_FG2_FG9.py

Data (RAJAT VILLA, STRUDS-verified schedule):
    C9 / FG9 : P1 = 1079.369 kN, column 230 x 450 mm, rear-mid position
    C2 / FG2 : P1 = 1611.517 kN, column 300 x 450 mm, front-mid position
    span centre-to-centre (Y direction) = 12180 mm
    SBC = 300 kN/m2 gross

The 12.19 m strap from FG9 to FG2 came out of strap_footing.design_strap()
with status REVIEW (long_span — consider combined footing). This script
designs the combined pad via design_combined(), prints geometry, uniform
pressure and steel, compares both options and writes a plain-text report to
combined_FG2_FG9_result.txt next to this script.
"""
from __future__ import annotations

import sys
from pathlib import Path

_PKG_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))

from struds.design.strap_footing import (  # noqa: E402
    STRAP_SPAN_MAX, design_combined, design_strap,
)

OUT = Path(__file__).resolve().parent / "combined_FG2_FG9_result.txt"

C9_P1 = 1079.369     # kN service
C2_P1 = 1611.517     # kN service
SPAN_CC_MM = 12180   # Y direction, centre-to-centre
SBC_KPA = 300.0      # gross


def main() -> None:
    combined = design_combined(
        P1_kN=C9_P1, P2_kN=C2_P1,
        col1_b=230, col1_l=450,          # C9 rear-mid
        col2_b=300, col2_l=450,          # C2 front-mid
        span_cc_mm=SPAN_CC_MM,
        sbc_kPa=SBC_KPA,
    )

    # Strap comparison: eccentricity the strap would carry for the FG9 edge
    # pad (pad half-length minus column half-depth minus boundary overhang),
    # column base moment WMx = 35.684 kNm about the strap axis.
    e_mm = int(1775 / 2 - 450 / 2 - 50)
    strap = design_strap(
        from_mark="FG9", to_mark="FG2", axis="y",
        span_cc_mm=SPAN_CC_MM, P1_kN=C9_P1, e_mm=e_mm,
        WM_kNm=35.684, col_perp_mm=230,
    )

    L = combined["L"]
    B = combined["B"]
    aspect = L / B
    aspect_ok = aspect < 2.5
    strap_viable = strap.status == "OK" and SPAN_CC_MM <= STRAP_SPAN_MAX
    if strap_viable:
        verdict = "STRAP still viable — keep the strap design"
    elif aspect_ok:
        verdict = "COMBINED preferred if L/B < 2.5 — satisfied here"
    else:
        verdict = (f"COMBINED preferred if L/B < 2.5 — NOT satisfied "
                   f"(L/B = {aspect:.2f}); the pad is slender: review a "
                   f"strap/raft/pile option with the engineer before issue")

    lines = [
        "COMBINED FOOTING FG2 + FG9 — strap replacement study",
        "=" * 64,
        f"columns     : C9 (FG9) P1={C9_P1} kN 230x450 rear-mid",
        f"              C2 (FG2) P1={C2_P1} kN 300x450 front-mid",
        f"span c/c    : {SPAN_CC_MM} mm (Y direction)",
        f"SBC         : {SBC_KPA} kN/m2 gross",
        "",
        "COMBINED PAD (design_combined)",
        f"  pad size          : {L} x {B} x {combined['D']} mm",
        f"  aspect L/B        : {aspect:.2f}",
        f"  uniform pressure  : {combined['q_avg']} kN/m2 (service incl. self-weight)",
        f"  bottom steel      : {combined['bars_long']}",
        f"  notes             : {'; '.join(combined['notes'])}",
        "",
        "STRAP OPTION (design_strap, for comparison)",
        f"  strap span        : {strap.span_mm} mm (max sensible {STRAP_SPAN_MAX} mm)",
        f"  Mu                : {strap.Mu_kNm} kNm",
        f"  beam section      : {strap.bw} x {strap.D} mm",
        f"  main bars         : {strap.n_bars}-T{strap.bar_dia}, "
        f"stirrups T{strap.stirrup_dia}@{strap.stirrup_spc}",
        f"  status            : {strap.status}",
        "",
        "DECISION RULE: COMBINED preferred if L/B < 2.5",
        f"VERDICT: {verdict}",
        "  The 12.19 m strap exceeds the 6 m practical band and stays REVIEW;",
        "  the combined pad replaces both boundary pads with one uniform-",
        "  pressure mat as long as the aspect ratio stays constructible.",
    ]

    text = "\n".join(lines)
    print(text)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"\nreport written: {OUT}")


if __name__ == "__main__":
    main()
