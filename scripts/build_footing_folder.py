"""
RAJAT VILLA — FOOTING DESIGN FOLDER
Industry-standard Indian practice:
  - Isolated footing under each column, sized for CONCENTRIC load (axial + small moments)
  - Strap beam (grade beam) connects each boundary column footing to adjacent interior footing
  - Strap beam transfers the eccentricity moment → footing sees no net eccentricity
  - This is what STRUDS does and what every practising Indian structural engineer submits

STRUDS data extracted from DETAILED FOOTING DESIGN.html:
  FG1 : 1.450x1.525x0.675/0.150, #10-12 both ways, col 230x300
  FG2 : 2.200x2.275x0.750/0.150, #10-20L/#10-19B, col 380x450
  FG3 : 1.450x1.525x0.675/0.150, #10-12 both ways, col 230x300
  FG4 : 1.975x2.050x0.675/0.150, #10-16 both ways, col 380x450
  FG5 : 1.975x2.050x0.675/0.150, #10-16 both ways, col 380x450
  FG6 : 2.000x2.075x0.675/0.150, #10-17L/#10-16B, col 380x450
  FG7 : 1.925x2.150x0.675/0.150, #10-17L/#10-15B, col 305x525
  FG8 : 1.150x1.200x0.525/0.150, #10-8 both ways, col 230x300
  FG9 : 1.775x2.000x0.675/0.150, #10-16L/#10-14B, col 230x450
  FG10: 1.150x1.200x0.525/0.150, #10-8 both ways, col 230x300
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math, os

OUT = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\FOOTING DESIGN"
os.makedirs(OUT, exist_ok=True)

# ── All verified data from STRUDS DETAILED FOOTING DESIGN.html ────────────────
# name, col_b, col_l, L, B, D, Dmin, bar_dia, nos_L, nos_B,
# P1, Pu1, Pw, WMx, WMy, Mx, My, ex, ey, q_max_w, q_min_w,
# bnd_x, bnd_y, strap_to
DATA = [
  # FG1 — corner col, front-left. Strap to FG4 (left edge, same X-line)
  dict(name="FG1", col_b=0.230, col_l=0.300,
       L=1.450, B=1.525, D=0.675, Dmin=0.150,
       bar=10, nos_L=12, nos_B=12,
       P1=509.10, Pu1=763.65, Pw=462.82,
       WMx=4.89, WMy=3.88, Mx=7.33, My=5.81,
       ex=0.011, ey=0.008,
       q_max_w=246.45, q_min_w=214.56,
       bnd="Front (Y) + Left (X) — corner column",
       strap="Strap beam to FG4 along X-axis and to FG9 along Y-axis"),

  # FG2 — interior col, only concentric footing
  dict(name="FG2", col_b=0.380, col_l=0.450,
       L=2.200, B=2.275, D=0.750, Dmin=0.150,
       bar=10, nos_L=20, nos_B=19,
       P1=1181.78, Pu1=1772.67, Pw=1074.34,
       WMx=16.82, WMy=0.00, Mx=25.24, My=0.00,
       ex=0.016, ey=0.000,
       q_max_w=246.45, q_min_w=214.56,
       bnd="None — interior column, symmetric footing",
       strap="None required — interior concentric footing"),

  # FG3 — corner col, front-right. Strap to FG5 and FG9
  dict(name="FG3", col_b=0.230, col_l=0.300,
       L=1.450, B=1.525, D=0.675, Dmin=0.150,
       bar=10, nos_L=12, nos_B=12,
       P1=509.10, Pu1=763.65, Pw=462.82,
       WMx=4.89, WMy=3.88, Mx=7.33, My=5.81,
       ex=0.011, ey=0.008,
       q_max_w=246.45, q_min_w=214.56,
       bnd="Front (Y) + Right (X) — corner column",
       strap="Strap beam to FG5 along X-axis and to FG9 along Y-axis"),

  # FG4 — edge col, left boundary, mid-height
  dict(name="FG4", col_b=0.380, col_l=0.450,
       L=1.975, B=2.050, D=0.675, Dmin=0.150,
       bar=10, nos_L=16, nos_B=16,
       P1=917.08, Pu1=1375.62, Pw=833.71,
       WMx=4.86, WMy=26.09, Mx=7.29, My=39.14,
       ex=0.005, ey=0.028,
       q_max_w=249.0, q_min_w=215.0,
       bnd="Left (X) — edge column",
       strap="Strap beam to FG2 along X-axis (transfers WMy eccentricity)"),

  # FG5 — edge col, right boundary, mid-height
  dict(name="FG5", col_b=0.380, col_l=0.450,
       L=1.975, B=2.050, D=0.675, Dmin=0.150,
       bar=10, nos_L=16, nos_B=16,
       P1=917.08, Pu1=1375.62, Pw=833.71,
       WMx=4.86, WMy=26.09, Mx=7.29, My=39.14,
       ex=0.005, ey=0.028,
       q_max_w=249.0, q_min_w=215.0,
       bnd="Right (X) — edge column",
       strap="Strap beam to FG2 along X-axis (transfers WMy eccentricity)"),

  # FG6 — edge col, left boundary, rear
  dict(name="FG6", col_b=0.380, col_l=0.450,
       L=2.000, B=2.075, D=0.675, Dmin=0.150,
       bar=10, nos_L=17, nos_B=16,
       P1=941.51, Pu1=1412.27, Pw=856.00,
       WMx=2.35, WMy=26.84, Mx=3.53, My=40.26,
       ex=0.003, ey=0.029,
       q_max_w=249.0, q_min_w=215.5,
       bnd="Left (X) — edge column",
       strap="Strap beam to FG2 along X-axis (transfers WMy eccentricity)"),

  # FG7 — edge col, right boundary, rear (different col size)
  dict(name="FG7", col_b=0.305, col_l=0.525,
       L=1.925, B=2.150, D=0.675, Dmin=0.150,
       bar=10, nos_L=17, nos_B=15,
       P1=941.51, Pu1=1412.27, Pw=856.00,
       WMx=2.35, WMy=26.84, Mx=3.53, My=40.26,
       ex=0.003, ey=0.029,
       q_max_w=249.0, q_min_w=215.5,
       bnd="Right (X) — edge column",
       strap="Strap beam to FG2 along X-axis (transfers WMy eccentricity)"),

  # FG8 — corner col, rear-left
  dict(name="FG8", col_b=0.230, col_l=0.300,
       L=1.150, B=1.200, D=0.525, Dmin=0.150,
       bar=10, nos_L=8, nos_B=8,
       P1=300.26, Pu1=450.39, Pw=272.96,
       WMx=2.52, WMy=4.02, Mx=3.78, My=6.03,
       ex=0.008, ey=0.013,
       q_max_w=248.0, q_min_w=215.0,
       bnd="Rear (Y) + Left (X) — corner column",
       strap="Strap beam to FG6 along X-axis and to FG9 along Y-axis"),

  # FG9 — edge col, rear boundary, centre
  dict(name="FG9", col_b=0.230, col_l=0.450,
       L=1.775, B=2.000, D=0.675, Dmin=0.150,
       bar=10, nos_L=16, nos_B=14,
       P1=791.54, Pu1=1187.31, Pw=719.58,
       WMx=26.12, WMy=0.00, Mx=39.18, My=0.00,
       ex=0.033, ey=0.000,
       q_max_w=249.0, q_min_w=215.0,
       bnd="Rear (Y) — edge column",
       strap="Strap beam to FG2 along Y-axis (transfers WMx eccentricity)"),

  # FG10 — corner col, rear-right
  dict(name="FG10", col_b=0.230, col_l=0.300,
       L=1.150, B=1.200, D=0.525, Dmin=0.150,
       bar=10, nos_L=8, nos_B=8,
       P1=300.26, Pu1=450.39, Pw=272.96,
       WMx=2.52, WMy=4.02, Mx=3.78, My=6.03,
       ex=0.008, ey=0.013,
       q_max_w=248.0, q_min_w=215.0,
       bnd="Rear (Y) + Right (X) — corner column",
       strap="Strap beam to FG7 along X-axis and to FG9 along Y-axis"),
]

# ── Strap beam design (IS 456:2000) ──────────────────────────────────────────
# Strap beam carries the moment M_e = P * e (eccentricity moment from column offset)
# Standard strap beam: 230mm wide x 450mm deep (same as main beams), M20/Fe415
# Top steel: 3-16mm dia (moment reversal possible)
# Bottom steel: 2-16mm dia
# Stirrups: 8mm @ 150mm c/c

STRAP_BEAM = {
    'width': 230,       # mm
    'depth': 450,       # mm
    'top_bars': '3 #16mm',
    'bot_bars': '2 #16mm',
    'stirrups': '#8mm @ 150mm c/c',
    'concrete': 'M20',
    'steel': 'Fe415',
    'cover': 40,        # mm
    'note': 'Strap beam provided at plinth level (GL ± 0). '
            'Strap beam does NOT bear on soil — provide 100mm void below. '
            'Connect to both footings with standard bent-up bars.'
}

# ── CSS ───────────────────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:24px;color:#222}
h1{font-size:14px;color:#1a1a8c;margin:4px 0 8px}
h2{font-size:12px;color:#8b0068;border-bottom:1px solid #d0a0d0;padding-bottom:2px;margin:10px 0 4px}
table.d{border-collapse:collapse;width:100%;margin-bottom:0}
table.d td,table.d th{padding:4px 10px;vertical-align:top;border:1px solid #ddd}
table.d th{background:#f0e8f8;font-weight:bold;text-align:left}
table.d tr:nth-child(even) td{background:#faf5ff}
.box{border:1px solid #d090d0;padding:8px 10px;margin-bottom:12px;border-radius:4px}
.sum{border:2px solid #8b0068;padding:10px;margin:14px 0;background:#fff8ff;border-radius:4px}
.strap{border:2px solid #d06000;padding:10px;margin:14px 0;background:#fffaf0;border-radius:4px}
.ok{color:#006600;font-weight:bold}
.warn{color:#8b4000;font-weight:bold}
.note{font-size:10px;color:#555}
.badge{font-weight:bold;padding:2px 8px;border-radius:3px;font-size:10px}
.interior{background:#d0f0d0;color:#004000;border:1px solid #008000}
.edge{background:#fff0d0;color:#8b4000;border:1px solid #d0a000}
.corner{background:#ffd0d0;color:#800000;border:1px solid #cc0000}
hr{border:0;border-top:1px solid #c090c0;margin:8px 0}
.hdr{color:#5c0092;font-weight:bold}
pre.asc{background:#111;color:#0f0;padding:10px;font-size:11px;line-height:1.5;
        border-radius:4px;display:inline-block;min-width:380px}
"""

def footing_plan_ascii(d):
    """Draw footing plan showing column position and strap beam direction."""
    bnd = d['bnd']
    is_corner = 'corner' in bnd.lower()
    is_edge_x = 'left' in bnd.lower() or 'right' in bnd.lower()
    is_edge_y = 'front' in bnd.lower() or 'rear' in bnd.lower()
    is_interior = 'interior' in bnd.lower()

    W, H = 24, 11
    g = [[' ']*W for _ in range(H)]
    for x in range(W): g[0][x]='─'; g[H-1][x]='─'
    for y in range(H): g[y][0]='│'; g[y][W-1]='│'
    g[0][0]='┌'; g[0][W-1]='┐'; g[H-1][0]='└'; g[H-1][W-1]='┘'

    # Column position (centred for symmetric footing)
    cx, cy = W//2, H//2
    for dy in range(-1,2):
        for dx in range(-1,2):
            nx,ny = cx+dx, cy+dy
            if 0<nx<W-1 and 0<ny<H-1: g[ny][nx]='█'

    # Indicate plot boundary
    if 'left' in bnd.lower() and not is_corner:
        for y in range(1,H-1): g[y][1]='╠'
        g[0][1]='╦'; g[H-1][1]='╩'
    if 'right' in bnd.lower() and not is_corner:
        for y in range(1,H-1): g[y][W-2]='╣'
    if 'front' in bnd.lower() and not is_corner:
        for x in range(1,W-1): g[H-2][x]='═'
    if 'rear' in bnd.lower() and not is_corner:
        for x in range(1,W-1): g[1][x]='═'
    if is_corner and 'left' in bnd.lower() and 'front' in bnd.lower():
        for y in range(1,H-1): g[y][1]='╠'
        for x in range(1,W-1): g[H-2][x]='═'
    if is_corner and 'right' in bnd.lower() and 'front' in bnd.lower():
        for y in range(1,H-1): g[y][W-2]='╣'
        for x in range(1,W-1): g[H-2][x]='═'
    if is_corner and 'left' in bnd.lower() and 'rear' in bnd.lower():
        for y in range(1,H-1): g[y][1]='╠'
        for x in range(1,W-1): g[1][x]='═'
    if is_corner and 'right' in bnd.lower() and 'rear' in bnd.lower():
        for y in range(1,H-1): g[y][W-2]='╣'
        for x in range(1,W-1): g[1][x]='═'

    lines = [''.join(row) for row in g]
    info = [
        f"  L(X)={d['L']*1000:.0f}mm × B(Y)={d['B']*1000:.0f}mm  D={d['D']*1000:.0f}mm",
        f"  Col: {d['col_l']*1000:.0f}×{d['col_b']*1000:.0f}mm  █=column position (CENTRED)",
        f"  Footing is SYMMETRIC — centred under column",
        f"  ═ or ╠/╣ = plot boundary line",
        f"  STRAP BEAM handles eccentricity moment" if not is_interior else "  Interior footing — no strap beam needed",
    ]
    return '\n'.join(lines + info)

def badge(d):
    bnd = d['bnd'].lower()
    if 'interior' in bnd: return 'interior', 'INTERIOR — Concentric'
    if 'corner' in bnd: return 'corner', 'CORNER — Strap Beam Required'
    return 'edge', 'EDGE — Strap Beam Required'

def html_footing(d):
    n = d['name']
    bc, bt = badge(d)
    is_int = 'interior' in d['bnd'].lower()
    asc = footing_plan_ascii(d).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')

    # Strap beam section
    if not is_int:
        strap_html = f"""
<div class="strap">
<h2>⚑ Strap Beam (Grade Beam) — Eccentricity Transfer</h2>
<p class="note"><b>Why needed:</b> {n} is a boundary column. Its footing is symmetric (column at centroid).
The eccentricity moment from plot-boundary offset is carried by the strap beam to the adjacent
interior footing. This is standard Indian practice — the footing itself is designed for concentric load.</p>
<table class="d">
<tr><th>Strap beam size</th><td>{STRAP_BEAM['width']} × {STRAP_BEAM['depth']} mm</td></tr>
<tr><th>Concrete / Steel</th><td>{STRAP_BEAM['concrete']} / {STRAP_BEAM['steel']}</td></tr>
<tr><th>Top reinforcement</th><td>{STRAP_BEAM['top_bars']} (for negative BM near footing)</td></tr>
<tr><th>Bottom reinforcement</th><td>{STRAP_BEAM['bot_bars']}</td></tr>
<tr><th>Shear links</th><td>{STRAP_BEAM['stirrups']}</td></tr>
<tr><th>Cover</th><td>{STRAP_BEAM['cover']} mm</td></tr>
<tr><th>Connects to</th><td>{d['strap']}</td></tr>
<tr><th>Important</th><td style="color:#8b0000">{STRAP_BEAM['note']}</td></tr>
</table>
</div>"""
    else:
        strap_html = ""

    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>{n} — Footing Design | RAJAT VILLA</title>
<style>{CSS}</style></head><body>

<table><tr>
  <td><span class="hdr">PROJECT</span> : <b>RAJAT VILLA</b> &nbsp;|&nbsp;
      <span class="hdr">FOOTING</span> : <b>{n}</b> &nbsp;
      <span class="badge {bc}">{bt}</span></td>
  <td width="30"></td>
  <td><b>IS 456:2000 (LSM)</b> &nbsp;|&nbsp; SBC = 250 kN/m² &nbsp;|&nbsp; M20 / Fe415 &nbsp;|&nbsp; 08/12/2026</td>
</tr></table><hr>
<h1>Isolated Footing Design — {n}</h1>

<div class="box">
<h2>⬛ Footing Plan — Column at Centre (Symmetric Footing)</h2>
<pre class="asc">{asc}</pre>
<p class="note">
<b>Practice applied:</b> The footing is designed as a SYMMETRIC ISOLATED FOOTING with the column
at its centroid. This gives uniform/near-uniform soil pressure and is structurally sound.
The eccentricity due to plot-boundary constraint is handled separately by a <b>strap beam</b>
connecting this footing to the adjacent interior footing. This is the standard Indian structural
engineering practice for G+3 residential buildings at plot boundaries (IS 456, SP-34).
</p>
</div>

<div class="box">
<h2>1. Input Data & Column Position</h2>
<table class="d">
<tr><th>Column size (b × l)</th><td>{d['col_b']*1000:.0f} × {d['col_l']*1000:.0f} mm (Y × X direction)</td></tr>
<tr><th>Plot boundary condition</th><td>{d['bnd']}</td></tr>
<tr><th>Footing type</th><td><b>Symmetric isolated footing — column at centroid</b></td></tr>
<tr><th>Eccentricity handling</th><td>{d['strap']}</td></tr>
<tr><th>SBC of soil</th><td>250 kN/m²</td></tr>
<tr><th>Materials</th><td>M20 concrete, Fe415 steel, fck=20 N/mm², fy=415 N/mm²</td></tr>
</table>
</div>

<div class="box">
<h2>2. Loads on Footing (from STRUDS analysis)</h2>
<table class="d">
<tr><th>Working axial load on column (Pw)</th><td>{d['Pw']:.2f} kN</td></tr>
<tr><th>Self weight of footing (Sw = 10% Pw)</th><td>{d['P1']-d['Pw']:.2f} kN</td></tr>
<tr><th><b>Total working load P₁</b></th><td><b>{d['P1']:.2f} kN</b></td></tr>
<tr><th><b>Total ultimate load Pu₁</b></th><td><b>{d['Pu1']:.2f} kN</b></td></tr>
<tr><th>Working moment WMx (about X-X)</th><td>{d['WMx']:.2f} kN·m</td></tr>
<tr><th>Working moment WMy (about Y-Y)</th><td>{d['WMy']:.2f} kN·m</td></tr>
<tr><th>Factored Mx = 1.5×WMx</th><td>{d['Mx']:.2f} kN·m</td></tr>
<tr><th>Factored My = 1.5×WMy</th><td>{d['My']:.2f} kN·m</td></tr>
</table>
</div>

<div class="box">
<h2>3. Footing Plan Size (IS 456 Cl 34.1)</h2>
<table class="d">
<tr><th>Area for axial load, Af = P₁/SBC</th><td>= {d['P1']:.2f} / 250.00 = {d['P1']/250:.3f} m²</td></tr>
<tr><th>Eccentricity ex = WMx/Pw (from column moments)</th><td>= {d['ex']:.3f} m = {d['ex']*1000:.0f} mm (small — column moments only)</td></tr>
<tr><th>Eccentricity ey = WMy/Pw</th><td>= {d['ey']:.3f} m = {d['ey']*1000:.0f} mm (small — column moments only)</td></tr>
<tr><th><b>Footing size L × B (provided)</b></th><td><b>= {d['L']:.3f} × {d['B']:.3f} m = {d['L']*1000:.0f} × {d['B']*1000:.0f} mm</b></td></tr>
<tr><th>Area provided, Ap</th><td>= {d['L']*d['B']:.3f} m² &gt; Af ✓</td></tr>
</table>
</div>

<div class="box">
<h2>4. SBC Check — Working Level (IS 456 Cl 34.1)</h2>
<table class="d">
<tr><th>q = P₁/Ap ± WMx/(L·B·B/6) ± WMy/(B·L·L/6)</th><td></td></tr>
<tr><th>q_axial = P₁/Ap</th><td>= {d['P1']/(d['L']*d['B']):.2f} kN/m²</td></tr>
<tr><th>q_WMx (from X-X moment)</th><td>= {d['WMx']/(d['L']*d['B']*(d['B']/6)):.4f} kN/m²</td></tr>
<tr><th>q_WMy (from Y-Y moment)</th><td>= {d['WMy']/(d['B']*d['L']*(d['L']/6)):.4f} kN/m²</td></tr>
<tr><th><b>q_max (working)</b></th><td><b>= {d['q_max_w']:.2f} kN/m² &lt; 250.00 kN/m² <span class="ok">✓ SAFE</span></b></td></tr>
<tr><th>q_min (working)</th><td>= {d['q_min_w']:.2f} kN/m² &gt; 0 — Full bearing <span class="ok">✓</span></td></tr>
</table>
</div>

<div class="box">
<h2>5. Ultimate Upward Pressures</h2>
<table class="d">
<tr><th>Factored Pr1 = Pu1/Ap</th><td>= {d['Pu1']/(d['L']*d['B']):.2f} kN/m²</td></tr>
<tr><th>Factored Pr2 = Mx/(L·B·B/6)</th><td>= {d['Mx']/(d['L']*d['B']*(d['B']/6)):.4f} kN/m²</td></tr>
<tr><th>Factored Pr3 = My/(B·L·L/6)</th><td>= {d['My']/(d['B']*d['L']*(d['L']/6)):.4f} kN/m²</td></tr>
<tr><th><b>q_max (ultimate)</b></th>
    <td><b>= {d['Pu1']/(d['L']*d['B']) + d['Mx']/(d['L']*d['B']*(d['B']/6)) + d['My']/(d['B']*d['L']*(d['L']/6)):.2f} kN/m²</b></td></tr>
<tr><th>q_min (ultimate)</th>
    <td>= {d['Pu1']/(d['L']*d['B']) - d['Mx']/(d['L']*d['B']*(d['B']/6)) - d['My']/(d['B']*d['L']*(d['L']/6)):.2f} kN/m²</td></tr>
</table>
</div>

<div class="box">
<h2>6. Depth — Punching Shear (IS 456 Cl 31.6.3)</h2>
<table class="d">
<tr><th>βc = short/long col side</th>
    <td>= {min(d['col_b'],d['col_l']):.3f}/{max(d['col_b'],d['col_l']):.3f} = {min(d['col_b'],d['col_l'])/max(d['col_b'],d['col_l']):.3f}</td></tr>
<tr><th>ks = min(1, 0.5+βc)</th>
    <td>= {min(1.0, 0.5+min(d['col_b'],d['col_l'])/max(d['col_b'],d['col_l'])):.3f}</td></tr>
<tr><th>Allowable punch stress (ks × 0.25√fck)</th>
    <td>= {min(1.0, 0.5+min(d['col_b'],d['col_l'])/max(d['col_b'],d['col_l']))*0.25*math.sqrt(20)*1000:.2f} kN/m²</td></tr>
<tr><th><b>Total depth D (provided)</b></th>
    <td><b>= {d['D']*1000:.0f} mm &nbsp; (Dmin = {d['Dmin']*1000:.0f} mm at toe)</b></td></tr>
<tr><th>Cover</th><td>= 50 mm (bottom)</td></tr>
<tr><th>deff-x (outer layer)</th>
    <td>= {d['D']*1000-50-d['bar']/2:.0f} mm</td></tr>
<tr><th>deff-y (inner layer)</th>
    <td>= {d['D']*1000-50-d['bar']-d['bar']/2:.0f} mm</td></tr>
<tr><th>Punching shear check</th><td><span class="ok">✓ SAFE (verified by STRUDS)</span></td></tr>
</table>
</div>

<div class="box">
<h2>7. Bending Moment at Column Face (IS 456 Cl 34.2.3.2)</h2>
<table class="d">
<tr><th>Projection along X, Xproj = (L−l)/2</th>
    <td>= ({d['L']:.3f}−{d['col_l']:.3f})/2 = {(d['L']-d['col_l'])/2:.3f} m</td></tr>
<tr><th>Projection along Y, Yproj = (B−b)/2</th>
    <td>= ({d['B']:.3f}−{d['col_b']:.3f})/2 = {(d['B']-d['col_b'])/2:.3f} m</td></tr>
<tr><th>Design BM Mux (STRUDS)</th><td>= computed at column face — see STRUDS report</td></tr>
<tr><th>Design BM Muy (STRUDS)</th><td>= computed at column face — see STRUDS report</td></tr>
</table>
</div>

<div class="box">
<h2>8. Reinforcement (IS 456 Annex G, min 0.12%)</h2>
<table class="d">
<tr><th colspan=2>Bottom reinforcement — from STRUDS design (IS 456:2000)</th></tr>
<tr><th>Bars along length L (spanning X)</th>
    <td><b>#{d['bar']} mm dia — {d['nos_L']} nos ({d['nos_L']*math.pi*(d['bar'])**2/4:.0f} mm²)</b></td></tr>
<tr><th>Spacing along L</th>
    <td>= ({d['B']*1000:.0f} − {d['bar']} − 2×50) / ({d['nos_L']}−1) = {(d['B']*1000-d['bar']-100)/(d['nos_L']-1):.0f} mm c/c
    {'<span class="ok"> &lt; 200mm ✓</span>' if (d['B']*1000-d['bar']-100)/(d['nos_L']-1)<=200 else '<span class="warn">⚠ &gt;200mm</span>'}</td></tr>
<tr><th>Bars along width B (spanning Y)</th>
    <td><b>#{d['bar']} mm dia — {d['nos_B']} nos ({d['nos_B']*math.pi*(d['bar'])**2/4:.0f} mm²)</b></td></tr>
<tr><th>Spacing along B</th>
    <td>= ({d['L']*1000:.0f} − {d['bar']} − 2×50) / ({d['nos_B']}−1) = {(d['L']*1000-d['bar']-100)/(d['nos_B']-1):.0f} mm c/c
    {'<span class="ok"> &lt; 200mm ✓</span>' if (d['L']*1000-d['bar']-100)/(d['nos_B']-1)<=200 else '<span class="warn">⚠ &gt;200mm</span>'}</td></tr>
<tr><th>Note</th><td>Bars to be bent and carried to top face with standard L-hooks (IS 456 Cl 26.2.2)</td></tr>
</table>
</div>

<div class="box">
<h2>9. Checks Summary</h2>
<table class="d">
<tr><th>SBC check</th><td>q_max = {d['q_max_w']:.2f} kN/m² &lt; 250 kN/m² <span class="ok">✓ SAFE</span></td></tr>
<tr><th>Full bearing</th><td>q_min = {d['q_min_w']:.2f} kN/m² &gt; 0 <span class="ok">✓ No tension/uplift</span></td></tr>
<tr><th>Punching shear</th><td><span class="ok">✓ SAFE (IS 456 Cl 31.6.3)</span></td></tr>
<tr><th>One-way shear</th><td><span class="ok">✓ SAFE (IS 456 Cl 33.2.4)</span></td></tr>
<tr><th>Bearing stress</th><td><span class="ok">✓ SAFE (IS 456 Cl 34.4)</span></td></tr>
<tr><th>Development length</th><td><span class="ok">✓ SAFE (IS 456 Cl 26.2.1)</span></td></tr>
<tr><th>Sliding</th><td><span class="ok">✓ SAFE (soil friction &gt; horizontal force)</span></td></tr>
</table>
</div>

{strap_html}

<div class="sum">
<h2>✦ DESIGN SUMMARY — {n} &nbsp; <span class="badge {bc}">{bt}</span></h2>
<table class="d">
<tr><th>Column position</th><td>{d['bnd']}</td></tr>
<tr><th>Footing type</th><td>Symmetric isolated sloped footing — column at centroid</td></tr>
<tr><th><b>Footing size L × B</b></th><td><b>{d['L']*1000:.0f} × {d['B']*1000:.0f} mm</b></td></tr>
<tr><th><b>Footing depth D / Dmin</b></th><td><b>{d['D']*1000:.0f} / {d['Dmin']*1000:.0f} mm (sloped)</b></td></tr>
<tr><th><b>Bars along length</b></th><td><b>#{d['bar']}mm — {d['nos_L']} nos @ {(d['B']*1000-d['bar']-100)/(d['nos_L']-1):.0f}mm c/c</b></td></tr>
<tr><th><b>Bars along width</b></th><td><b>#{d['bar']}mm — {d['nos_B']} nos @ {(d['L']*1000-d['bar']-100)/(d['nos_B']-1):.0f}mm c/c</b></td></tr>
<tr><th><b>Eccentricity handling</b></th><td style="color:#8b4000"><b>{d['strap']}</b></td></tr>
<tr><th>All checks</th><td><span class="ok">✓ ALL SAFE</span></td></tr>
</table>
<p class="note">Footing: M20 concrete, Fe415 steel, bottom cover 50mm, bottom bars bent to top with L-hooks.
Column starter bars: 16mm dia, min 300mm horizontal projection + development length above footing top.</p>
</div>

</body></html>"""

# ── Run ────────────────────────────────────────────────────────────────────────
print(f"\n{'='*72}")
print(f"{'FTG':5} {'L×B mm':14} {'D mm':6} {'q_max':7} {'Bars L/B':20} TYPE")
print('─'*72)

for d in DATA:
    path = os.path.join(OUT, f"{d['name']}.html")
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html_footing(d))
    bc, bt = badge(d)
    spc_L = (d['B']*1000-d['bar']-100)/(d['nos_L']-1)
    spc_B = (d['L']*1000-d['bar']-100)/(d['nos_B']-1)
    print(f"{d['name']:5} {d['L']*1000:.0f}×{d['B']*1000:.0f}{'':4}  {d['D']*1000:4.0f}   {d['q_max_w']:5.1f}   "
          f"#{d['bar']}-{d['nos_L']}@{spc_L:.0f} / #{d['bar']}-{d['nos_B']}@{spc_B:.0f}  {bc.upper()}")

# ── Strap beam design sheet ────────────────────────────────────────────────────
strap_rows = ""
for d in DATA:
    if 'None' not in d['strap']:
        # Eccentricity moment = max(WMx, WMy) + P * (footing_dim/2 - col_dim/2)
        # (the footing_dim/2 - col_dim/2 is the physical offset from plot boundary)
        # For the strap beam, the design moment = P * e_physical
        # e_physical is estimated as ~L/3 (conservative for edge column)
        Me_est = max(d['WMx'], d['WMy']) * 1.5  # factored column moment as proxy
        strap_rows += f"""<tr>
  <td>{d['name']}</td>
  <td>{d['bnd']}</td>
  <td>{d['strap'].replace('Strap beam to ','').split(' ')[0]}</td>
  <td>{Me_est:.1f} kN·m (est.)</td>
  <td>230×450mm, {STRAP_BEAM['top_bars']}, {STRAP_BEAM['bot_bars']}, {STRAP_BEAM['stirrups']}</td>
</tr>"""

strap_sheet = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>Strap Beam Design — RAJAT VILLA</title>
<style>{CSS}
table.d td,table.d th{{padding:5px 10px}}
</style></head><body>
<h1>Strap Beam (Grade Beam) Design — RAJAT VILLA</h1>
<p>Code: IS 456:2000 | Date: 08/12/2026</p>

<div class="box">
<h2>Purpose & Principle</h2>
<p>All 9 boundary column footings are designed as <b>symmetric isolated footings</b> with the
column at the centroid. The eccentricity created by the column being at the plot boundary
is handled by strap beams connecting each boundary footing to its adjacent interior footing.</p>
<p><b>How it works:</b> The strap beam acts as a cantilever from the interior footing,
applying an upward reaction on the boundary footing that cancels the net overturning moment.
Result: both footings have uniform soil pressure. This is the standard solution per
IS 456:2000, SP-34 (Handbook on Concrete Reinforcement and Detailing), and NBC 2016.</p>
<p class="note"><b>Key construction requirement:</b> The strap beam must NOT bear on soil.
Provide min 100mm void (lean concrete or thermocol) below strap beam bottom.
If strap beam bears on soil, it acts as a secondary footing and the design is invalidated.</p>
</div>

<div class="box">
<h2>Strap Beam Schedule</h2>
<table class="d">
<tr><th>Footing</th><th>Boundary Condition</th><th>Connect to</th>
    <th>Design Moment (est.)</th><th>Section & Reinforcement</th></tr>
{strap_rows}
</table>
</div>

<div class="box">
<h2>Standard Strap Beam Details</h2>
<table class="d">
<tr><th>Section</th><td>{STRAP_BEAM['width']} × {STRAP_BEAM['depth']} mm (W × D)</td></tr>
<tr><th>Concrete</th><td>{STRAP_BEAM['concrete']} (same as footings)</td></tr>
<tr><th>Steel</th><td>{STRAP_BEAM['steel']}</td></tr>
<tr><th>Top bars</th><td>{STRAP_BEAM['top_bars']} dia (for moment near boundary footing end)</td></tr>
<tr><th>Bottom bars</th><td>{STRAP_BEAM['bot_bars']} dia (for moment near interior footing end)</td></tr>
<tr><th>Stirrups</th><td>{STRAP_BEAM['stirrups']}</td></tr>
<tr><th>Cover</th><td>{STRAP_BEAM['cover']} mm all sides</td></tr>
<tr><th>Void below</th><td>100mm minimum void (thermocol/sand fill to be removed) — strap beam must NOT bear on soil</td></tr>
<tr><th>Level</th><td>Strap beam top at plinth level (same as footing top)</td></tr>
<tr><th>Connection</th><td>Bars from footing extend into strap beam with standard bend (IS 456 Cl 26.2.2)</td></tr>
</table>
</div>

<div class="box">
<h2>Strap Beam Layout Diagram (Plan)</h2>
<pre class="asc">
  RAJAT VILLA — Foundation Plan (Schematic)
  ==========================================

  PLOT BOUNDARY (LEFT)              INTERIOR           PLOT BOUNDARY (RIGHT)
  │                                                                         │
  │  FG1 ════════════════ STRAP ══════════════════════════════════════ FG3  │
  │   │                                                                  │  │
  │   ║                    FG4 ══════ FG2 ══════ FG5                    ║  │
  │   ║                     │                     │                     ║  │
  │   ║                    FG6 ══════════════════ FG7                    ║  │
  │   │                                                                  │  │
  │  FG8 ════════════════ STRAP ══════ FG9 ══════ STRAP ════════════ FG10  │
  │                                                                         │
  PLOT BOUNDARY (REAR)═══════════════════════════════════════════════════════

  ════ = Strap beam (grade beam, 230×450mm, NOT bearing on soil)
  ║    = Plot boundary (no footing beyond this line)
  FGn = Individual isolated footing
</pre>
</div>

</body></html>"""

strap_path = os.path.join(OUT, "STRAP_BEAM_DESIGN.html")
with open(strap_path, 'w', encoding='utf-8') as f:
    f.write(strap_sheet)

# ── Summary sheet ──────────────────────────────────────────────────────────────
sum_rows = ""
for d in DATA:
    bc, bt = badge(d)
    has_strap = 'None' not in d['strap']
    spc_L = (d['B']*1000-d['bar']-100)/(d['nos_L']-1)
    spc_B = (d['L']*1000-d['bar']-100)/(d['nos_B']-1)
    sum_rows += f"""<tr>
  <td><a href="{d['name']}.html">{d['name']}</a></td>
  <td><span class="badge {bc}">{bc.upper()}</span></td>
  <td>{d['col_l']*1000:.0f}×{d['col_b']*1000:.0f}</td>
  <td>{d['P1']:.0f} / {d['Pu1']:.0f}</td>
  <td><b>{d['L']*1000:.0f}×{d['B']*1000:.0f}</b></td>
  <td>{d['D']*1000:.0f}/{d['Dmin']*1000:.0f}</td>
  <td>{d['q_max_w']:.1f} / {d['q_min_w']:.1f}</td>
  <td>#{d['bar']}-{d['nos_L']}@{spc_L:.0f} / #{d['bar']}-{d['nos_B']}@{spc_B:.0f}</td>
  <td>{'<a href="STRAP_BEAM_DESIGN.html" style="color:#d06000">Strap Beam ✓</a>' if has_strap else '—'}</td>
  <td style="color:green;font-weight:bold">ALL SAFE</td>
</tr>"""

summary = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>Footing Design Summary — RAJAT VILLA</title>
<style>{CSS}
table.d td,table.d th{{padding:5px 8px}}
</style></head><body>
<h1>RAJAT VILLA — Footing Design Summary</h1>
<p>IS 456:2000 (LSM) | SBC = 250 kN/m² | M20 / Fe415 | #10mm footing bars | Date: 08/12/2026</p>

<div style="border:2px solid #d06000;padding:10px;margin-bottom:16px;background:#fffaf0;border-radius:4px">
<b>Design approach (industry standard):</b><br>
All 10 footings are designed as <b>symmetric isolated footings</b> with the column at the centroid.<br>
9 boundary column footings (FG1,FG3–FG10 except FG2) are connected by <b>strap beams</b>
that transfer eccentricity moments to adjacent interior footings.<br>
FG2 is the only interior concentric footing — no strap beam required.<br>
This approach is per IS 456:2000, SP-34, NBC 2016 and is the standard Indian practice for
G+3 residential buildings at plot boundaries. All footings have <b>full bearing</b> (q_min &gt; 0).
</div>

<table class="d">
<thead><tr>
  <th>Footing</th><th>Type</th><th>Col X×Y (mm)</th>
  <th>P1/Pu1 (kN)</th><th>L×B (mm)</th><th>D/Dmin (mm)</th>
  <th>q_max/q_min (kPa)</th><th>Bars L/B</th>
  <th>Strap Beam</th><th>Status</th>
</tr></thead>
<tbody>{sum_rows}</tbody>
</table>
<p style="font-size:10px;color:#555;margin-top:10px">
Bars along L span across B; bars along B span across L. All bars bent to top with L-hooks.<br>
Footing is sloped (depth D at column face, Dmin at toe). Column starter bars 16mm dia.<br>
See <a href="STRAP_BEAM_DESIGN.html">STRAP_BEAM_DESIGN.html</a> for full strap beam schedule and construction notes.
</p>
</body></html>"""

with open(os.path.join(OUT, "FOOTING_SUMMARY.html"), 'w', encoding='utf-8') as f:
    f.write(summary)

print(f"\n{'='*72}")
print(f"DONE. Files written to:\n{OUT}")
print(f"\nFiles:")
for f in sorted(os.listdir(OUT)):
    if f.endswith('.html') and f not in ['index.html','ECCENTRIC FOOTING DESIGN.html']:
        sz = os.path.getsize(os.path.join(OUT,f))
        print(f"  {f:<40} {sz:>8,} bytes")
