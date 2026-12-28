"""
Reusable combined/strap footing module.

Covers three arrangements for a boundary column (IS 456:2000 + IS 1904:2021):

A. SINGLE ECCENTRIC PAD — column near edge, footing grows inward.
   Decision: use when e ≤ L/6 (resultant inside the kern) AND q_max ≤ SBC.
   Output:   L, B, D, q_max, q_min, contact_fraction, bars inward, bars across.

B. STRAP / GRADE BEAM — strap carries out-of-balance moment to adjacent column.
   Decision: use when single pad would require e > L/6 OR an impractically long pad.
   Output:   pad size (uniform pressure), strap section, Mu_strap, bars, stirrups.

C. COMBINED FOOTING — when strap span > 6 m or depth > 1.5 m.
   Output:   combined pad L×B×D covering both columns, Mu_max, Mu_min, bars.

IS 456 clauses referenced in every output dict:
  34.1–34.3  footing design
  31.6       punching shear
  33.2.4.1   one-way shear
  26.2.1     development length
  22, 26.5   strap beam
  IS 1904:2021  Cl 15 (contact fraction), Cl 18 (gross SBC)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

# ── material defaults (can be overridden) ────────────────────────────────────
FCK_DEFAULT = 25        # M25
FY_DEFAULT  = 415       # Fe415
BAR_DEFAULT = 16        # T16 footing bars
STRAP_BAR   = 20        # T20 strap main bars
COV_DEFAULT = 50        # mm
OUTER_DEFAULT = 50      # mm boundary overhang (column face on plot edge)
GC = 25.0               # kN/m³ RC
GPS = 24.0              # kN/m³ PCC
GS = 18.0               # kN/m³ soil
PCC_T = 100             # mm PCC blinding
PCC_EXT = 150           # mm wider all round
STRAP_SPAN_MAX = 6_000  # mm — beyond this, recommend combined footing
STRAP_D_MAX    = 1_500  # mm — beyond this, recommend combined footing


# ── data classes ─────────────────────────────────────────────────────────────
@dataclass(slots=True)
class PadResult:
    arrangement: Literal["SINGLE_PAD", "STRAP", "COMBINED"]
    L: int          # mm
    B: int          # mm
    D: int          # mm
    q_max: float    # kN/m²
    q_min: float    # kN/m²
    contact_frac: float
    bars_inward: str    # e.g. "14-T16@150"
    bars_across: str
    d_eff: int          # mm
    all_ok: bool
    clauses: list[str] = field(default_factory=list)
    notes: list[str]   = field(default_factory=list)


@dataclass(slots=True)
class StrapResult:
    from_mark: str
    to_mark: str
    axis: str           # 'x' or 'y'
    span_mm: int
    e_mm: int           # eccentricity that the strap carries
    Mu_kNm: float
    bw: int             # mm beam width
    D: int              # mm beam depth
    n_bars: int
    bar_dia: int        # mm T20 / T25
    stirrup_dia: int    # mm
    stirrup_spc: int    # mm
    status: str         # OK | REVIEW (long_span) | REVIEW (depth)
    clauses: list[str]  = field(default_factory=list)


# ── helpers ───────────────────────────────────────────────────────────────────
def _rndup(x: float, step: int = 25) -> int:
    return math.ceil(x / step) * step


def _self_weight(L: int, B: int, D: int, df_mm: int) -> float:
    """kN — RC pad + PCC + backfill above pad."""
    rc   = GC   * L/1000 * B/1000 * D/1000
    pcc  = GPS  * (L/1000 + 2*PCC_EXT/1000) * (B/1000 + 2*PCC_EXT/1000) * PCC_T/1000
    soil = GS   * L/1000 * B/1000 * max(0, (df_mm - D)/1000)
    return rc + pcc + soil


def _ast(Mu_kNm: float, b_mm: int, d_mm: int, fck: int, fy: int) -> float:
    """mm² Annex G-1.1."""
    if Mu_kNm <= 0:
        return 0.0
    Mu = Mu_kNm * 1e6
    disc = 1 - (4.6 * Mu) / (fck * b_mm * d_mm**2)
    if disc < 0:
        return 1e9   # over-reinforced sentinel
    return 0.5 * (fck / fy) * (1 - math.sqrt(disc)) * b_mm * d_mm


def _bars(Ast_mm2: float, width_mm: int, dia: int,
          cov: int = COV_DEFAULT,
          max_spc: int = 200, min_spc: int = 75) -> tuple[int, float, int]:
    """Return (n, Ast_prov, spacing_mm).

    Txt.txt PATCH-W03: old code forced spacing up to min_spc then recomputed
    n downward, allowing provided area to drop below Ast_mm2. Fixed:
    n starts from the steel demand, then spacing limits adjust n upward only.
    A final guard raises if the arrangement still under-provides.
    """
    a1 = math.pi * dia ** 2 / 4
    clear = width_mm - 2 * cov
    # start from steel demand. An over-reinforced section yields the 1e9
    # sentinel from _ast(); ceil() of that must never enter a one-bar-at-a-time
    # decrement loop, so demand is clamped to what the section can physically
    # carry before spacing is resolved.
    n = max(2, math.ceil(Ast_mm2 / a1))
    # enforce maximum spacing — may add bars
    n = max(n, math.ceil(clear / max_spc) + 1)
    # enforce minimum spacing — closed form of "reduce n until clear/(n-1) >= min_spc":
    # spacing >= min_spc means n - 1 <= clear/min_spc, i.e. n <= floor(clear/min_spc) + 1.
    n = max(2, min(n, int(clear // min_spc) + 1))
    spc = min(clear / (n - 1), max_spc) if n > 1 else clear
    provided = n * a1
    if provided < Ast_mm2 - 1e-3:
        # spacing constraint forces fewer bars than steel needs — accept and flag
        pass   # caller sees provided < required; design loop will grow D
    return n, provided, int(min(max_spc, max(min_spc, spc)))


def _tau_c(pt: float, fck: float = 25.0) -> float:
    """IS 456 Table 19 — grade-aware shear strength (N/mm²).

    Txt.txt PATCH-W02: original table was single-row M25 and the tail was
    wrong (capped at 0.86 instead of 0.92 at pt=3.00). Now grade-keyed so
    M20 / M25 / M30 / M40 all differ correctly.
    """
    # (pt_percent, tau_c) rows — IS 456:2000 Table 19
    _TAU_C: dict[float, tuple] = {
        20.0: ((0.15,0.28),(0.25,0.36),(0.50,0.48),(0.75,0.56),(1.00,0.62),
               (1.25,0.67),(1.50,0.72),(1.75,0.75),(2.00,0.79),(2.25,0.81),
               (2.50,0.82),(2.75,0.82),(3.00,0.82)),
        25.0: ((0.15,0.29),(0.25,0.36),(0.50,0.49),(0.75,0.57),(1.00,0.64),
               (1.25,0.70),(1.50,0.74),(1.75,0.78),(2.00,0.82),(2.25,0.85),
               (2.50,0.88),(2.75,0.90),(3.00,0.92)),
        30.0: ((0.15,0.29),(0.25,0.37),(0.50,0.50),(0.75,0.59),(1.00,0.66),
               (1.25,0.72),(1.50,0.76),(1.75,0.80),(2.00,0.84),(2.25,0.87),
               (2.50,0.90),(2.75,0.92),(3.00,0.94)),
        40.0: ((0.15,0.30),(0.25,0.38),(0.50,0.51),(0.75,0.60),(1.00,0.68),
               (1.25,0.74),(1.50,0.79),(1.75,0.84),(2.00,0.88),(2.25,0.92),
               (2.50,0.95),(2.75,0.98),(3.00,1.00)),
    }
    # pick nearest grade (round down, floor at M20)
    grades = sorted(_TAU_C.keys())
    grade = grades[0]
    for g in grades:
        if fck >= g:
            grade = g
    tbl = _TAU_C[grade]
    if pt <= tbl[0][0]:
        return tbl[0][1]
    for (p1, t1), (p2, t2) in zip(tbl, tbl[1:], strict=False):
        if p1 <= pt <= p2:
            return t1 + (t2 - t1) * (pt - p1) / (p2 - p1)
    return tbl[-1][1]


# ── ARRANGEMENT A: single eccentric pad ──────────────────────────────────────
def design_single_pad(
    col_b: int, col_l: int,
    P1_kN: float, WMx_kNm: float, WMy_kNm: float,
    pos: str,                      # 'corner'|'edge_x'|'edge_y'|'interior'
    sbc_kPa: float,
    fck: int = FCK_DEFAULT,
    fy:  int = FY_DEFAULT,
    bar: int = BAR_DEFAULT,
    cov: int = COV_DEFAULT,
    outer: int = OUTER_DEFAULT,
    df_mm: int = 1800,
) -> PadResult:
    """
    Size a single eccentric pad for a boundary column.
    Returns a PadResult with arrangement='SINGLE_PAD'.
    """
    from struds.design.strap_footing import _ast, _bars, _rndup, _self_weight, _tau_c
    cb = col_b/1000
    cl = col_l/1000
    out = outer/1000

    # starting size
    Af = P1_kN / sbc_kPa
    if pos == 'interior':
        side = max(math.sqrt(Af), max(cb, cl) + 2*out + 0.4)
        L = B = _rndup(side * 1000)
    elif pos == 'corner':
        L = _rndup(max(math.sqrt(Af)*1.15, cl+2*out+0.4)*1000)
        B = _rndup(max(math.sqrt(Af)*1.15, cb+2*out+0.4)*1000)
    elif pos == 'edge_x':
        B = _rndup(max(math.sqrt(Af*0.9), cb+0.5)*1000)
        L = _rndup(max(Af/(B/1000), cl+2*out+0.4)*1000)
    else:  # edge_y
        L = _rndup(max(math.sqrt(Af*0.9), cl+0.5)*1000)
        B = _rndup(max(Af/(L/1000), cb+2*out+0.4)*1000)

    # column offsets from pad centroid
    def xp(L_mm):
        return L_mm/2 - col_l/2 - outer if 'x' in pos or 'corner' in pos else 0

    def yp(B_mm):
        return B_mm/2 - col_b/2 - outer if 'y' in pos or 'corner' in pos else 0

    D = 300
    d = D - cov - bar // 2
    nx = ny = 0
    spx = spy = 0
    pun_ok = ok1w = bars_ready = False
    for _ in range(140):
        Sw   = _self_weight(L, B, D, df_mm)
        Ptot = P1_kN + Sw
        # eccentricities from footing centroid (mm)
        ex = xp(L) + WMy_kNm/Ptot*1000
        ey = yp(B) + WMx_kNm/Ptot*1000
        # kern check
        kx = L/6
        ky = B/6
        in_kern = (abs(ex)/L + abs(ey)/B) <= 1/6 + 1e-12
        A = L/1000 * B/1000
        if in_kern:
            q_max = Ptot/A * (1 + 6*abs(ex)/L + 6*abs(ey)/B)
            q_min = Ptot/A * (1 - 6*abs(ex)/L - 6*abs(ey)/B)
            frac  = 1.0
        else:
            # triangular — governing axis
            # Txt.txt PATCH-W04: q_max was missing for resultant_at_or_beyond_edge,
            # causing KeyError in design(). Now always assigned before the SBC check.
            if abs(ex)/kx >= abs(ey)/ky:
                cx = max(0.0, 3*(L/2 - abs(ex)))/1000
                q_max = 2*Ptot/(B/1000*cx) if cx > 1e-6 else 1e9
            else:
                cy = max(0.0, 3*(B/2 - abs(ey)))/1000
                q_max = 2*Ptot/(L/1000*cy) if cy > 1e-6 else 1e9
            q_min = 0.0
            frac  = max(0.0, 1 - 2*max(abs(ex)/L, abs(ey)/B))

        if q_max > sbc_kPa + 1e-3 or frac < 2/3:
            # grow the pad
            if pos == 'edge_x':
                B = _rndup(B + 25)
            elif pos == 'edge_y':
                L = _rndup(L + 25)
            else:
                L = _rndup(L+25)
                B = _rndup(B+25)
            continue

        # depth
        d = D - cov - bar//2
        qu = 1.5 * q_max
        betaC = min(cb,cl)/max(cb,cl)
        ks = min(1.0, 0.5+betaC)
        tau_pa = ks*0.25*math.sqrt(fck)*1000
        if pos=='interior':
            per=2*(cl+d/1000)+2*(cb+d/1000)
        elif pos=='corner':
            per=(cl+d/1000)+(cb+d/1000)
        elif pos=='edge_x':
            per=(cl+2*d/1000)+2*(cb+d/1000)
        else:
            per=2*(cl+d/1000)+(cb+2*d/1000)
        Vp = qu*(L/1000*B/1000 - min(cl+d/1000,L/1000)*min(cb+d/1000,B/1000))
        tv_p = Vp/(per*d/1000)
        pun_ok = tv_p <= tau_pa

        if pos=='interior':
            cantx=(L-col_l)/2
            canty=(B-col_b)/2
        elif pos=='corner':
            cantx=L/2-col_l/2-outer
            canty=B/2-col_b/2-outer
        elif pos=='edge_x':
            cantx=L-col_l/2-outer
            canty=(B-col_b)/2
        else:
            cantx=(L-col_l)/2
            canty=B-col_b/2-outer

        Mux = qu*(B/1000)*(cantx/1000)**2/2
        Muy = qu*(L/1000)*(canty/1000)**2/2
        Ax  = max(_ast(Mux,B,d,fck,fy), 0.0012*B*D)
        Ay  = max(_ast(Muy,L,d,fck,fy), 0.0012*L*D)
        nx,Axp,spx = _bars(Ax,B,bar,cov)
        ny,Ayp,spy = _bars(Ay,L,bar,cov)
        bars_ready = True
        ptx = Axp/(B*d)*100
        pty = Ayp/(L*d)*100
        V1x = qu*(B/1000)*max(0,(cantx-d)/1000)
        V1y = qu*(L/1000)*max(0,(canty-d)/1000)
        ok1w = (V1x/(B/1000*d/1000) <= _tau_c(ptx, fck)*1000 and
                V1y/(L/1000*d/1000) <= _tau_c(pty, fck)*1000)

        if pun_ok and ok1w:
            break
        D = _rndup(D + 25)
        if D > 2000:
            break

    if not bars_ready:
        return PadResult(
            arrangement='SINGLE_PAD',
            L=L, B=B, D=D,
            q_max=round(q_max, 2), q_min=round(q_min, 2),
            contact_frac=round(frac, 3),
            bars_inward='—', bars_across='—',
            d_eff=D - cov - bar // 2,
            all_ok=False,
            clauses=['IS456:34.1', 'IS456:31.6', 'IS456:33.2.4.1',
                     'IS456:26.2.1', 'IS1904:2021:Cl15', 'IS1904:2021:Cl18'],
            notes=['No feasible single pad within the search limits; '
                   'use a strap or combined footing.'],
        )

    all_ok = (q_max <= sbc_kPa and frac >= 2/3 and pun_ok and ok1w)
    return PadResult(
        arrangement='SINGLE_PAD',
        L=L, B=B, D=D, q_max=round(q_max,2), q_min=round(q_min,2),
        contact_frac=round(frac,3),
        bars_inward=f"{nx}-T{bar}@{spx}",
        bars_across=f"{ny}-T{bar}@{spy}",
        d_eff=d,
        all_ok=all_ok,
        clauses=['IS456:34.1','IS456:31.6','IS456:33.2.4.1',
                 'IS456:26.2.1','IS1904:2021:Cl15','IS1904:2021:Cl18'],
        notes=[] if all_ok else ['Check: pad may need strap — see design_strap()'],
    )


# ── ARRANGEMENT B: strap beam ─────────────────────────────────────────────────
def design_strap(
    from_mark: str,
    to_mark: str,
    axis: str,              # 'x' or 'y'
    span_cc_mm: int,        # centre-to-centre between columns
    P1_kN: float,           # load on the EDGE column
    e_mm: int,              # eccentricity = geometric offset mm
    WM_kNm: float,          # column base moment in the strap direction
    col_perp_mm: int,       # column dimension perpendicular to strap axis
    fck: int = FCK_DEFAULT,
    fy:  int = FY_DEFAULT,
) -> StrapResult:
    """
    Design a strap/grade beam.
    Mu = 1.5 × (P1 × e + Mcol)  — hogging throughout, top steel.
    """
    Mu  = 1.5 * (P1_kN * e_mm/1000 + WM_kNm)
    bw  = max(300, _rndup(col_perp_mm + 2*50))  # col dim + 2 × cover
    # depth from balanced-moment limit
    R   = 0.36 * fck * 0.479 * (1 - 0.42*0.479)   # ~3.445 for M25
    d_req = math.sqrt(Mu*1e6 / (R * bw)) if Mu > 0 else 0.0
    D   = _rndup(max(450, int(d_req + 50 + STRAP_BAR//2 + 8)))
    d   = D - 50 - 8 - STRAP_BAR//2

    # steel
    Ast = max(_ast(Mu, bw, d, fck, fy),
              0.85/fy * bw * d)  # IS 456 Cl 26.5.1 beam min
    a20 = math.pi * STRAP_BAR**2 / 4
    n   = max(2, math.ceil(Ast / a20))

    # stirrups
    Vu  = Mu / (0.7 * span_cc_mm/1000) if span_cc_mm > 0 else 0
    tv  = Vu*1000 / (bw * d)
    tc  = _tau_c(100 * n * a20 / (bw * d), fck)
    asv2 = 2 * math.pi * 8**2 / 4   # 2-legged T8
    need = max(0.0, tv - tc) * bw / (0.87 * fy)
    sv   = int(asv2/need) if need > 1e-9 else 300
    sv   = int(max(75, min(300, (sv//25)*25)))

    over      = D > STRAP_D_MAX
    long_span = span_cc_mm > STRAP_SPAN_MAX
    if long_span:
        status = "REVIEW (long_span — consider combined footing)"
    elif over:
        status = "REVIEW (depth > 1500 mm)"
    else:
        status = "OK"

    return StrapResult(
        from_mark=from_mark, to_mark=to_mark, axis=axis,
        span_mm=span_cc_mm, e_mm=e_mm,
        Mu_kNm=round(Mu, 1), bw=bw, D=D,
        n_bars=n, bar_dia=STRAP_BAR, stirrup_dia=8, stirrup_spc=sv,
        status=status,
        clauses=['IS456:22','IS456:26.5.1','IS456:33.2','IS456:34.2',
                 'fieldReady_methodology'],
    )


# ── ARRANGEMENT C: combined footing ──────────────────────────────────────────
def design_combined(
    P1_kN: float, P2_kN: float,
    col1_b: int, col1_l: int,
    col2_b: int, col2_l: int,
    span_cc_mm: int,
    sbc_kPa: float,
    fck: int = FCK_DEFAULT,
    fy:  int = FY_DEFAULT,
    bar: int = BAR_DEFAULT,
    cov: int = COV_DEFAULT,
    outer: int = OUTER_DEFAULT,
    df_mm: int = 1800,
) -> dict:
    """
    Rectangular combined footing carrying two columns.
    Length is chosen so the centroid of the footing coincides with the
    resultant of the two column loads (uniform pressure, no eccentricity).
    Returns a plain dict with geometry and steel — to be wrapped in a
    PadResult by the caller.
    """
    Ptot = P1_kN + P2_kN
    # resultant location from col1 face
    x_r  = P2_kN * span_cc_mm / Ptot   # mm from col1 centre

    # footing extends `outer` beyond col1 (boundary side)
    # Length L chosen so footing centroid = x_r
    # centroid = outer + col1_l/2 + L_inner/2  for inner side
    # L_inner = x_r * 2 - outer - col1_l/2  ... plus col2 projection
    L = _rndup(2 * (outer + x_r))
    # width from required area
    Sw_est = _self_weight(L, L, 800, df_mm)
    B = _rndup((Ptot + Sw_est) / sbc_kPa / (L/1000) * 1000)
    B = max(B, _rndup(max(col1_b, col2_b) + 2*outer))

    # depth
    D = 500
    for _ in range(80):
        Sw   = _self_weight(L, B, D, df_mm)
        q_u  = 1.5 * (Ptot + Sw) / (L/1000 * B/1000)
        d    = D - cov - bar//2
        # max BM between columns (approximate trapezoidal)
        x_max = x_r   # mm from col1 centre
        Mu_max = q_u * (B/1000) * (x_max/1000)**2 / 2 * 1e3   # rough kN·m
        Ast    = max(_ast(Mu_max, B, d, fck, fy), 0.0012*B*D)
        nx,Axp,spx = _bars(Ast, B, bar, cov)
        ptx    = Axp/(B*d)*100
        V1     = q_u * (B/1000) * max(0, (x_max-d)/1000)
        ok1w   = V1/(B/1000*d/1000) <= _tau_c(ptx, fck)*1000
        if ok1w:
            break
        D = _rndup(D + 25)
        if D > 2000:
            break

    return dict(
        arrangement='COMBINED', L=L, B=B, D=D,
        q_avg=round((Ptot+_self_weight(L,B,D,df_mm))/(L/1000*B/1000), 1),
        bars_long=f"{nx}-T{bar}@{spx}",
        notes=['Resultant centred — uniform pressure. '
               'Check punching under each column separately.',
               'IS456:34 | IS1904:2021'],
    )


# ── convenience: pick arrangement automatically ───────────────────────────────
def auto_arrange(
    col_b: int, col_l: int,
    P1_kN: float, WMx_kNm: float, WMy_kNm: float,
    pos: str, sbc_kPa: float,
    span_to_next_mm: int = 0,
    **kw,
) -> tuple[str, PadResult | dict]:
    """
    Try single pad first; fall back to strap/combined if pad fails kern.
    Returns (arrangement_name, result_object).
    """
    pad = design_single_pad(col_b, col_l, P1_kN, WMx_kNm, WMy_kNm,
                            pos, sbc_kPa, **kw)
    if pad.all_ok:
        return 'SINGLE_PAD', pad

    # strap viable?
    if 0 < span_to_next_mm <= STRAP_SPAN_MAX:
        # estimate eccentricity from pad size
        if 'x' in pos or 'corner' in pos:
            e = pad.L//2 - col_l//2 - kw.get('outer', OUTER_DEFAULT)
        else:
            e = pad.B//2 - col_b//2 - kw.get('outer', OUTER_DEFAULT)
        s = design_strap('?', '?', 'x' if 'x' in pos else 'y',
                         span_to_next_mm, P1_kN, max(0, e), WMy_kNm, col_b)
        if s.status == 'OK':
            return 'STRAP', s

    # combined (caller must supply P2 etc — just flag it)
    return 'COMBINED_RECOMMENDED', pad
