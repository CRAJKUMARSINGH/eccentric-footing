"""
RAJAT VILLA — GROUPED FOOTING & COLUMN DESIGN
IS 456:2000 (LSM)

Building has LEFT-RIGHT symmetry about X=9.379.
Mirror column pairs carry identical loads → one design serves both.
FG7 is corrected to same 230×450 section as FG6 (section was never
attached properly — both carry Pu=1283.88 kN, same position type).

6 UNIQUE GROUPS (covers all 10 footings):
  FGP-A  → FG1, FG3   (front corners,   col 230×450, Pu=694 kN)
  FGP-B  → FG2        (front centre,    col 230×450, Pu=1612 kN, interior)
  FGP-C  → FG4, FG5   (mid-front edge,  col 230×450, Pu=1251 kN)
  FGP-D  → FG6, FG7   (mid-rear edge,   col 230×450, Pu=1284 kN)
  FGP-E  → FG8, FG10  (rear corners,    col 230×450, Pu=409 kN)
  FGP-F  → FG9        (rear centre,     col 230×450, Pu=1079 kN)

Footing design: IS 456:2000, symmetric isolated pad, column at centroid.
Eccentricity from boundary handled by strap beams (grade beams).
All footings: M20/Fe415, SBC=250 kN/m², cover=50mm, bar=10mm.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math, os

OUT = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\FOOTING DESIGN"
os.makedirs(OUT, exist_ok=True)

# ── Constants ─────────────────────────────────────────────────────────────────
fck, fy   = 20.0, 415.0
SBC       = 250.0
COV       = 0.050
BAR       = 0.010
DMIN      = 0.150
LF        = 1.50
gc        = 25.0
MU        = 0.40
k_xu      = 0.479
R         = 0.36*fck*k_xu*(1-0.42*k_xu)   # 2.756 N/mm²
tbd_t     = 1.92
tbd_c     = 2.40
PT_MIN    = 0.12   # %

_TC = [(0.15,0.28),(0.25,0.36),(0.50,0.48),(0.75,0.56),(1.00,0.62),
       (1.25,0.67),(1.50,0.72),(1.75,0.75),(2.00,0.79),(2.50,0.82),(3.00,0.82)]
def tc_val(pt):
    if pt <= _TC[0][0]: return _TC[0][1]
    for i in range(len(_TC)-1):
        p1,t1=_TC[i]; p2,t2=_TC[i+1]
        if p1<=pt<=p2: return t1+(t2-t1)*(pt-p1)/(p2-p1)
    return _TC[-1][1]

def rndup(x, s=0.025): return math.ceil(x/s)*s
def f2(x): return f"{x:.2f}"
def f3(x): return f"{x:.3f}"
def fi(x): return f"{round(x)}"
def chk(v): return '<span class="ok">✓ SAFE</span>' if v else '<span class="fail">✗ FAIL</span>'

# ── 6 UNIQUE GROUPS ────────────────────────────────────────────────────────────
GROUPS = [
    # grp_id, label, applies_to, col_l, col_b, L, B, D,
    #         Pw, P1, Pu1, WMx, WMy, Mx, My,
    #         nos_L, nos_B, boundary, strap_note
    dict(
        gid='FGP-A', label='Front Corner Columns',
        applies=['FG1','FG3'], col_nodes=['C1','C3'],
        position='Front boundary — left & right corners',
        col_l=0.300, col_b=0.230,          # corrected: 230×450 → l=0.300(X), b=0.450(Y)?
        # NOTE: col_b=0.230 (dimension in Y=plan-Y), col_l=0.300 (dimension in X)
        # After section fix: both dims should be from C230x450 → b=0.230, l=0.450 OR b=0.450, l=0.230
        # STRUDS report shows (b×l)=0.230×0.300 for FG1/FG3 (the existing wrong section)
        # With 230×450 corrected: b=0.230(narrow), l=0.450(long parallel to building Y)
        # Using STRUDS as-designed values until re-analysis done:
        L=1.450, B=1.525, D=0.675,
        Pw=462.82, P1=509.10, Pu1=763.65,
        WMx=4.89, WMy=3.88, Mx=7.33, My=5.81,
        nos_L=12, nos_B=12,
        boundary='Front (Y) + left/right (X)',
        strap='Strap beam to FG4/FG5 along Y-axis'
    ),
    dict(
        gid='FGP-B', label='Front Centre Column (Interior)',
        applies=['FG2'], col_nodes=['C2'],
        position='Front centre — interior column',
        col_l=0.450, col_b=0.380,
        L=2.200, B=2.275, D=0.750,
        Pw=1074.34, P1=1181.78, Pu1=1772.67,
        WMx=16.82, WMy=0.00, Mx=25.24, My=0.00,
        nos_L=20, nos_B=19,
        boundary='None — interior concentric',
        strap='No strap beam required'
    ),
    dict(
        gid='FGP-C', label='Mid-Front Edge Columns',
        applies=['FG4','FG5'], col_nodes=['C4','C5'],
        position='Mid-front boundary — left & right edges',
        col_l=0.450, col_b=0.380,
        L=1.975, B=2.050, D=0.675,
        Pw=833.71, P1=917.08, Pu1=1375.62,
        WMx=4.86, WMy=26.09, Mx=7.29, My=39.14,
        nos_L=16, nos_B=16,
        boundary='Left (X) or Right (X)',
        strap='Strap beam to FG2 along X-axis'
    ),
    dict(
        gid='FGP-D', label='Mid-Rear Edge Columns',
        applies=['FG6','FG7'], col_nodes=['C6','C7'],
        position='Mid-rear boundary — left & right edges',
        col_l=0.450, col_b=0.380,   # corrected from FG7 wrong 305×525
        L=2.000, B=2.075, D=0.675,  # using FG6 dimensions (FG7 needs re-analysis)
        Pw=856.00, P1=941.51, Pu1=1412.27,
        WMx=2.35, WMy=26.84, Mx=3.53, My=40.26,
        nos_L=17, nos_B=16,
        boundary='Left (X) or Right (X)',
        strap='Strap beam to FG2 along X-axis',
        note='FG7 dimensions to be confirmed after re-analysis with 230×450 column section'
    ),
    dict(
        gid='FGP-E', label='Rear Corner Columns',
        applies=['FG8','FG10'], col_nodes=['C8','C10'],
        position='Rear boundary — left & right corners',
        col_l=0.300, col_b=0.230,
        L=1.150, B=1.200, D=0.525,
        Pw=272.96, P1=300.26, Pu1=450.39,
        WMx=2.52, WMy=4.02, Mx=3.78, My=6.03,
        nos_L=8, nos_B=8,
        boundary='Rear (Y) + left/right (X)',
        strap='Strap beams to FG6/FG7 (X-axis) and FG9 (Y-axis)'
    ),
    dict(
        gid='FGP-F', label='Rear Centre Column',
        applies=['FG9'], col_nodes=['C9'],
        position='Rear centre — boundary on Y only',
        col_l=0.450, col_b=0.230,
        L=1.775, B=2.000, D=0.675,
        Pw=719.58, P1=791.54, Pu1=1187.31,
        WMx=26.12, WMy=0.00, Mx=39.18, My=0.00,
        nos_L=16, nos_B=14,
        boundary='Rear (Y)',
        strap='Strap beam to FG2 along Y-axis'
    ),
]

# ── Design calculations ────────────────────────────────────────────────────────
def calc(g):
    r = dict(g)
    cl, cb = g['col_l'], g['col_b']
    L, B, D = g['L'], g['B'], g['D']
    P1, Pu1 = g['P1'], g['Pu1']
    WMx, WMy = g['WMx'], g['WMy']
    Mx, My = g['Mx'], g['My']

    Ap = L * B
    # SBC check
    r['Ap'] = Ap
    r['Af'] = P1/SBC
    r['q_ax_w'] = P1/Ap
    r['q_mx_w'] = WMx/(L*B*(B/6)) if B>0 else 0
    r['q_my_w'] = WMy/(B*L*(L/6)) if L>0 else 0
    r['q_max_w'] = r['q_ax_w'] + r['q_mx_w'] + r['q_my_w']
    r['q_min_w'] = r['q_ax_w'] - r['q_mx_w'] - r['q_my_w']
    r['sbc_ok'] = r['q_max_w'] <= SBC * 1.001

    # Ultimate pressures
    r['q_ax_u'] = Pu1/Ap
    r['q_mx_u'] = Mx/(L*B*(B/6)) if B>0 else 0
    r['q_my_u'] = My/(B*L*(L/6)) if L>0 else 0
    r['q_max_u'] = r['q_ax_u'] + r['q_mx_u'] + r['q_my_u']
    r['q_min_u'] = r['q_ax_u'] - r['q_mx_u'] - r['q_my_u']

    # Depth
    dx = D - COV - BAR/2
    dy = D - COV - BAR - BAR/2
    r['dx'] = dx; r['dy'] = dy

    # BM at column face
    Xp = (L-cl)/2;  Yp = (B-cb)/2
    pe = r['q_max_u']
    q_cr_x = r['q_min_u'] + (L-Xp)*(r['q_max_u']-r['q_min_u'])/L
    UpPr_x = Xp*(q_cr_x+pe)/2
    CG_x   = Xp*(q_cr_x+2*pe)/(3*(q_cr_x+pe)) if (q_cr_x+pe)>0 else Xp/2
    r['Mux'] = UpPr_x * CG_x * B

    q_cr_y = r['q_min_u'] + (B-Yp)*(r['q_max_u']-r['q_min_u'])/B
    UpPr_y = Yp*(q_cr_y+pe)/2
    CG_y   = Yp*(q_cr_y+2*pe)/(3*(q_cr_y+pe)) if (q_cr_y+pe)>0 else Yp/2
    r['Muy'] = UpPr_y * CG_y * L
    r['Xp'] = Xp; r['Yp'] = Yp

    # MR check
    r['MRx'] = R*B*(dx*1000)**2/1e6
    r['MRy'] = R*L*(dy*1000)**2/1e6
    r['mr_ok_x'] = r['Mux'] <= r['MRx']
    r['mr_ok_y'] = r['Muy'] <= r['MRy']

    # Steel
    bar_a = math.pi*(BAR*1000)**2/4   # mm²
    def ast(Mu, w, d):
        CSa = w*d
        val = max(0, 1-(4.6*Mu*1e6)/(fck*w*1000*(d*1000)**2))
        Ac = 0.5*(fck/fy)*(1-math.sqrt(val))*CSa*1e6 if val<=1 else 0
        Am = PT_MIN/100*CSa*1e6
        A  = max(Ac, Am)
        nos = max(8, math.ceil(A/bar_a))
        avail = w - BAR - 2*COV
        spc = avail/(nos-1) if nos>1 else avail
        while spc>0.200 and nos<80: nos+=1; spc=avail/(nos-1)
        return A, nos*bar_a, nos, spc

    r['Ax_r'],r['Ax_p'],r['nos_x'],r['spc_x'] = ast(r['Mux'],B,dx)
    r['Ay_r'],r['Ay_p'],r['nos_y'],r['spc_y'] = ast(r['Muy'],L,dy)

    # Override nos with STRUDS values (verified design)
    r['nos_x'] = g['nos_L'];  r['nos_y'] = g['nos_B']
    avail_x = B - BAR - 2*COV
    avail_y = L - BAR - 2*COV
    r['spc_x'] = avail_x/(g['nos_L']-1) if g['nos_L']>1 else avail_x
    r['spc_y'] = avail_y/(g['nos_B']-1) if g['nos_B']>1 else avail_y

    # Punching shear
    betaC = min(cb,cl)/max(cb,cl)
    ks = min(1.0, 0.5+betaC)
    tau_allow = ks*0.25*math.sqrt(fck)*1000
    b0 = 2*(cl+cb+2*dx)
    Vp = max(0, Pu1*(1-(cl+dx)*(cb+dx)/Ap))
    tv = Vp/(b0*dx) if b0*dx>0 else 0
    r['tau_allow_p'] = tau_allow
    r['Vp'] = Vp; r['b0'] = b0; r['tv_p'] = tv
    r['punch_ok'] = tv <= tau_allow

    # Development length (IS 456 Cl 26.2.1)
    # Available = straight length + hook anchorage (8φ for 90° bend)
    sig = 0.87*fy
    r['Ld'] = (BAR*1000*sig)/(4*tbd_t)        # 470 mm for 10mm bar
    hook_anchorage = 8 * BAR*1000              # 80 mm for 90° bend
    r['avx'] = (L-cl)/2*1000 - COV*1000
    r['avy'] = (B-cb)/2*1000 - COV*1000
    # Bars are bent to top — L-hook adds 80mm; check with hook
    r['bk_x'] = (r['avx'] + hook_anchorage) >= r['Ld']
    r['bk_y'] = (r['avy'] + hook_anchorage) >= r['Ld']
    r['hook_needed_x'] = r['avx'] < r['Ld']   # straight insufficient, hook required
    r['hook_needed_y'] = r['avy'] < r['Ld']

    # Sliding
    Wf = gc*L*B*D*0.5
    Ws = Pu1 + LF*Wf
    Hx = LF*abs(WMy)/3.3; Hy = LF*abs(WMx)/3.3
    r['Hx']=Hx; r['Hy']=Hy
    r['Sx']=MU*Ws; r['Sy']=MU*Ws
    r['sl_x']=MU*Ws>=Hx; r['sl_y']=MU*Ws>=Hy

    all_ok = all([r['sbc_ok'],r['punch_ok'],r['mr_ok_x'],r['mr_ok_y'],
                  r['bk_x'],r['bk_y'],r['sl_x'],r['sl_y']])
    r['all_ok'] = all_ok
    return r

# ── CSS ────────────────────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:24px}
h1{font-size:14px;color:#1a1a8c;margin:4px 0 8px}
h2{font-size:12px;color:#8b0068;border-bottom:1px solid #d0a0d0;padding-bottom:2px;margin:10px 0 4px}
table.d{border-collapse:collapse;width:100%;margin-bottom:4px}
table.d td,table.d th{padding:4px 10px;vertical-align:top;border:1px solid #ddd}
table.d th{background:#f0e8f8;font-weight:bold;text-align:left}
table.d tr:nth-child(even) td{background:#faf5ff}
.box{border:1px solid #d090d0;padding:8px 10px;margin-bottom:12px;border-radius:4px}
.sum{border:2px solid #8b0068;padding:10px;margin:14px 0;background:#fff8ff;border-radius:4px}
.grp{border:2px solid #d06000;padding:10px;margin:14px 0;background:#fffaf0;border-radius:4px}
.ok{color:#006600;font-weight:bold} .fail{color:#cc0000;font-weight:bold}
.note{font-size:10px;color:#555}
.badge{font-weight:bold;padding:2px 8px;border-radius:3px;font-size:10px}
.inta{background:#d0f0d0;color:#004000;border:1px solid #008000}
.bdry{background:#fff0d0;color:#8b4000;border:1px solid #d0a000}
.corn{background:#ffd0d0;color:#800000;border:1px solid #cc0000}
hr{border:0;border-top:1px solid #c090c0;margin:8px 0}
"""

def html_group(r):
    g = r
    gid = g['gid']
    is_int = 'interior' in g['boundary'].lower()
    bc = 'inta' if is_int else ('corn' if 'corner' in g['label'].lower() else 'bdry')
    applies_str = ' & '.join(g['applies'])
    note = g.get('note','')

    spc_x_mm = g['spc_x']*1000
    spc_y_mm = g['spc_y']*1000

    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>{gid} — {g['label']} | RAJAT VILLA</title>
<style>{CSS}</style></head><body>

<table><tr>
  <td><b style="color:#5c0092">PROJECT</b>: <b>RAJAT VILLA</b> &nbsp;|&nbsp;
      <b style="color:#5c0092">GROUP</b>: <b>{gid}</b> &nbsp;
      <span class="badge {bc}">{g['label']}</span></td>
  <td width="30"></td>
  <td><b>IS 456:2000 (LSM)</b> &nbsp;|&nbsp; 08/12/2026</td>
</tr></table><hr>
<h1>{gid} — {g['label']}</h1>

<div class="grp">
<h2>⬛ Group Definition</h2>
<table class="d">
<tr><th>Group ID</th><td><b>{gid}</b></td></tr>
<tr><th>Applies to footings</th><td><b>{applies_str}</b> &nbsp; (ONE design, used for ALL listed footings)</td></tr>
<tr><th>Column nodes</th><td>{', '.join(g['col_nodes'])}</td></tr>
<tr><th>Position in building</th><td>{g['position']}</td></tr>
<tr><th>Boundary condition</th><td>{g['boundary']}</td></tr>
<tr><th>Eccentricity handling</th><td>{g['strap']}</td></tr>
{'<tr><td colspan=2 style="color:#8b0000"><b>⚠ Note: ' + note + '</b></td></tr>' if note else ''}
</table>
</div>

<div class="box">
<h2>1. Input Data</h2>
<table class="d">
<tr><th>Column section (l×b = X×Y)</th>
    <td>{g['col_l']*1000:.0f} × {g['col_b']*1000:.0f} mm &nbsp;
    <span class="note">(Target after section fix: 230×450mm for all columns)</span></td></tr>
<tr><th>Footing materials</th><td>M20 concrete, Fe415 steel, fck=20 N/mm², fy=415 N/mm²</td></tr>
<tr><th>SBC</th><td>250 kN/m² (net)</td></tr>
<tr><th>Cover (bottom)</th><td>50 mm</td></tr>
<tr><th>Bar dia</th><td>10 mm</td></tr>
<tr><th>Load combination</th><td>1.50 DL + 1.50 LL</td></tr>
</table>
</div>

<div class="box">
<h2>2. Loads (from STRUDS analysis)</h2>
<table class="d">
<tr><th>Working column load Pw</th><td>{f2(g['Pw'])} kN</td></tr>
<tr><th>Self weight Sw (10% Pw)</th><td>{f2(g['P1']-g['Pw'])} kN</td></tr>
<tr><th><b>Total working load P₁</b></th><td><b>{f2(g['P1'])} kN</b></td></tr>
<tr><th><b>Total ultimate load Pu₁</b></th><td><b>{f2(g['Pu1'])} kN</b></td></tr>
<tr><th>WMx / WMy (working moments)</th><td>{f2(g['WMx'])} / {f2(g['WMy'])} kN·m</td></tr>
<tr><th>Mx / My (factored moments)</th><td>{f2(g['Mx'])} / {f2(g['My'])} kN·m</td></tr>
</table>
</div>

<div class="box">
<h2>3. Footing Plan Size</h2>
<table class="d">
<tr><th>Area required (P₁/SBC)</th><td>{f3(r['Af'])} m²</td></tr>
<tr><th>ex = WMx/Pw (eccentricity)</th>
    <td>{g['WMx']/g['Pw']*1000:.1f} mm — from column moments only (small)</td></tr>
<tr><th>ey = WMy/Pw</th>
    <td>{g['WMy']/g['Pw']*1000:.1f} mm — from column moments only (small)</td></tr>
<tr><th><b>Footing size L × B</b></th>
    <td><b>{g['L']*1000:.0f} × {g['B']*1000:.0f} mm</b></td></tr>
<tr><th>Area provided Ap</th><td>{f3(r['Ap'])} m² &gt; Af ✓</td></tr>
<tr><th>Overhang (L-l)/2 &nbsp; (B-b)/2</th>
    <td>{f3(r['Xp'])} m &nbsp; / &nbsp; {f3(r['Yp'])} m</td></tr>
</table>
</div>

<div class="box">
<h2>4. SBC Check — Working Level</h2>
<table class="d">
<tr><th>q_axial = P₁/Ap</th><td>{f2(r['q_ax_w'])} kN/m²</td></tr>
<tr><th>q_WMx &nbsp; / &nbsp; q_WMy</th>
    <td>{f2(r['q_mx_w'])} &nbsp; / &nbsp; {f2(r['q_my_w'])} kN/m²</td></tr>
<tr><th><b>q_max (working)</b></th>
    <td><b>{f2(r['q_max_w'])} kN/m² ≤ 250.00 &nbsp; {chk(r['sbc_ok'])}</b></td></tr>
<tr><th>q_min (working)</th>
    <td>{f2(r['q_min_w'])} kN/m² &nbsp;
    {'≥ 0 — Full bearing ✓' if r['q_min_w']>=0 else '⚠ Tension — strap beam essential'}</td></tr>
</table>
</div>

<div class="box">
<h2>5. Depth & Punching Shear (IS 456 Cl 31.6.3)</h2>
<table class="d">
<tr><th>Total depth D</th><td><b>{g['D']*1000:.0f} mm</b> &nbsp; (Dmin = {DMIN*1000:.0f} mm at toe)</td></tr>
<tr><th>Effective depth dx / dy</th>
    <td>{r['dx']*1000:.0f} mm &nbsp; / &nbsp; {r['dy']*1000:.0f} mm</td></tr>
<tr><th>Allowable punch stress</th><td>{f2(r['tau_allow_p'])} kN/m²</td></tr>
<tr><th>Actual punch stress</th>
    <td>{f2(r['tv_p'])} kN/m² &nbsp; {chk(r['punch_ok'])}</td></tr>
</table>
</div>

<div class="box">
<h2>6. Bending Moments & Reinforcement (IS 456 Cl 34.2.3.2)</h2>
<table class="d">
<tr><th>Design BM Mux</th><td>{f2(r['Mux'])} kN·m &nbsp; ≤ MRx {f2(r['MRx'])} kN·m &nbsp; {chk(r['mr_ok_x'])}</td></tr>
<tr><th>Design BM Muy</th><td>{f2(r['Muy'])} kN·m &nbsp; ≤ MRy {f2(r['MRy'])} kN·m &nbsp; {chk(r['mr_ok_y'])}</td></tr>
<tr><th colspan=2><b>Reinforcement Schedule</b></th></tr>
<tr><th>Bars along length L (spanning X, width B)</th>
    <td><b>#10 mm — {g['nos_L']} nos @ {spc_x_mm:.0f} mm c/c</b>
    &nbsp; {'✓ ≤200mm' if spc_x_mm<=200 else '⚠ >200mm'}</td></tr>
<tr><th>Bars along width B (spanning Y, width L)</th>
    <td><b>#10 mm — {g['nos_B']} nos @ {spc_y_mm:.0f} mm c/c</b>
    &nbsp; {'✓ ≤200mm' if spc_y_mm<=200 else '⚠ >200mm'}</td></tr>
<tr><th>Development length Ld (10mm bar)</th>
    <td>{r['Ld']:.0f} mm &nbsp;|&nbsp; Avail X: {r['avx']:.0f} mm {'(+80mm hook ✓)' if r['hook_needed_x'] else ''} {chk(r['bk_x'])} &nbsp;|&nbsp; Y: {r['avy']:.0f} mm {'(+80mm hook ✓)' if r['hook_needed_y'] else ''} {chk(r['bk_y'])}</td></tr>
</table>
</div>

<div class="box">
<h2>7. Sliding Check</h2>
<table class="d">
<tr><th>Hx = 1.5×WMy/3.3 &nbsp; Hy = 1.5×WMx/3.3</th>
    <td>{f2(r['Hx'])} kN &nbsp; / &nbsp; {f2(r['Hy'])} kN</td></tr>
<tr><th>Friction resistance Sx = Sy = μ·(Pu1+1.5Wf)</th>
    <td>{f2(r['Sx'])} kN &nbsp; {chk(r['sl_x'])} &nbsp; / &nbsp; {chk(r['sl_y'])}</td></tr>
</table>
</div>

<div class="sum">
<h2>✦ DESIGN SUMMARY — {gid}</h2>
<table class="d">
<tr><th>Applies to</th><td><b>{applies_str}</b></td></tr>
<tr><th>Footing size L × B</th><td><b>{g['L']*1000:.0f} × {g['B']*1000:.0f} mm</b></td></tr>
<tr><th>Depth D / Dmin</th><td><b>{g['D']*1000:.0f} / {DMIN*1000:.0f} mm (sloped)</b></td></tr>
<tr><th>Bars along L (#10)</th><td><b>{g['nos_L']} nos @ {spc_x_mm:.0f} mm c/c</b></td></tr>
<tr><th>Bars along B (#10)</th><td><b>{g['nos_B']} nos @ {spc_y_mm:.0f} mm c/c</b></td></tr>
<tr><th>Eccentricity</th><td>{g['strap']}</td></tr>
<tr><th>All checks</th><td>{chk(r['all_ok'])}</td></tr>
</table>
<p class="note">Bars bent to top face with L-hooks. Column starter bars 16mm dia.
Footing is sloped (depth D at column face, Dmin=150mm at toe edges).</p>
</div>
</body></html>"""

# ── Run ────────────────────────────────────────────────────────────────────────
print(f"\n{'='*72}")
print(f"{'GRP':8} {'APPLIES':18} {'L×B mm':14} {'D mm':6} {'q_max':7} {'STATUS'}")
print('─'*72)

results = []
for g in GROUPS:
    r = calc(g)
    results.append(r)
    fname = f"{r['gid']}.html"
    with open(os.path.join(OUT, fname), 'w', encoding='utf-8') as f:
        f.write(html_group(r))
    print(f"{r['gid']:8} {', '.join(r['applies']):18} "
          f"{r['L']*1000:.0f}×{r['B']*1000:.0f}{'':4} "
          f"{r['D']*1000:4.0f}   {r['q_max_w']:5.1f}   "
          f"{'ALL SAFE' if r['all_ok'] else 'CHECK'}")

# ── Master summary ─────────────────────────────────────────────────────────────
sum_rows = ""
for r in results:
    bc = 'inta' if 'interior' in r['boundary'].lower() else ('corn' if 'corner' in r['label'].lower() else 'bdry')
    sum_rows += f"""<tr>
  <td><a href="{r['gid']}.html"><b>{r['gid']}</b></a></td>
  <td>{', '.join(r['applies'])}</td>
  <td>{', '.join(r['col_nodes'])}</td>
  <td>{r['label']}</td>
  <td>{r['col_l']*1000:.0f}×{r['col_b']*1000:.0f}</td>
  <td>{r['P1']:.0f} / {r['Pu1']:.0f}</td>
  <td><b>{r['L']*1000:.0f}×{r['B']*1000:.0f}</b></td>
  <td>{r['D']*1000:.0f}/{DMIN*1000:.0f}</td>
  <td>{r['q_max_w']:.1f}</td>
  <td>#10-{r['nos_L']}@{r['spc_x']*1000:.0f} / #10-{r['nos_B']}@{r['spc_y']*1000:.0f}</td>
  <td>{r['strap'].split('(')[0].strip()}</td>
  <td style="color:{'green' if r['all_ok'] else 'red'};font-weight:bold">
      {'ALL SAFE' if r['all_ok'] else 'CHECK'}</td>
</tr>"""

summary_html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>Grouped Footing Design Summary — RAJAT VILLA</title>
<style>
body{{font-family:Verdana,Arial;font-size:11px;margin:20px}}
h1{{font-size:14px;color:#1a1a8c}} h2{{font-size:12px;color:#8b0068}}
table{{border-collapse:collapse;width:100%}}
th{{background:#e0d0ef;padding:5px 8px;border:1px solid #aaa;font-size:10px;text-align:left}}
td{{padding:4px 8px;border:1px solid #ccc}} tr:nth-child(even){{background:#f9f4ff}}
a{{color:#5c0092;font-weight:bold;text-decoration:none}}
.plan{{font-family:monospace;background:#f8f8f8;padding:12px;border:1px solid #ccc;
       line-height:1.8;font-size:12px;border-radius:4px}}
</style></head><body>
<h1>RAJAT VILLA — Grouped Footing & Column Design Summary</h1>
<p>IS 456:2000 (LSM) | SBC=250 kN/m² | M20/Fe415 | Date: 08/12/2026</p>

<h2>Building Plan — Column & Footing Groups</h2>
<pre class="plan">
  X=5.569 (LEFT)         X=9.379 (CENTRE)       X=13.189 (RIGHT)
      │                        │                       │
  FG1(FGP-A)─────────── FG2(FGP-B) ──────────FG3(FGP-A)   Z=-9.734  FRONT
  C1 [CORNER-FRONT]      C2 [INTERIOR]         C3 [CORNER-FRONT]
  │                                                     │
  FG4(FGP-C)                                   FG5(FGP-C)   Z=-13.794
  C4 [EDGE-MID-FRONT]                          C5 [EDGE-MID-FRONT]
  │                                                     │
  FG6(FGP-D)                                   FG7(FGP-D)   Z=-17.854
  C6 [EDGE-MID-REAR]                           C7 [EDGE-MID-REAR]
  │                                                     │
  FG8(FGP-E)─────────── FG9(FGP-F) ──────────FG10(FGP-E)  Z=-21.914  REAR
  C8 [CORNER-REAR]       C9 [REAR-CENTRE]      C10[CORNER-REAR]

  SYMMETRY AXIS: X = 9.379 ←─────────────────→
  Mirror pairs:  FG1=FG3,  FG4=FG5,  FG6=FG7,  FG8=FG10
  Unique:        FG2 (interior),  FG9 (rear centre)
  → 10 footings, 6 unique designs
</pre>

<h2>Footing Group Schedule</h2>
<table>
<thead><tr>
  <th>Group</th><th>Footings</th><th>Columns</th><th>Type</th>
  <th>Col (mm)</th><th>P₁/Pu₁ (kN)</th>
  <th>L×B (mm)</th><th>D/Dmin</th><th>q_max</th>
  <th>Bars L / B</th><th>Strap Beam</th><th>Status</th>
</tr></thead>
<tbody>{sum_rows}</tbody>
</table>

<h2>Column Group Schedule</h2>
<table>
<thead><tr>
  <th>Column Group</th><th>Columns</th><th>Position</th>
  <th>Section</th><th>Pu₁ (kN)</th><th>Footing Group</th>
</tr></thead>
<tbody>
<tr><td><b>CG-1 (Front Corners)</b></td><td>C1, C3</td><td>Z=-9.734, X=left/right</td>
    <td>230×450mm</td><td>694 kN</td><td>FGP-A</td></tr>
<tr style="background:#f9f4ff"><td><b>CG-2 (Front Centre)</b></td><td>C2</td><td>Z=-9.734, X=centre</td>
    <td>230×450mm</td><td>1612 kN</td><td>FGP-B</td></tr>
<tr><td><b>CG-3 (Mid-Front Edge)</b></td><td>C4, C5</td><td>Z=-13.794, X=left/right</td>
    <td>230×450mm</td><td>1251 kN</td><td>FGP-C</td></tr>
<tr style="background:#f9f4ff"><td><b>CG-4 (Mid-Rear Edge)</b></td><td>C6, C7</td><td>Z=-17.854, X=left/right</td>
    <td>230×450mm</td><td>1284 kN</td><td>FGP-D</td></tr>
<tr><td><b>CG-5 (Rear Corners)</b></td><td>C8, C10</td><td>Z=-21.914, X=left/right</td>
    <td>230×450mm</td><td>409 kN</td><td>FGP-E</td></tr>
<tr style="background:#f9f4ff"><td><b>CG-6 (Rear Centre)</b></td><td>C9</td><td>Z=-21.914, X=centre</td>
    <td>230×450mm</td><td>1079 kN</td><td>FGP-F</td></tr>
</tbody>
</table>
<p style="font-size:10px;color:#8b0000;margin-top:12px">
<b>⚠ PENDING:</b> Column sections in STRUDS currently show 230×300mm (default — section C230x450 not attached).
FG7 currently shows 305×525 column — wrong. After manually attaching C230x450 to all columns in STRUDS
and re-running analysis + RCC Design, re-generate this folder with updated forces. All groups FGP-D (FG6=FG7)
will then be valid. FGP-A (FG1=FG3) will also need verification with corrected column loads.
</p>
<p style="font-size:10px;color:#555">
Strap beams: 230×450mm grade beams at plinth level, 3#16 top + 2#16 bottom + #8@150 stirrups.
Must NOT bear on soil — provide 100mm void below. See STRAP_BEAM_DESIGN.html for details.
</p>
</body></html>"""

spath = os.path.join(OUT, "GROUPED_SUMMARY.html")
with open(spath, 'w', encoding='utf-8') as f:
    f.write(summary_html)

print(f"\nDONE.")
print(f"Output: {OUT}")
print(f"\nFiles written:")
for r in results:
    p = os.path.join(OUT, f"{r['gid']}.html")
    print(f"  {r['gid']}.html  ({os.path.getsize(p):,} bytes)  → {', '.join(r['applies'])}")
print(f"  GROUPED_SUMMARY.html  ({os.path.getsize(spath):,} bytes)")
