#!/usr/bin/env python3
"""
RAJAT VILLA — Combined footing for C9 (FG9) + C2 (FG2)
Replaces the impractical 12.19 m strap beam (FG9 → FG2).

IS 456:2000 | IS 1904:2021 | M25/Fe415 | SBC=300 kN/m² gross

Problem:
  FG9 (C9, rear-mid) → FG2 (C2, front-mid): span = 12.19 m
  At this span a strap beam (depth ~850 mm, 11-T20 top) is impractical:
    - differential settlement risk
    - formwork cost
    - 12 m grade beam in a residential plot

Solution: combined rectangular footing under both columns.

Geometry:
  C9: Y=-21.914 m, X=9.379 m (rear boundary, edge-Y)
  C2: Y=-9.734  m, X=9.379 m (front boundary, edge-Y)
  Span centre-to-centre = 12.180 m (Y-direction)
  Both columns on the SAME X-line (X=9.379 m) → one rectangular pad.

Design method:
  Length L chosen so the footing centroid coincides with the load resultant
  → uniform pressure, no eccentricity moment on the pad itself.
  Width B from required area after L is set.
  IS 456 Cl 34, 31.6, 33.2.4; IS 1904:2021 Cl 15 and 18.
"""
import math, sys
from pathlib import Path

# ── add repo src/ to path so we can call design functions ────────────────────
ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "struds-design-automation" / "src"))

try:
    from struds.design.strap_footing import design_combined
    _have_struds = True
except ImportError:
    _have_struds = False

# ── Column data (STRUDS verified) ─────────────────────────────────────────────
# C9 (rear-mid edge-Y): Pu governs group design
P1_C9   = 1079.369   # kN  service (P1)
Pu_C9   = 1628.669   # kN  ultimate
b_C9    = 230        # mm  column b
l_C9    = 450        # mm  column l
Mx_C9   = 35.684     # kN·m
My_C9   = 0.000

# C2 (front-mid edge-Y): heaviest single column
P1_C2   = 1611.517   # kN
Pu_C2   = None       # C2 Pu not in RAJATFDR; estimate 1.5×P1
b_C2    = 300
l_C2    = 450
Mx_C2   = 25.237
My_C2   = 0.000

LF      = 1.5
Pu_C2_e = round(1.5 * P1_C2, 3)   # estimated
span_mm = 12_180     # mm  centre-to-centre
SBC     = 300.0      # kN/m² gross
FCK     = 25
FY      = 415
COV     = 50         # mm
BAR     = 16         # mm T16
GC      = 25.0; GS = 18.0; DF = 1800  # founding depth mm

# ── Manual combined footing design ───────────────────────────────────────────
def design():
    P1_total = P1_C9 + P1_C2

    # Resultant from C9 centre (C9 at y=0, C2 at y=span)
    x_r = P1_C2 * span_mm / P1_total   # mm from C9 face
    print(f"Resultant from C9 centre: {x_r:.0f} mm")

    # Footing length: extend OUTER=50mm beyond C9 boundary side
    OUTER = 50
    L = round(2 * (OUTER + x_r))  # mm, symmetric about resultant
    L = int(math.ceil(L / 25) * 25)
    print(f"Initial footing length L: {L} mm")

    # Width from required area (iterate for self-weight)
    D_est = 1200  # mm estimate
    def sw(L, B, D):
        return (GC * L/1000 * B/1000 * D/1000
                + 24 * (L/1000 + 0.3) * (B/1000 + 0.3) * 0.1
                + GS * L/1000 * B/1000 * max(0, (DF - D)/1000))

    for _ in range(50):
        Sw = sw(L, L, D_est)   # square guess for B
        B = int(math.ceil((P1_total + Sw) / SBC / (L / 1000) * 1000 / 25) * 25)
        B = max(B, max(b_C9, b_C2) + 2*OUTER)
        Sw2 = sw(L, B, D_est)
        q_avg = (P1_total + Sw2) / (L/1000 * B/1000)
        if q_avg <= SBC + 0.1:
            break
        L += 25

    # Update with final self-weight
    Sw_f = sw(L, B, D_est)
    P_tot = P1_total + Sw_f
    q_avg = P_tot / (L/1000 * B/1000)
    qu = LF * q_avg

    # Depth from punching under heavier column (C2)
    betaC = min(b_C2, l_C2) / max(b_C2, l_C2)
    ks = min(1.0, 0.5 + betaC)
    tau_pa = ks * 0.25 * math.sqrt(FCK) * 1000  # kN/m²

    D = 400
    for _ in range(80):
        d = D - COV - BAR//2
        per = 2 * (l_C2/1000 + d/1000 + b_C2/1000 + d/1000)  # 4-sided (interior)
        Vp = qu * max(0, L/1000 * B/1000 - (l_C2/1000 + d/1000)*(b_C2/1000 + d/1000))
        tv = Vp / (per * d/1000)
        # Cantilever (long direction = L, governs)
        cant = (L - span_mm) / 2  # mm — overhang beyond outer column
        V1 = qu * B/1000 * max(0, (cant - d)/1000)
        from struds.design.strap_footing import _tau_c
        Ax = max(qu * B/1000 * (cant/1000)**2 / 2 * 1e6 / (0.87*FY*(d-10)),
                 0.0012 * B * D)
        pt = Ax / (B * d) * 100
        ok = tv <= tau_pa and V1/(B/1000 * d/1000) <= _tau_c(pt)*1000
        if ok:
            break
        D += 25
        if D > 2000:
            break

    # Final values
    D = int(math.ceil(D/25)*25)
    d = D - COV - BAR//2
    Sw_f = sw(L, B, D)
    P_tot = P1_total + Sw_f
    q_avg = P_tot / (L/1000 * B/1000)
    qu = LF * q_avg
    aspect = max(L, B) / min(L, B)

    # Main longitudinal steel (along L under hogging between columns)
    Mu_max = qu * B/1000 * (span_mm/1000)**2 / 8   # kN·m approx sagging
    Ast_L = max(qu * B/1000 * (span_mm/1000)**2/8 * 1e6 / (0.87*FY*(d-10)),
                0.0012 * B * D)
    n_L = max(2, math.ceil(Ast_L / (math.pi*BAR**2/4)))
    spc_L = int((B - 2*COV) / max(n_L - 1, 1))

    # Transverse steel (along B, under each column)
    cant_t = (B - max(b_C9, b_C2)) / 2
    Ast_T = max(qu * L/1000 * (cant_t/1000)**2/2 * 1e6 / (0.87*FY*(d-10)),
                0.0012 * L * D)
    n_T = max(2, math.ceil(Ast_T / (math.pi*BAR**2/4)))
    spc_T = int((L - 2*COV) / max(n_T - 1, 1))

    result = {
        "arrangement": "COMBINED FOOTING",
        "columns": "C9 (FG9) + C2 (FG2)",
        "replaces": "FG9->FG2 strap beam (12.19 m span — impractical)",
        "L_mm": L, "B_mm": B, "D_mm": D,
        "aspect_LB": round(aspect, 2),
        "P1_total_kN": round(P1_total, 1),
        "q_avg_kPa": round(q_avg, 2),
        "q_limit_kPa": SBC,
        "sbc_ok": q_avg <= SBC + 0.5,
        "qu_kPa": round(qu, 2),
        "d_eff_mm": d,
        "steel_long": f"{n_L}-T{BAR}@{spc_L}mm (along L, bottom+top)",
        "steel_trans": f"{n_T}-T{BAR}@{spc_T}mm (along B)",
        "note_aspect": "PASS — L/B OK for combined footing" if aspect <= 2.5
                       else "REVIEW — L/B > 2.5, consider two separate footings",
        "note_practical": (
            "Combined footing preferred over 12 m strap: simpler construction, "
            "no differential settlement issue between pads, uniform pressure. "
            "Design hogging steel at top (between columns) and sagging at bottom "
            "(at column faces). Check differential settlement under unequal loads."
        ),
        "clauses": "IS 456:2000 Cl 34, 31.6, 33.2.4; IS 1904:2021 Cl 15, 18",
    }
    return result


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    r = design()

    out_lines = [
        "=" * 68,
        "RAJAT VILLA — COMBINED FOOTING: C9 (FG9) + C2 (FG2)",
        "Replaces: " + r["replaces"],
        "=" * 68,
        f"Footing size    : {r['L_mm']} x {r['B_mm']} x {r['D_mm']} mm",
        f"Aspect L/B      : {r['aspect_LB']}  ({r['note_aspect']})",
        f"P1 total        : {r['P1_total_kN']} kN (C9={P1_C9} + C2={P1_C2})",
        f"q avg           : {r['q_avg_kPa']} / {r['q_limit_kPa']} kN/m2  "
        f"{'OK' if r['sbc_ok'] else 'FAIL'}",
        f"qu factored     : {r['qu_kPa']} kN/m2",
        f"d effective     : {r['d_eff_mm']} mm",
        f"Steel long (L)  : {r['steel_long']}",
        f"Steel trans (B) : {r['steel_trans']}",
        "",
        r["note_practical"],
        "",
        "Clauses: " + r["clauses"],
        "=" * 68,
        "NOT a construction document — engineer sign-off required.",
    ]

    report_text = "\n".join(out_lines)
    print(report_text)

    out_path = Path(__file__).parent / "combined_FG2_FG9_result.txt"
    out_path.write_text(report_text, encoding="utf-8")
    print(f"\nReport written: {out_path}")
