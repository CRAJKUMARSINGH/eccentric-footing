#!/usr/bin/env python3
# RAJAT VILLA — boundary (edge / corner) eccentric footing design
# Methodology follows the fieldReady "Eccentric Footing Design" sheet (IS 456:2000)
# and the codes it references:
#   IS 456:2000 — Cl 22, 26.2, 26.5, 31.6, 34.1 to 34.3, 40, Table 19, Annex G
#   IS 1904:2021 — Cl 15 and 18 (contact fraction ≥ 2/3 for single pad)
#
# Two arrangements per boundary footing (fieldReady Guide tab):
#   (A) Single eccentric pad — column on the property line, pad grows inward.
#       Bearing is trapezoidal while e ≤ L/6, triangular (partial contact) when
#       e > L/6.  Contact fraction must be ≥ 2/3 (IS 1904:2021 Cl 15).
#   (B) Strap beam — a grade beam ties the edge pad to an adjacent footing and
#       carries the out-of-balance moment, so the pad bears (near) uniformly.
#       Strap is designed for hogging moment (top steel).  It must NOT bear on soil.
#
# The script picks the arrangement for each footing, checks every item on the
# same calculation table as the fieldReady sheet (eccentricity → bearing →
# cantilever → steel → shear → anchorage), and reports each check with its
# IS 456 / IS 1904 clause reference.
#
# REFINEMENTS vs previous version — aligned to fieldReady preview:
#   • fck = 25 N/mm² (M25), fy = 415 N/mm²  (matches fieldReady inputs)
#   • The current project basis supplies founding depth and net SBC.
#   • Footing bar dia = 16 mm                 (matches fieldReady T12 bars)
#   • PCC blinding = 150 mm wider all round   (matches fieldReady note)
#   • SBC_NET flag: when True, gross = SBC + γ_s × Df  (IS 1904:2021 Cl 18)
#   • Self-weight: RC pad + PCC + soil counted in vertical load on soil
#   • Strap carries P1×e + column moment back to interior column (fieldReady)
#   • Contact check limit ≥ 2/3 (IS 1904:2021 Cl 15) — explicit pass/fail
#   • tau_p_allow = ks × 0.25 × √fck (kN/m²)  Cl 31.6.3  (updated for M25)
#   • R_COEF updated for M25 in Annex G balanced section
#   • Bond stress updated for M25: τbd,t = 2.24 N/mm², τbd,c = 2.80 N/mm²

import sys
from pathlib import Path
_HERE = Path(__file__).resolve().parent.parent
for _p in (str(_HERE), str(_HERE / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import csv
import math, os

from rajat_project import ISSUE_HOLD, hold_reason, load_basis

from struds.components import strap
from struds.errors import CodeViolation, GeometryError, InputError
from tools.project_paths import project_output_dir

BASIS = load_basis()

BASE_DIR = Path(__file__).resolve().parent.parent
# Canonical deliverables location: <project>/output/FOOTING DESIGN (the drafting
# coverage gate, app_server and the Jinalaya reader all resolve to output/).
OUT_DIR  = str(project_output_dir() / 'FOOTING DESIGN')

# ---- constants (IS 456:2000, M25 / Fe415) — aligned to fieldReady sheet -----
FCK      = 25.0        # N/mm^2  — M25 concrete (fieldReady input: 25 N/mm²)
FY       = 415.0       # N/mm^2  — Fe415 (fieldReady input: 415 N/mm²)
SBC      = float(BASIS["net_sbc_kpa"])  # kN/m², confirmed net
SBC_NET  = True
LF       = 1.5         # IS 456 Cl 36.4.1  (1.5 × (DL + LL))
COV      = 0.050       # m  bottom cover of pad (fieldReady: 50 mm)
BAR      = 0.012       # m  footing bar dia — T12 (market standard; STRUDS used #10)
BAR_STRAP= 0.020       # m  strap bar dia — T20 (fieldReady: 20 mm)
PCC_T    = 0.100       # m  PCC blinding thickness (fieldReady: 100 mm)
PCC_EXT  = 0.150       # m  PCC wider all round than pad (fieldReady: 150 mm extra each side)
GAMMA_C  = 25.0        # kN/m^3  RC (fieldReady: 25 kN/m³)
GAMMA_PCC= 24.0        # kN/m^3  PCC
GAMMA_S  = 18.0        # kN/m^3  backfill soil (fieldReady: 18.0 kN/m³)
DF       = BASIS["founding_depth_mm"] / 1000  # m, project founding depth
ASPECT_MAX = 2.0       # max L/B for constructible pad (market practice ≤ 2)
K_XU     = 0.479       # xu,max/d  Fe415  IS 456 Table D
R_COEF   = 0.36 * FCK * K_XU * (1 - 0.42 * K_XU)   # Annex G: ~3.445 for M25
# Bond stress — IS 456 Table 26.2.1.1 for M25 (25% higher than M20)
# M25 tension:     1.4 × basic (M20=1.2) × 1.6 ÷ 1.0 = 2.24 N/mm²  (Cl 26.2.1.1)
# M25 compression: 1.25 × tension = 2.80 N/mm²
# Bug 6 fix: was 1.92×1.25=2.40 (compression value) for tension — wrong.
TAU_BD_T = 1.92 * (25 / 20) ** (2 / 3)  # ≈ 2.24 N/mm²  M25 tension bond
TAU_BD_T = 2.24   # explicit value for clarity
TAU_BD_C = 2.24 * 1.25        # N/mm²  compression bond, M25 = 2.80
PT_MIN   = 0.12        # % minimum steel of GROSS section  IS 456 Cl 34.5.1

# Gross SBC = net SBC + overburden (IS 1904:2021 Cl 18)
# When SBC is net the soil report already deducts self-weight; to compare
# against gross pressure we add back γ_s × Df.
SBC_GROSS = SBC + GAMMA_S * DF if SBC_NET else SBC  # draft conversion using assumed soil density

# strap / grade beam (fieldReady: strap 400×1,000 mm in example)
STRAP_COV  = 0.050       # m  cover to strap main steel
STRAP_BAR  = 0.020       # m  T20 strap main steel  (fieldReady: 20 mm)
STRAP_ST   = 0.008       # m  stirrup dia
STRAP_DMIN = 0.450       # m  minimum strap depth
STRAP_DMAX = 1.500       # m  practical max; beyond → consider combined footing
STRAP_SPAN_MAX = 6.0     # m  beyond this span, flag for review

# boundary-side projection beyond the column face (property line side)
# fieldReady: "Overhang past the line is normally zero — the pad may not cross
# the property line."  We keep cover only: column face sits on the property line.
OUTER = COV  # boundary-side pad projection = cover only (drafting contract)

# Boundary-side projection is COVER-ONLY and PINNED (2026-12-15 fix): the pad
# edge sits exactly OUTER past the column face on the property line and every
# extra plan dimension grows INWARD.  The earlier derived-setback variant
# (`struds.components.eccentric_footing._min_overhang`) relieved bearing by
# pushing the whole pad past the property line, which (a) violated the
# drafting contract — footing_drafting.pad_geometry aborts unless the
# boundary-side projection is COV within 1 mm — and (b) left the pads
# column-centred, so the cantilever/inward projection collapsed to the
# setback itself and the pad-level development-length check failed for every
# boundary footing.  With the boundary pinned at cover, the strap beam (not
# the setback) carries the out-of-balance moment, per the design basis.
def outer_overhang(P, pos, col_l, col_b, depth):
    """Boundary-side projection (m) for this pad — cover only, always.

    Signature kept for gate/test call-site compatibility; the pinning no
    longer depends on load or depth.
    """
    return COV

# Public API — all names importable by test modules and callers.
# Task 1.2 (strap-beam-uls spec): these six helpers are confirmed top-level
# module functions and exported explicitly so that:
#   from scripts.generate_edge_footing_designs import ast_flex, tau_c, balanced_moment
# works without star-import.
__all__ = [
    "ast_flex",
    "tau_c",
    "balanced_moment",
    "strap_design",
    "strap_check",
    "design_pad",
    "mod_factor_mt",
]

# ---- verified STRUDS footing data ------------------------------------------
# RAJATFDR.html / RAJATFDT.html list FACTORED loads (1.5DL+1.5LL).
# Verified vs detail report (FG1): factored P=694.23 -> working Pw=462.82
# (=694.23/1.5 exactly); Pu1=763.65.  Working moments = factored/1.5.
# The values below are WORKING (service) loads, self-weight EXCLUDED —
# self-weight is added explicitly by self_weight() below.
# name, col_X(l), col_Y(b), P1_working_kN, WMx_working_kNm, WMy_working_kNm, position
#   position: edge_x | edge_y | corner | center
#   edge_x = boundary face normal to X  (column sits on X-side boundary)
#   edge_y = boundary face normal to Y  (column sits on Y-side boundary)
#   corner = both X and Y boundary faces
# Convention: Mx = moment about x-x (causes bending in Y, governs B dimension)
#             My = moment about y-y (causes bending in X, governs L dimension)
FOOTINGS = [
    ('FG1',  0.300, 0.230,  462.818,  4.887,  3.876, 'corner'),
    ('FG3',  0.300, 0.230,  462.818,  4.887,  3.876, 'corner'),
    ('FG4',  0.450, 0.380,  833.711,  4.407, 23.668, 'edge_x'),
    ('FG5',  0.450, 0.380,  833.711,  4.407, 23.668, 'edge_x'),
    ('FG6',  0.450, 0.380,  855.921,  2.133, 24.356, 'edge_x'),
    ('FG7',  0.525, 0.305,  855.921,  2.133, 24.356, 'edge_x'),
    ('FG8',  0.300, 0.230,  272.961,  2.289,  3.661, 'edge_x'),
    ('FG9',  0.450, 0.230,  719.579, 23.789,  0.000, 'center'),
    ('FG10', 0.300, 0.230,  272.961,  2.289,  3.661, 'edge_x'),
]
FG2 = ('FG2', 0.450, 0.380, 1074.345, 16.825, 0.000, 'center')

# strap map: edge footing -> list of (target, direction, span_cc_m)
STRAPS = {
    'FG1':  [('FG4', 'y', 4.0633)],
    'FG3':  [('FG5', 'y', 4.0633)],
    'FG4':  [('FG2', 'x', 3.8100)],
    'FG5':  [('FG2', 'x', 3.8100)],
    'FG6':  [('FG2', 'x', 3.8100)],
    'FG7':  [('FG2', 'x', 3.8100)],
    'FG8':  [('FG6', 'y', 4.0633), ('FG9', 'x', 3.8100)],
    'FG10': [('FG7', 'y', 4.0633), ('FG9', 'x', 3.8100)],
}

# ---- FG→node/boundary map guard (single source: project_basis.json) --------
#: Strap links whose table span is not the real column-to-column length.
#: Populated by validate_topology(); consumed by the strap schedule, the pad
#: reports and the RAJT review verdict.
TOPOLOGY_FINDINGS: list[dict] = []


def validate_topology():
    """Fail loudly if FOOTINGS/STRAPS drift from the canonical basis map.

    ``design-projects/rajat-villa/input/project_basis.json`` carries the FG→STAAD node, plan
    coordinates, boundary sides and strap topology extracted from
    ``RAJAT_FIXED.std``. The literal tables above stay (tests import them),
    but they are re-derived, not trusted: a role, strap link or span that no
    longer matches the basis raises instead of generating a report on a
    footing whose column sits somewhere else.
    """
    from project_basis import FG_POSITION, FG_NODE, STRAP_MAP, fg_span_mm

    def _norm(pos: str) -> str:
        # the generator's tables call the interior role 'center'
        return "center" if pos == "interior" else pos

    table = {row[0]: row[6] for row in FOOTINGS}
    table[FG2[0]] = FG2[6]
    if set(table) != set(FG_POSITION):
        raise ValueError(f"FG sets differ between generator and basis: "
                         f"{sorted(set(table) ^ set(FG_POSITION))}")
    for fg, pos in table.items():
        if _norm(pos) != _norm(FG_POSITION[fg]):
            raise ValueError(f"{fg}: generator position {pos!r} != basis "
                             f"{FG_POSITION[fg]!r}")

    basis_links = {fg: [(l["target"], l["axis"]) for l in links]
                   for fg, links in STRAP_MAP.items()}
    gen_links = {fg: [(t, d) for t, d, _ in links] for fg, links in STRAPS.items()}
    for fg in set(basis_links) | set(gen_links):
        if basis_links.get(fg) != gen_links.get(fg):
            raise ValueError(f"{fg}: strap topology differs — generator "
                             f"{gen_links.get(fg)} vs basis {basis_links.get(fg)}")
    for fg, links in STRAPS.items():
        for target, axis, span in links:
            if fg not in FG_NODE or target not in FG_NODE:
                raise ValueError(f"strap {fg}->{target}: missing fg_nodes record")
            dist_mm = fg_span_mm(fg, target)
            ax, ay = FG_NODE[fg]["x_mm"], FG_NODE[fg]["from_front_mm"]
            bx, by = FG_NODE[target]["x_mm"], FG_NODE[target]["from_front_mm"]
            aligned_x = abs(ay - by) <= 10 and axis == "x"
            aligned_y = abs(ax - bx) <= 10 and axis == "y"
            if aligned_x or aligned_y:
                drift = abs(span * 1000.0 - dist_mm)
                if drift > 10.0:
                    raise ValueError(f"strap {fg}->{target}: span {span:.4f} m differs "
                                     f"from node distance {dist_mm} mm "
                                     f"by {drift:.1f} mm")
            else:
                # Diagonal grid link: the strap leaves the source column on the
                # stated axis but the target column is off that axis, so the
                # table span is NOT the centre-to-centre beam length. Kept as a
                # REVIEW finding (structure + reports), never silently accepted.
                TOPOLOGY_FINDINGS.append({
                    "strap": f"{fg}->{target}",
                    "axis": axis,
                    "span_table_m": round(span, 4),
                    "span_nodes_m": round(dist_mm / 1000.0, 4),
                    "aligned": False,
                    "note": ("diagonal grid link: target column is off the strap "
                             "axis; centre-to-centre length is the node distance, "
                             "not the table span. Redesign as an aligned tie, a "
                             "combined footing, or a two-span strap before issue."),
                })
    return True


validate_topology()
# Bug 3 fix: the first (simpler) definitions of STRAP_DEFAULT_SETBACK_MM,
# STRAP_COLUMNS, strap_row(), and write_strap_summary() that appeared here
# have been removed.  The authoritative definitions with full infeasible-pad
# fallback logic now appear later in the file (after strap_design/strap_check)
# and are the only ones.  Python used the last binding anyway, but having two
# definitions confused tests that import early and would have used the wrong
# version.  The geometry helpers below are unaffected.


# ================= geometry ==================================================
def projections(L, B, l, b, pos, P1=None, D=None):
    """Return (xp, yp, xl, xr, yb, yt) in metres.
    xp,yp = column-centre offset from pad centre toward the boundary side(s)
    (+x = towards +X boundary); drafting consumes exactly this convention.
    xl,xr = projections on -X / +X sides; yb,yt = -Y / +Y.
    Boundary side(s) are PINNED to the cover-only projection OUTER: xr (or yt)
    equals OUTER exactly and the inward projection takes the rest of the pad,
    so growing the pad never moves the boundary edge.  P1/D are retained for
    call-site compatibility; the pinning no longer depends on them.
    """
    ov = OUTER
    if pos == 'center':
        xp = yp = 0.0
        xl = xr = (L - l) / 2.0
        yb = yt = (B - b) / 2.0
        return xp, yp, xl, xr, yb, yt
    if pos in ('edge_x', 'corner'):
        xp = (L / 2) - (l / 2) - ov     # column toward the boundary
        xr = ov                          # boundary-side projection (pinned)
        xl = L - l - ov                  # inward projection takes the rest
    else:
        xp = 0.0
        xl = xr = (L - l) / 2.0
    if pos in ('edge_y', 'corner'):
        yp = (B / 2) - (b / 2) - ov
        yt = ov
        yb = B - b - ov
    else:
        yp = 0.0
        yb = yt = (B - b) / 2.0
    return xp, yp, xl, xr, yb, yt

# ================= self weight ==============================================
def self_weight(L, B, D):
    """RC pad + PCC blinding + soil backfill above the footing (kN).
    fieldReady note: 'Blinding 150 mm wider all round, plus the backfill above
    the pad.'  PCC_EXT = 0.150 m extra each side → (L+0.300) × (B+0.300).
    Soil above pad = γ_s × L × B × (Df − D) when Df > D.
    When SBC is quoted net, the vertical load on soil is P1 + self-weight (the
    soil-report SBC already accounts for overburden, so we compare gross pressure
    against gross SBC = SBC_GROSS).
    """
    rc   = GAMMA_C   * L * B * D
    pcc  = GAMMA_PCC * (L + 2*PCC_EXT) * (B + 2*PCC_EXT) * PCC_T
    soil = GAMMA_S   * L * B * max(0.0, DF - D)
    return rc + pcc + soil, rc, pcc, soil

# ================= bearing pressure (rigid pad, partial contact) ============
def bearing_pressure(P_total, L, B, ex, ey):
    """Service bearing pressure for a rigid rectangular pad under axial load
    P_total (kN) with resultant eccentricities ex (along L, X) and ey (along B, Y).
    Returns dict with qmax, qmin, contact_fraction, contact_lengths, mode.
    Uniaxial partial-contact: contact length = 3*(L/2 - e) when e > L/6.
    fieldReady (IS 456, 34.2 / IS 1904:2021 Cl 15):
      "Soil cannot pull. While e stays inside the middle third the whole pad bears
       and the pressure is trapezoidal. Past that, part of the pad lifts."
    Comparison is against SBC_GROSS (gross SBC = net + γ_s × Df when SBC is net).
    Biaxial: use resultant eccentricity along the diagonal and a conservative
    kern check; if either axis exceeds kern, solve the 1-D contact on the
    governing axis (conservative).
    """
    A = L * B
    qavg = P_total / A
    # kern check
    kern_x = L / 6.0
    kern_y = B / 6.0
    in_kern = (abs(ex) <= kern_x) and (abs(ey) <= kern_y)
    if in_kern:
        qmax = qavg * (1 + 6 * abs(ex) / L + 6 * abs(ey) / B)
        qmin = qavg * (1 - 6 * abs(ex) / L - 6 * abs(ey) / B)
        return {'qmax': qmax, 'qmin': qmin, 'qavg': qavg, 'mode': 'trapezoidal',
                'contact_x': L, 'contact_y': B, 'fraction': 1.0}
    # partial contact — solve governing axis 1-D, reduce the other contact
    ex_a = abs(ex); ey_a = abs(ey)
    if ex_a / kern_x >= ey_a / kern_y:
        cx = max(0.0, 3.0 * (L / 2.0 - ex_a))          # contact length along L
        qmax = 2.0 * P_total / (B * cx) if cx > 0 else 1e9
        cy = B
        frac = cx / L
    else:
        cy = max(0.0, 3.0 * (B / 2.0 - ey_a))          # contact length along B
        qmax = 2.0 * P_total / (L * cy) if cy > 0 else 1e9
        cx = L
        frac = cy / B
    return {'qmax': qmax, 'qmin': 0.0, 'qavg': qavg, 'mode': 'triangular',
            'contact_x': cx, 'contact_y': cy, 'fraction': frac}

# ================= section helpers ==========================================
TAU_C_TABLE = [
    (0.15,0.28),(0.25,0.36),(0.50,0.48),(0.75,0.56),(1.00,0.62),(1.25,0.67),
    (1.50,0.72),(1.75,0.75),(2.00,0.79),(2.50,0.82),(3.00,0.82),
]
def tau_c(pt_pct):
    if pt_pct <= TAU_C_TABLE[0][0]: return TAU_C_TABLE[0][1]
    for i in range(len(TAU_C_TABLE)-1):
        p1,t1 = TAU_C_TABLE[i]; p2,t2 = TAU_C_TABLE[i+1]
        if p1 <= pt_pct <= p2:
            return t1 + (t2-t1)*(pt_pct-p1)/(p2-p1)
    return TAU_C_TABLE[-1][1]

# IS 456 Cl 23.2.1 — tension steel modification factor Mt
# (pt_pct, Mt) pairs; pt_pct = 100 × Ast_prov / (b × d)
MT_TABLE = [
    (0.5, 2.00), (0.75, 1.90), (1.00, 1.75),
    (1.50, 1.47), (2.00, 1.28),
]

def mod_factor_mt(Ast_prov_mm2: float, b_m: float, d_m: float) -> float:
    """IS 456 Cl 23.2.1 tension-steel modification factor Mt.
    Clamps to table bounds; linearly interpolates between points.
    Returns a value in [1.28, 2.00].
    """
    if b_m <= 0 or d_m <= 0:
        return 1.0
    pt = 100.0 * Ast_prov_mm2 / (b_m * 1000 * d_m * 1000)
    if pt <= MT_TABLE[0][0]:
        return MT_TABLE[0][1]
    for i in range(len(MT_TABLE) - 1):
        p0, m0 = MT_TABLE[i]
        p1, m1 = MT_TABLE[i + 1]
        if pt <= p1:
            return m0 + (m1 - m0) * (pt - p0) / (p1 - p0)
    return MT_TABLE[-1][1]

def punch_perim(l, b, L, B, d, pos, xl, xr, yb, yt):
    """(perimeter, box_l, box_b) — the perimeter and the box it bounds.

    Each arm is d/2 or that side's overhang, whichever is smaller; a side on
    the pad edge is not counted (IS 456 Cl 31.6.2). Matches
    eccentric_footing._punch_perimeter, and the returned box is what Vu_punch
    must be taken over so force and perimeter describe the same rectangle.
    """
    half = d / 2.0
    ax = (min(half, max(0.0, xl)), min(half, max(0.0, xr)))
    ay = (min(half, max(0.0, yb)), min(half, max(0.0, yt)))
    n_x = (xl >= half) + (xr >= half)
    n_y = (yb >= half) + (yt >= half)
    per = n_x * (b + ay[0] + ay[1]) + n_y * (l + ax[0] + ax[1])
    return per, l + ax[0] + ax[1], b + ay[0] + ay[1]

def punch_check(l, b, L, B, d, qu, pos, xl, xr, yb, yt):
    """Punching shear check with reduced (boxed) perimeter.
    Returns (tau_p, tau_all, per, ok)."""
    per, box_l, box_b = punch_perim(l, b, L, B, d, pos, xl, xr, yb, yt)
    Vp = qu * max(0.0, L * B - box_l * box_b)
    tau_p = Vp/(per*d) if per*d > 0 else 1e9
    beta_c = min(b, l)/max(b, l)
    ks = min(1.0, 0.5+beta_c)
    # Bug 4 fix: IS 456 Cl 31.6.3 allowable punching stress = ks × 0.25 × √fck only.
    # tau_c(0.25) is the flexural shear capacity (0.36 N/mm² for M25) and must
    # NOT be used here — it underestimates the allowable by ~3.5×.
    tau_all = ks * 0.25 * math.sqrt(FCK) * 1000
    return tau_p, tau_all, per, tau_p <= tau_all

def ast_flex(Mu_kNm, b_m, d_m):
    """Singly reinforced Ast (mm^2). IS 456 Cl G-1.1."""
    b = b_m*1000; d = d_m*1000; Mu = Mu_kNm*1e6
    if Mu <= 0: return 0.0
    a2 = (0.87*FY)**2 / (FCK*b)
    a1 = -0.87*FY*d
    disc = a1*a1 - 4*a2*Mu
    if disc < 0: return 1e9
    return (-a1 - math.sqrt(disc)) / (2*a2)

def balanced_moment(b_m, d_m):
    """Mu,lim for singly reinforced section (kN·m). Cl 34.2.3 / Annex G."""
    b=b_m*1000; d=d_m*1000
    return R_COEF * b * d*d / 1e6

def select_mesh(Ast_req_mm2, width_m, d_m):
    """Pick T12 bars spaced ≤ 200 mm c/c. Returns (Ast_req, n, Ast_prov, spacing_mm).
    fieldReady uses T12 bars throughout the footing (14-T12@155, 10-T12@200).
    Min steel = 0.12% gross is enforced at the call site."""
    area = math.pi * BAR**2 / 4 * 1e6           # mm² per T12 bar  = 113.1 mm²
    n_min = max(2, math.ceil(Ast_req_mm2 / area))
    avail = (width_m - 2*COV) * 1000             # mm clear width for bars
    n_spc = 2 + math.ceil(avail / 200.0)         # enforce spacing ≤ 200 mm
    n = max(n_min, n_spc)
    spc = avail / (n - 1) if n > 1 else avail
    spc = max(75.0, min(200.0, spc))
    return Ast_req_mm2, n, n*area, spc

# ================= pad sizing (single eccentric pad) ========================
def size_single_pad(l, b, P1, WMx, WMy, pos):
    """Find the smallest constructible pad for the single-eccentric-pad case.
    Column sits on the boundary; pad grows inward.  Eccentricity = geometric
    offset + M/P.  Bearing checked against SBC_GROSS (IS 1904:2021 Cl 18).
    Returns (L, B, D) or None.
    """
    best = None
    D0 = 1.10          # estimate final depth so bearing check is realistic
    Lmin = l + 2*OUTER + 0.40 if pos in ('edge_x','corner') else l + 0.60
    Bmin = b + 2*OUTER + 0.40 if pos in ('edge_y','corner') else b + 0.60
    for L in [round(x*0.025,3) for x in range(int(Lmin/0.025), int(5.5/0.025)+1)]:
        for B in [round(x*0.025,3) for x in range(int(Bmin/0.025), int(5.5/0.025)+1)]:
            if max(L,B)/min(L,B) > ASPECT_MAX: continue
            xp, yp, xl, xr, yb, yt = projections(L, B, l, b, pos, P1, D0)
            Sw,_,_,_ = self_weight(L, B, D0)
            Ptot = P1 + Sw
            ex = xp + WMy / Ptot            # My causes eccentricity along L
            ey = yp + WMx / Ptot            # Mx causes eccentricity along B
            bp = bearing_pressure(Ptot, L, B, ex, ey)
            if bp['fraction'] < 2/3 - 1e-6: continue          # IS 1904:2021 Cl 15
            if bp['qmax'] > SBC_GROSS + 1e-6: continue        # compare gross vs gross
            # depth check (quick) — punching at D0
            d = D0 - COV - BAR/2
            qu = LF * bp['qmax']
            Vp = qu * (L*B - min(l+d,L)*min(b+d,B))
            b0 = 2*(min(l+d,L)+min(b+d,B))
            tau_p = Vp/(b0*d) if b0*d>0 else 1e9
            tau_all = 0.25*math.sqrt(FCK)*1000
            if tau_p > tau_all: continue
            # Prefer the SMALLEST constructible pad (minimise plan area), then
            # the aspect ratio — area-first, as the concrete definition of
            # "smallest pad" a designer expects.
            aspect = max(L,B)/min(L,B)
            key = (round(L*B,3), round(aspect,3))
            if best is None or key < best[0]:
                best = (key, L, B)
    if best is None: return None
    return best[1], best[2], D0

def _pad_converge(l, b, P1, WMx, WMy, pos, L, B, D, eccentric):
    """Grow D (then plan dims, inward) until every pad-level ULS check passes.

    Covers the full pad check set — bearing/contact, punching, one-way shear,
    flexure limit, column-base bearing and bar development — so the record's
    ok_all cannot be left False by a check the old depth-only loop never
    looked at (the 2026-12-15 defect: bond/lim/brg were never converged).
    eccentric=True keeps the geometric eccentricity (single eccentric pad);
    False bears uniformly (strap arrangement / interior concentric pad).
    Plan growth extends the INWARD projection only — projections() pins the
    boundary side to OUTER for every L/B, so growth never moves the pad past
    the property line.  Returns the final (L, B, D).
    """
    Ld = (BAR*1000 * 0.87*FY) / (4*TAU_BD_T)
    for _ in range(400):
        Sw,_,_,_ = self_weight(L, B, D)
        Ptot = P1 + Sw
        xp,yp,xl,xr,yb,yt = projections(L,B,l,b,pos, P1, D)
        if eccentric:
            ex = xp + WMy/Ptot; ey = yp + WMx/Ptot
        else:
            ex = ey = 0.0
        bp = bearing_pressure(Ptot, L, B, ex, ey)
        d = D - COV - BAR/2
        qu = LF*bp['qmax']
        tau_p, tau_all, per, pun_ok = punch_check(l, b, L, B, d, qu, pos, xl, xr, yb, yt)
        cant_x=max(xl,xr); cant_y=max(yb,yt)
        Mux=0.5*qu*B*cant_x**2; Muy=0.5*qu*L*cant_y**2
        Astx=max(ast_flex(Mux,B,d), PT_MIN/100*B*D*1e6)
        Asty=max(ast_flex(Muy,L,d), PT_MIN/100*L*D*1e6)
        ptx=100*Astx/(B*1000*d*1000); pty=100*Asty/(L*1000*d*1000)
        V1x=qu*B*max(0.0,cant_x-d); V1y=qu*L*max(0.0,cant_y-d)
        tau_1w_x=V1x/(B*d) if d>0 else 1e9
        tau_1w_y=V1y/(L*d) if d>0 else 1e9
        ok1w = tau_1w_x<=tau_c(ptx)*1000 and tau_1w_y<=tau_c(pty)*1000
        avail_x=cant_x*1000-COV*1000; avail_y=cant_y*1000-COV*1000
        bondx=avail_x>=Ld; bondy=avail_y>=Ld
        limx=Mux<=balanced_moment(B,d); limy=Muy<=balanced_moment(L,d)
        A1=min((l+4*D)*(b+4*D), L*B); ratio=min(2.0, math.sqrt(A1/(l*b)))
        brgok=(LF*P1)/(l*b) <= 0.45*FCK*ratio*1000
        pressok = bp['fraction']>=2/3-1e-6 and bp['qmax']<=SBC_GROSS+1e-6
        if all((pun_ok, ok1w, bondx, bondy, limx, limy, brgok, pressok)):
            return L, B, D
        # Growth policy: development grows the governing plan dim inward;
        # bearing grows the smaller dim; strength checks grow depth first and
        # only then widen the pad, capped at 2.0 m depth / 6.0 m plan.
        if not bondx:
            L=round(L+0.025,3)
        elif not bondy:
            B=round(B+0.025,3)
        elif not pressok:
            if L<=B: L=round(L+0.025,3)
            else: B=round(B+0.025,3)
        else:
            D+=0.025
            if D>2.0:
                D=2.0
                if cant_x>=cant_y: B=round(B+0.025,3)
                else: L=round(L+0.025,3)
        if max(L,B)/min(L,B)>ASPECT_MAX:
            if L>B: B=round(B+0.025,3)
            else: L=round(L+0.025,3)
        if L>6.0 or B>6.0:
            return L, B, D   # caller's ok_all reports the shortfall honestly
    return L, B, D

# ---- constants used by design_pad and strap_check -------------------------
# Bug 2 fix: these were originally defined AFTER design_pad(), causing a
# forward-reference — Python resolves names at call time so it worked at
# runtime under __main__, but any test that imports design_pad() and calls it
# before the module fully loads would hit NameError.  Moved here (before
# design_pad) so the names are always bound when design_pad is first called.
# Bug 6 fix: TAU_BD_TENSION was 1.92 (M20 value); M25 tension bond = 2.24 N/mm²
# per IS 456 Table 26.2.1.1 (1.6 × basic M20 value of 1.4 N/mm² × 25% increase).
TAU_BD_TENSION: float = 2.24   # N/mm², IS 456 Cl 26.2.1 (M25/Fe415 tension)
COVER_MM_STRAP: float = 50.0   # mm, cover to strap main steel

# Strap-endpoint pads must develop the T20 strap bars.  With a 90° hook
# (IS 456 Cl 26.2.2, 0.67·Ld) the required embedment is
# 0.67·Ld + cover = 0.67 × (415/(4×2.24)) × 20 + 50 ≈ 673 mm → D ≥ 0.70 m;
# rounded up to the 0.05 m depth grid used by the sizing loop → 0.70 m.
_LD_T20_MM = (FY / (4.0 * TAU_BD_TENSION)) * STRAP_BAR * 1000.0
STRAP_ANCHOR_D_MIN = math.ceil((0.67 * _LD_T20_MM + COVER_MM_STRAP) / 50.0) * 0.05

# Every footing that anchors a strap (source or target) gets the depth floor.
_STRAP_ENDPOINTS = set(STRAPS) | {t for v in STRAPS.values() for t, _, _ in v}


# ================= ULS checks ===============================================
def design_pad(name, l, b, P1, WMx, WMy, pos, straps):
    """Full design: choose single-pad or strap, run all ULS checks, return dict."""
    from project_basis import FG_NODE, fg_boundary_sides
    node_rec = FG_NODE.get(name, {})
    sides = fg_boundary_sides(name)
    Pu = LF * P1
    # --- try single eccentric pad first -------------------------------------
    single = size_single_pad(l, b, P1, WMx, WMy, pos)
    arrangement = 'single'
    if single is None and pos != 'center':
        arrangement = 'strap'
    # center = concentric single pad (no boundary eccentricity)
    if pos == 'center':
        arrangement = 'single'

    if arrangement == 'single':
        L, B, _D_est = single
        D = STRAP_ANCHOR_D_MIN if name in _STRAP_ENDPOINTS else 0.30
        # Converge the FULL pad check set (incl. development, Mu,lim and
        # column bearing) — depth first, then inward plan growth.
        L, B, D = _pad_converge(l, b, P1, WMx, WMy, pos, L, B, D, eccentric=True)
    else:
        # strap arrangement: pad sized for UNIFORM pressure (strap carries moment).
        # Keep the pad COMPACT (near-square, aspect ≤ ASPECT_MAX).  The earlier
        # version minimised the boundary-normal dimension, which pushed all the
        # area into the other axis and forced absurd elongated pads (e.g. 1400×2575).
        D_est = 0.75
        if pos == 'edge_x':
            Lmin, Bmin = l + 2*OUTER + 0.10, b + 0.30
        elif pos == 'edge_y':
            Lmin, Bmin = l + 0.30, b + 2*OUTER + 0.10
        else:  # corner
            Lmin, Bmin = l + 2*OUTER + 0.10, b + 2*OUTER + 0.10
        L = B = None
        best = None
        for Li in [round(x*0.025,3) for x in range(int(Lmin/0.025), int(4.0/0.025)+1)]:
            for Bi in [round(x*0.025,3) for x in range(int(Bmin/0.025), int(4.0/0.025)+1)]:
                if max(Li,Bi)/min(Li,Bi) > ASPECT_MAX: continue
                Sw,_,_,_ = self_weight(Li, Bi, D_est)
                if (P1+Sw)/(Li*Bi) > SBC_GROSS+1e-6: continue
                aspect = max(Li,Bi)/min(Li,Bi)
                key = (round(Li*Bi,3), round(aspect,3))
                if best is None or key < best[0]:
                    best = (key, Li, Bi)
        if best is not None:
            L, B = best[1], best[2]
        if L is None:
            return {'name':name,'infeasible':True,'pos':pos}
        D = STRAP_ANCHOR_D_MIN if name in _STRAP_ENDPOINTS else 0.30
        # Uniform-pressure pad: converge the FULL check set exactly like the
        # single-pad branch so no pad ships with a silently failed check.
        L, B, D = _pad_converge(l, b, P1, WMx, WMy, pos, L, B, D, eccentric=False)

    # --- final recalculation for the chosen arrangement ---------------------
    Sw,rc,pcc,soil = self_weight(L,B,D)
    Ptot = P1 + Sw
    d = D - COV - BAR/2
    xp,yp,xl,xr,yb,yt = projections(L,B,l,b,pos, P1, D)

    if arrangement == 'center':
        ex = ey = 0.0
        bp = bearing_pressure(Ptot, L, B, 0, 0)
        # For interior footings, bearing might marginally exceed SBC_GROSS after final
        # D is set (self-weight is higher). Grow both dimensions by 25mm if needed.
        while bp['qmax'] > SBC_GROSS + 1e-6 and L <= 6.0 and B <= 6.0:
            L = round(L + 0.025, 3); B = round(B + 0.025, 3)
            Sw,rc,pcc,soil = self_weight(L,B,D)
            Ptot = P1 + Sw
            bp = bearing_pressure(Ptot, L, B, 0, 0)
        q_uniform = True
    elif arrangement == 'strap':
        # strap removes the eccentricity from the pad -> uniform pressure
        # The strap carries P1×e + Mcol to the adjacent footing; the pad bears uniformly.
        ex = ey = 0.0
        bp = bearing_pressure(Ptot, L, B, 0, 0)
        # Grow pad if marginally over after final D self-weight addition
        while bp['qmax'] > SBC_GROSS + 1e-6 and L <= 6.0:
            if pos == 'edge_x':
                B = round(B + 0.025, 3)   # grow in the parallel direction (non-eccentric)
            elif pos == 'edge_y':
                L = round(L + 0.025, 3)
            else:
                L = round(L + 0.025, 3); B = round(B + 0.025, 3)
            Sw,rc,pcc,soil = self_weight(L,B,D)
            Ptot = P1 + Sw
            bp = bearing_pressure(Ptot, L, B, 0, 0)
        q_uniform = True
    else:
        ex = xp + WMy/Ptot
        ey = yp + WMx/Ptot
        bp = bearing_pressure(Ptot, L, B, ex, ey)
        # Grow pad (both dims, then L then B) if final self-weight pushed qmax over SBC
        guard = 0
        while bp['qmax'] > SBC_GROSS + 1e-6 and guard < 400:
            guard += 1
            if L <= B:
                L = round(L + 0.025, 3)
            else:
                B = round(B + 0.025, 3)
            if max(L,B)/min(L,B) > ASPECT_MAX:
                if L <= B: B = round(B + 0.025, 3)
                else: L = round(L + 0.025, 3)
            Sw,rc,pcc,soil = self_weight(L,B,D)
            Ptot = P1 + Sw
            xp,yp,xl,xr,yb,yt = projections(L,B,l,b,pos, P1, D)
            ex = xp + WMy/Ptot; ey = yp + WMx/Ptot
            bp = bearing_pressure(Ptot, L, B, ex, ey)
        q_uniform = (bp['mode']=='trapezoidal' and bp['fraction']==1.0)

    qmax_svc = bp['qmax']
    qmin_svc = bp['qmin']
    # Factored pressure = 1.5 × service peak (fieldReady: "1.5 × service peak, in
    # units that work with millimetres" = qu in kN/m²)
    qu = LF * qmax_svc

    # --- flexure (critical section at column face) --------------------------
    # X direction (bending about Y-Y, bars along X, width B, cantilever = max(xl,xr))
    cant_x = max(xl, xr)
    Mux = 0.5 * qu * B * cant_x**2
    Mulim_x = balanced_moment(B, d)
    Ast_x = ast_flex(Mux, B, d)
    Ast_min_x = PT_MIN/100.0 * B * 1000 * D * 1000     # 0.12% GROSS (B*D)
    Ast_x = max(Ast_x, Ast_min_x)
    Ax_req, nx, Ax_prov, spx = select_mesh(Ast_x, B, d)

    # Y direction (bars along Y, width L, cantilever = max(yb,yt))
    cant_y = max(yb, yt)
    Muy = 0.5 * qu * L * cant_y**2
    Mulim_y = balanced_moment(L, d)
    Ast_y = ast_flex(Muy, L, d)
    Ast_min_y = PT_MIN/100.0 * L * 1000 * D * 1000
    Ast_y = max(Ast_y, Ast_min_y)
    Ay_req, ny, Ay_prov, spy = select_mesh(Ast_y, L, d)

    # --- one-way shear at d ------------------------------------------------
    def ow(proj, width, Ast_prov, depth):
        V = qu * width * max(0.0, proj - depth)
        if V <= 0: return {'V':0.0,'tv':0.0,'tc':tau_c(0.15)*1000,'ok':True}
        tv = V/(width*depth)
        pt = 100*Ast_prov/(width*1000*depth*1000)
        tc = tau_c(pt)*1000
        return {'V':V,'tv':tv,'tc':tc,'ok':tv<=tc}
    shex = ow(cant_x, B, Ax_prov, d)
    shey = ow(cant_y, L, Ay_prov, d)

    # --- punching shear (reduced perimeter for edge/corner) -----------------
    # Edge column on boundary: 3-sided perimeter; corner: 2-sided (fieldReady).
    tau_p, tau_all_p, per, pun_ok = punch_check(l, b, L, B, d, qu, pos, xl, xr, yb, yt)
    pun = {'V':qu*max(0.0,L*B-min(l+d,L)*min(b+d,B)),'tv':tau_p,'tc':tau_all_p,'per':per,'ok':pun_ok}

    # --- bearing at column base ---------------------------------------------
    A1 = min((l+4*D)*(b+4*D), L*B); A2 = l*b
    ratio = min(2.0, math.sqrt(A1/A2))
    fbrg = Pu/A2
    fbrg_all = 0.45*FCK*ratio*1000
    brg = {'f':fbrg,'fall':fbrg_all,'ok':fbrg<=fbrg_all,'ratio':ratio}

    # --- development length -------------------------------------------------
    Ld = (BAR*1000 * 0.87*FY) / (4*TAU_BD_T)      # mm, Cl 26.2.1
    avail_x = cant_x*1000 - COV*1000
    avail_y = cant_y*1000 - COV*1000
    bond = {'Ld':Ld,'avail_x':avail_x,'avail_y':avail_y,
            'ok_x':avail_x>=Ld,'ok_y':avail_y>=Ld}

    # --- strap beams (only for strap arrangement) ---------------------------
    strap_res = []
    if arrangement == 'strap':
        for (tgt, sdir, span) in straps:
            link = next((f for f in TOPOLOGY_FINDINGS
                         if f["strap"] == f"{name}->{tgt}"), None)
            e = abs(xp if sdir=='x' else yp)
            Mc = WMy if sdir=='x' else WMx
            Mu_s = LF*(P1*e + Mc)
            # strap width = column dimension perpendicular to strap axis + 2 covers
            col_perp = b if sdir=='x' else l
            sw = max(0.300, col_perp + 2*STRAP_COV)
            strap_res.append(strap_design(Mu_s, span, sw) | {
                'target':tgt,'dir':sdir,'span':span,'e':e,'bw':sw,
                'diag': bool(link),
                'span_nodes_m': (link or {}).get('span_nodes_m')})

    aspect = max(L,B)/min(L,B)
    all_ok = (bp['fraction']>=2/3-1e-6 and qmax_svc<=SBC_GROSS+1e-6
              and shex['ok'] and shey['ok'] and pun['ok'] and brg['ok']
              and bond['ok_x'] and bond['ok_y']
              and Mux<=Mulim_x and Muy<=Mulim_y)
    if arrangement=='strap':
        all_ok = all_ok and all(not s.get('over',False) and not s.get('long_span',False) for s in strap_res)

    ov = outer_overhang(P1, pos, l, b, D)
    return {'name':name,'node':node_rec.get('node'),'column':node_rec.get('column'),
            'x_mm':node_rec.get('x_mm'),'from_front_mm':node_rec.get('from_front_mm'),
            'sides':list(sides),
            'l':l,'b':b,'P1':P1,'Pu':Pu,'WMx':WMx,'WMy':WMy,'pos':pos,
            'arrangement':arrangement,'outer_mm':round(ov * 1000.0),
            'L':L,'B':B,'D':D,'d':d,'xp':xp,'yp':yp,'proj':(xl,xr,yb,yt),
            'Sw':Sw,'rc':rc,'pcc':pcc,'soil':soil,'Ptot':Ptot,
            'ex':ex,'ey':ey,'bp':bp,'qmax_svc':qmax_svc,'qmin_svc':qmin_svc,'qu':qu,
            'cant_x':cant_x,'cant_y':cant_y,
            'Mux':Mux,'Muy':Muy,'Mulim_x':Mulim_x,'Mulim_y':Mulim_y,
            'Ast_x':Ax_req,'Ast_y':Ay_req,'nx':nx,'ny':ny,'Apx':Ax_prov,'Apy':Ay_prov,
            'spx':spx,'spy':spy,'Ast_min_x':Ast_min_x,'Ast_min_y':Ast_min_y,
            'shex':shex,'shey':shey,'pun':pun,'brg':brg,'bond':bond,
            'aspect':aspect,'straps':strap_res,'ok_all':all_ok,'infeasible':False}

# Bug 2 fix: TAU_BD_TENSION, COVER_MM_STRAP, _LD_T20_MM, STRAP_ANCHOR_D_MIN,
# and _STRAP_ENDPOINTS are now defined BEFORE design_pad (above).  The old
# block that re-defined them here has been removed to prevent duplicate
# bindings that confused early-import test callers.


def strap_design(Mu, span, bw):
    """Strap / grade beam design per fieldReady methodology.
    bw = beam width (m).  T20 main steel, T8 stirrups.
    fieldReady: "A beam ties the edge pad to the next footing. It hogs over its
    whole length, so its main steel is at the top."
    Returns dict with 'over' (D > STRAP_DMAX) and 'long_span' flags."""
    b = bw
    # Depth from balanced-moment check: Mu = R_COEF × b × d²  → d_req
    d_req = math.sqrt(max(Mu,0.0)*1e6/(R_COEF*b*1000)) if Mu>0 else 0.0
    D = math.ceil((d_req/1000 + STRAP_COV + STRAP_ST + STRAP_BAR/2)/0.05)*0.05
    D = max(STRAP_DMIN, D)
    d = D - STRAP_COV - STRAP_ST - STRAP_BAR/2
    Vu = Mu/(0.7*span) if span>0 else 0.0        # conservative: l_eff = 0.7 × span
    Ast = ast_flex(Mu, b, d)
    Ast_min = 0.85/FY * b*1000 * d*1000           # IS 456 Cl 26.5.1 beam min
    Ast = max(Ast, Ast_min)
    a20 = math.pi*STRAP_BAR**2/4*1e6              # mm² per T20 bar = 314.2 mm²
    nt = max(2, math.ceil(Ast/a20))
    aprov = nt*a20
    pt = 100*aprov/(b*1000*d*1000)
    tc_v = tau_c(pt)
    tv = Vu*1e3/(b*1000*d*1000) if d>0 else 0.0
    asv2 = 2*math.pi*STRAP_ST**2/4*1e6            # 2-legged T8 stirrups
    need = max(0.0, tv-tc_v)*b*1000/(0.87*FY)
    sv = asv2/need if need>1e-9 else 300.0
    # spacing must also satisfy the IS 456 Cl 26.5.1.6 cap 0.75·d (checked
    # again in strap_check) — round the cap down to the 25 mm spacing grid.
    sv_cap = min(300.0, math.floor(0.75 * d * 1000.0 / 25.0) * 25.0)
    sv = int(max(75.0, min(sv_cap, math.floor(sv/25)*25)))
    over = D > STRAP_DMAX
    long_span = span > STRAP_SPAN_MAX
    return {'Mu':Mu,'Vu':Vu,'D':D,'d':d,'Ast':Ast,'nt':nt,'aprov':aprov,
            'tv':tv*1000,'tc':tc_v*1000,'sv':sv,'bw':bw,
            'over':over,'long_span':long_span}


def strap_check(sd: dict, D_pad_near_m: float, D_pad_far_m: float) -> dict:
    """Full IS 456 ULS check on a sized strap beam.

    Augments the dict returned by ``strap_design()`` with per-check results
    and an ``ok_all`` flag.

    Parameters
    ----------
    sd             Dict from ``strap_design()`` (Mu, bw, d, aprov, nt, tv,
                   tc, sv, span, long_span, over …).
    D_pad_near_m   Pad thickness [m] of the source/near footing.
    D_pad_far_m    Pad thickness [m] of the target/far footing.

    Returns
    -------
    Extended dict with keys: Ast_req_mm2, Ast_min_mm2, flex_ok,
    flex_shortfall_mm2, shear_ok, sv_max_mm, Ld_mm, anch_near_ok,
    anch_far_ok, anch_hook_note, ld_ratio, ld_perm, sd_ok,
    torsion_review, void_warning, ok_all, checks_skipped.
    """
    import math as _math
    out = dict(sd)          # shallow copy so we never mutate the caller's dict
    skipped: list[str] = []

    def _get(key):
        v = out.get(key)
        return None if v is None else v

    Mu    = _get('Mu')      # kN·m
    bw    = _get('bw')      # m
    d     = _get('d')       # m
    aprov = _get('aprov')   # mm²
    span  = _get('span')    # m — added by the generator loop (task 4.1)

    # -----------------------------------------------------------------------
    # CHECK 1 — Flexure  (IS 456 Annex G-1.1 + Cl 26.5.1 min steel)
    # -----------------------------------------------------------------------
    if any(v is None for v in (Mu, bw, d, aprov)):
        skipped.append('flexure')
        out['Ast_req_mm2']        = None
        out['Ast_min_mm2']        = None
        out['flex_ok']            = None
        out['flex_shortfall_mm2'] = None
    else:
        Ast_req  = ast_flex(Mu, bw, d)                       # mm²
        Ast_min  = (0.85 / FY) * (bw * 1000) * (d * 1000)  # IS 456 Cl 26.5.1
        need     = max(Ast_req, Ast_min)
        shortfall = need - aprov
        out['Ast_req_mm2']        = round(Ast_req, 1)
        out['Ast_min_mm2']        = round(Ast_min, 1)
        out['flex_shortfall_mm2'] = round(shortfall, 1)
        out['flex_ok']            = shortfall <= 0.0

    # -----------------------------------------------------------------------
    # CHECK 2 — One-way shear  (IS 456 Cl 40.2 + Cl 26.5.1.6 spacing)
    # -----------------------------------------------------------------------
    import math as _math2
    tv_raw = _get('tv')   # already N/mm² (strap_design stores tv*1000 in key 'tv')
    tc_raw = _get('tc')   # same
    sv     = _get('sv')   # mm

    if any(v is None for v in (tv_raw, tc_raw, d, bw, sv)):
        skipped.append('shear')
        out['shear_ok']   = None
        out['sv_max_mm']  = None
    else:
        # strap_design stores tv and tc as N/mm² × 1000, so divide back
        tv_nmm = tv_raw / 1000.0
        tc_nmm = tc_raw / 1000.0

        sv_max = min(0.75 * d * 1000.0, 300.0)   # IS 456 Cl 26.5.1.6, mm
        out['sv_max_mm'] = round(sv_max, 1)

        spacing_ok = sv <= sv_max

        if tv_nmm > tc_nmm:
            asv2    = 2 * _math2.pi * (STRAP_ST ** 2) / 4 * 1e6  # 2-legged T8, mm²
            demand  = max(0.0, tv_nmm - tc_nmm) * (bw * 1000) / (0.87 * FY)
            sv_req  = asv2 / demand if demand > 1e-9 else 300.0
            demand_ok = sv <= sv_req
        else:
            demand_ok = True

        out['shear_ok'] = spacing_ok and demand_ok

    # -----------------------------------------------------------------------
    # CHECK 3 — Development / anchorage length  (IS 456 Cl 26.2.1 + 26.2.2)
    # -----------------------------------------------------------------------
    dia_main_mm = STRAP_BAR * 1000.0            # T20 = 20 mm
    Ld_mm = (FY / (4.0 * TAU_BD_TENSION)) * dia_main_mm
    out['Ld_mm'] = round(Ld_mm, 1)

    avail_near = D_pad_near_m * 1000.0 - COVER_MM_STRAP  # mm
    avail_far  = D_pad_far_m  * 1000.0 - COVER_MM_STRAP

    near_straight = avail_near >= Ld_mm
    far_straight  = avail_far  >= Ld_mm

    # IS 456 Cl 26.2.2 — 90° hook reduces required anchorage length by 33 %
    Ld_hook    = 0.67 * Ld_mm
    near_hook  = avail_near >= Ld_hook
    far_hook   = avail_far  >= Ld_hook

    hook_parts = []
    if not near_straight:
        suffix = f" (hook OK: {Ld_hook:.0f} mm)" if near_hook else " (hook also insufficient)"
        hook_parts.append(
            f"near pad: avail {avail_near:.0f} mm < Ld {Ld_mm:.0f} mm" + suffix
        )
    if not far_straight:
        suffix = f" (hook OK: {Ld_hook:.0f} mm)" if far_hook else " (hook also insufficient)"
        hook_parts.append(
            f"far pad: avail {avail_far:.0f} mm < Ld {Ld_mm:.0f} mm" + suffix
        )

    out['anch_near_ok']   = near_straight or near_hook
    out['anch_far_ok']    = far_straight  or far_hook
    out['anch_hook_note'] = ("Straight anchorage insufficient — " + "; ".join(hook_parts)
                             if hook_parts else None)

    # -----------------------------------------------------------------------
    # CHECK 4 — Span-depth ratio  (IS 456 Cl 23.2 + Cl 23.2.1)
    # -----------------------------------------------------------------------
    if any(v is None for v in (span, d, aprov, bw)):
        skipped.append('span_depth')
        out['ld_ratio'] = None
        out['ld_perm']  = None
        out['sd_ok']    = None
    else:
        ld_ratio = span / d
        Mt       = mod_factor_mt(aprov, bw, d)
        ld_perm  = 20.0 * Mt       # basic ratio × modification factor
        out['ld_ratio'] = round(ld_ratio, 2)
        out['ld_perm']  = round(ld_perm, 2)
        out['sd_ok']    = ld_ratio <= ld_perm

    # -----------------------------------------------------------------------
    # FLAGS — Torsion review + void warning
    # -----------------------------------------------------------------------
    out['torsion_review'] = bool(span is not None and span > STRAP_SPAN_MAX)
    # void_warning stays True until site confirms the 100 mm compressible void
    out['void_warning']   = True

    # -----------------------------------------------------------------------
    # AGGREGATE ok_all
    # Checks in checks_skipped are excluded from the conjunction.
    # torsion_review and void_warning are flags, not pass/fail checks.
    # -----------------------------------------------------------------------
    check_map = {
        'flexure':    out.get('flex_ok'),
        'shear':      out.get('shear_ok'),
        'anchorage':  out.get('anch_near_ok') and out.get('anch_far_ok'),
        'span_depth': out.get('sd_ok'),
    }
    active = {k: v for k, v in check_map.items() if k not in skipped}
    out['ok_all'] = all(bool(v) for v in active.values()) if active else False

    out['checks_skipped'] = skipped
    return out


# ================= reporting ================================================
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:20px;max-width:1100px}
h1{font-size:15px;color:#1a1a8c}
h2{font-size:12px;color:#8b0068;background:#f4eefb;padding:4px 6px;border-radius:3px}
table{border-collapse:collapse;width:100%;margin:6px 0}
td,th{border:1px solid #ccc;padding:3px 6px;vertical-align:top}
th{background:#e8e0f0;text-align:left;font-size:10px}
.ok{color:#006600;font-weight:bold}
.fail{color:#cc0000;font-weight:bold}
.clause{color:#555;font-style:italic;font-size:9px}
.note{font-size:10px;color:#555}
.res{background:#fff8ff;border:2px solid #8b0068;padding:8px 12px;border-radius:4px;margin:8px 0}
.kw{font-weight:bold}
"""

def yn(o): return '<span class="ok">PASS</span>' if o else '<span class="fail">FAIL</span>'
def f2(x): return f"{x:.2f}"
def f3(x): return f"{x:.3f}"
def fi(x): return f"{x:.0f}"

def mode_text(m):
    return {'edge_x':'EDGE (boundary normal to X)','edge_y':'EDGE (boundary normal to Y)',
            'corner':'CORNER (two boundary sides)','center':'INTERIOR (concentric)'}[m]

def arr_text(a, pos=None):
    if a == 'single':
        return 'Concentric flat pad (interior)' if pos == 'center' else 'Single eccentric pad'
    return {'strap':'Strap / grade beam','center':'Concentric (interior)'}[a]

def svg_plan(r):
    L,B=r['L'],r['B']; xp,yp=r['xp'],r['yp']; l,b=r['l'],r['b']
    sc=220.0/max(L,B); W=L*sc; H=B*sc; pad=40
    cx=pad+W/2; cy=pad+H/2
    colx=cx+xp*sc; coly=cy-yp*sc
    return (f'<svg width="{W+2*pad:.0f}" height="{H+2*pad:.0f}" style="background:#fff">'
            f'<rect x="{pad}" y="{pad}" width="{W:.1f}" height="{H:.1f}" fill="#eef6ff" stroke="#1a1a8c" stroke-width="2"/>'
            f'<rect x="{colx-l*sc/2:.1f}" y="{coly-b*sc/2:.1f}" width="{l*sc:.1f}" height="{b*sc:.1f}" fill="#d9d9d9" stroke="#000"/>'
            f'<line x1="{pad}" y1="{cy:.1f}" x2="{pad+W:.1f}" y2="{cy:.1f}" stroke="#bbb" stroke-dasharray="4 3"/>'
            f'<line x1="{cx:.1f}" y1="{pad}" x2="{cx:.1f}" y2="{pad+H:.1f}" stroke="#bbb" stroke-dasharray="4 3"/>'
            f'<text x="{colx:.1f}" y="{coly+3:.1f}" font-size="9" text-anchor="middle">COL</text>'
            f'<text x="{cx:.1f}" y="{pad-6}" font-size="9" text-anchor="middle">L={L*1000:.0f}</text>'
            f'<text x="{pad-6}" y="{cy:.1f}" font-size="9" text-anchor="end">B={B*1000:.0f}</text>'
            f'</svg>')

def rep(r):
    if r.get('infeasible'):
        return (f"<!DOCTYPE html><html><head><meta charset='UTF-8'><title>{r['name']}</title>"
                f"<style>{CSS}</style></head><body><h1>{r['name']} — NO FEASIBLE PAD</h1></body></html>")
    xl,xr,yb,yt=r['proj']; bp=r['bp']
    status = '<span class="ok">ALL CHECKS PASS</span>' if r['ok_all'] else '<span class="fail">REVIEW REQUIRED</span>'
    srows=''
    for s in r['straps']:
        diag = (' <span class="fail">DIAGONAL GRID LINK — real centre-to-centre '
                f"{s.get('span_nodes_m') or '?'} m, not the {s['span']:.2f} m "
                'axial span designed; REVIEW before issue</span>') if s.get('diag') else ''
        srows += (f"<tr><td>{r['name']} → {s['target']} ({s['dir']})</td>"
                  f"<td>M<sub>u</sub> {s['Mu']:.0f} kN·m (e={s['e']*1000:.0f} mm, span {s['span']:.2f} m) "
                  f" → {s['bw']*1000:.0f}×{s['D']*1000:.0f} mm, {s['nt']}–T20 top, 2–T20 bottom, "
                  f"T8 @ {s['sv']} c/c → {yn(not s['over'] and not s['long_span'])}{diag}</td></tr>")
    strap_blk = ''
    if r['straps']:
        strap_blk = (f"<h2>Strap / Grade Beam <span class='clause'>IS 456 Cl 22, 26.5; fieldReady methodology</span></h2>"
                     f"<table><tr><th>Strap</th><th>Design</th></tr>{srows}"
                     f"<tr><td class='note' colspan=2>Strap must NOT bear on soil — 100 mm void below the soffit (fieldReady). "
                     f"Reaction delivered to the target footing. Hogging moment → main steel at TOP (IS 456 Cl 26.5.1).</td></tr></table>")
    arr = arr_text(r['arrangement'], r['pos'])
    kern_x = r['L']/6; kern_y = r['B']/6
    e_ratio_x = abs(r['ex'])/kern_x if kern_x else 0
    e_ratio_y = abs(r['ey'])/kern_y if kern_y else 0
    in_kern = (e_ratio_x<=1) and (e_ratio_y<=1)
    sbc_label = f"{SBC:.0f} kN/m² net (gross = {SBC_GROSS:.1f})" if SBC_NET else f"{SBC:.0f} kN/m² gross"
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>{r['name']} — Eccentric Footing</title>
<style>{CSS}</style></head><body>
<h1>{r['name']} — Eccentric Footing Design (IS 456:2000 | fieldReady methodology)</h1>
<p>RAJAT VILLA | SBC {sbc_label} | M25 / Fe415 | Df = {DF*1000:.0f} mm |
{mode_text(r['pos'])} | <b>Arrangement:</b> {arr} | <b>Status:</b> {status}</p>
<p class="note">Code references: IS 456:2000 Cl 22, 26.2, 26.5, 31.6, 34.1–34.3, 40, Table 19, Annex G;
IS 1904:2021 Cl 15 and 18.  Strap footing theory per standard Indian foundation texts.</p>

<div class="res">
<b>RESULT:</b> Pad <b>{r['L']*1000:.0f} × {r['B']*1000:.0f} × {r['D']*1000:.0f} mm</b> |
Steel inward (along L): <b>T12 — {r['nx']} nos @ {r['spx']:.0f} mm c/c</b> |
Steel across (along B): <b>T12 — {r['ny']} nos @ {r['spy']:.0f} mm c/c</b> |
Bearing used / allowed: <b>{r['qmax_svc']:.1f} / {SBC_GROSS:.1f} kN/m²</b> | {status}
</div>

<h2>1 · Design Inputs <span class="clause">fieldReady — Section 1</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>Note</th></tr>
<tr><td>Arrangement</td><td>{arr}</td><td>—</td><td class="clause">fieldReady: single eccentric pad or strap beam</td></tr>
<tr><td>Service load P₁</td><td>{r['P1']:.1f}</td><td>kN</td><td>column service load (STRUDS schedule)</td></tr>
<tr><td>Column size b₁ (along pad) × d₁ (across)</td><td>{r['l']*1000:.0f} × {r['b']*1000:.0f}</td><td>mm</td><td></td></tr>
<tr><td>Working moment Mx / My</td><td>{r['WMx']:.2f} / {r['WMy']:.2f}</td><td>kN·m</td><td>at column base</td></tr>
<tr><td>SBC</td><td>{sbc_label}</td><td></td><td class="clause">IS 1904:2021 Cl 18 — gross = net + γ_s × Df</td></tr>
<tr><td>Founding depth Df</td><td>{DF*1000:.0f}</td><td>mm</td><td class="clause">IS 1904:2021 Cl 15</td></tr>
<tr><td>Concrete grade / Steel grade</td><td>M{FCK:.0f} / Fe{FY:.0f}</td><td>N/mm²</td><td></td></tr>
<tr><td>Clear cover (bottom) / Footing bar dia</td><td>{COV*1000:.0f} / {BAR*1000:.0f} (T12)</td><td>mm</td><td class="clause">IS 456 Cl 26.4.2</td></tr>
<tr><td>PCC blinding thickness</td><td>{PCC_T*1000:.0f} (+{PCC_EXT*1000:.0f} mm wider all round)</td><td>mm</td><td class="clause">fieldReady: 150 mm wider all round</td></tr>
<tr><td>Boundary projection (overhang past property line)</td><td>{OUTER*1000:.0f}</td><td>mm</td><td class="clause">fieldReady: "overhang past the line is normally zero — the pad may not cross the line"</td></tr>
<tr><td>Min steel</td><td>{PT_MIN:.2f}% of gross section</td><td></td><td class="clause">IS 456 Cl 34.5.1</td></tr>
</table>

<h2>Plan &amp; Position</h2>
{svg_plan(r)}
<table>
<tr><td>Pad L × B × D</td><td><b>{r['L']*1000:.0f} × {r['B']*1000:.0f} × {r['D']*1000:.0f} mm</b> (aspect {r['aspect']:.2f})</td></tr>
<tr><td>Column size</td><td>{r['l']*1000:.0f} (X) × {r['b']*1000:.0f} (Y) mm</td></tr>
<tr><td>STAAD node / column mark</td><td>{r.get('node') or '—'} / {r.get('column') or '—'}</td></tr>
<tr><td>Column plan position (from left grid / from front grid)</td>
    <td>{(r.get('x_mm') if r.get('x_mm') is not None else '—')} / {(r.get('from_front_mm') if r.get('from_front_mm') is not None else '—')} mm</td></tr>
<tr><td>Boundary sides (column sits on)</td><td>{(', '.join(r.get('sides') or [])) or 'none — interior'}</td></tr>
<tr><td>Column centre offset from pad centre (xp, yp)</td><td>{r['xp']*1000:.0f} mm, {r['yp']*1000:.0f} mm</td></tr>
<tr><td>Projections: inward (−X) / boundary (+X)</td><td>{xl*1000:.0f} / {xr*1000:.0f} mm</td></tr>
<tr><td>Projections: inward (−Y) / boundary (+Y)</td><td>{yb*1000:.0f} / {yt*1000:.0f} mm</td></tr>
</table>

<h2>2 · The Eccentricity, and What Carries It <span class="clause">IS 456, Cl 34.2 — eccentric bearing</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>How it is worked out</th><th>Limit / allowable</th><th>Status</th></tr>
<tr><td>Column centre from property line (X / Y)</td>
    <td>{(OUTER+r['l']/2)*1000 if r['pos'] in ('edge_x','corner') else 0:.0f} / {(OUTER+r['b']/2)*1000 if r['pos'] in ('edge_y','corner') else 0:.0f}</td>
    <td>mm</td><td>Overhang past the line + half the column</td><td>—</td><td>—</td></tr>
<tr><td>Pad centre from property line (X / Y)</td>
    <td>{(r['L']/2)*1000 if r['pos'] in ('edge_x','corner') else 0:.0f} / {(r['B']/2)*1000 if r['pos'] in ('edge_y','corner') else 0:.0f}</td>
    <td>mm</td><td>Pad grows inward; its centre moves away from the column</td><td>—</td><td>—</td></tr>
<tr><td>Eccentricity e (along L / along B)</td>
    <td><b>{r['ex']*1000:.0f} / {r['ey']*1000:.0f}</b></td>
    <td>mm</td><td>Geometric offset xp + M/P (how far the load resultant sits from the centre of the bearing area)</td><td>—</td><td>—</td></tr>
<tr><td>Middle third — L/6 / B/6</td>
    <td>{kern_x*1000:.0f} / {kern_y*1000:.0f}</td>
    <td>mm</td><td>While e stays inside this, the whole pad bears and the pressure is trapezoidal</td><td>—</td><td>—</td></tr>
<tr><td>e / (middle third) — along L / along B</td>
    <td>{e_ratio_x:.2f} / {e_ratio_y:.2f}</td>
    <td>—</td><td>≤ 1.0 → trapezoidal; > 1.0 → partial contact (triangular) — soil cannot pull</td><td>—</td><td>—</td></tr>
<tr><td>Moment the eccentricity makes</td>
    <td>{(r['P1']*max(abs(r['ex']),abs(r['ey']))):.1f}</td>
    <td>kN·m</td><td>P₁ × e. On the strapped case this is what the strap beam carries back</td><td>—</td><td>—</td></tr>
<tr><td>Eccentricity against the middle third</td>
    <td>{max(e_ratio_x, e_ratio_y):.2f}</td>
    <td>—</td>
    <td>{'At or below 1.00: whole pad bears (trapezoidal). Above it: part of the pad lifts — the contact check below then governs.' if max(e_ratio_x,e_ratio_y)<=1.0 else 'Above 1.00: part of the pad lifts; triangular pressure over reduced contact length.'}</td>
    <td>—</td><td>—</td></tr>
</table>

<h2>3 · Bearing on the Soil <span class="clause">IS 1904:2021, Cl 15 and 18</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>How it is worked out</th><th>Limit / allowable</th><th>Status</th></tr>
<tr><td>Plan area A</td><td>{r['L']*r['B']:.3f}</td><td>m²</td><td>A = L × B</td><td>—</td><td>—</td></tr>
<tr><td>Self weight: RC pad</td><td>{r['rc']:.1f}</td><td>kN</td><td>Reinforced concrete at {GAMMA_C:.0f} kN/m³; the strap is counted in the strapped case</td><td>—</td><td>—</td></tr>
<tr><td>Self weight: PCC blinding + soil above pad</td><td>{r['pcc']+r['soil']:.1f}</td><td>kN</td><td>Blinding {PCC_EXT*1000:.0f} mm wider all round ({PCC_T*1000:.0f} mm thick), plus backfill above the pad</td><td>—</td><td>—</td></tr>
<tr><td>Vertical load on soil (Ptot)</td><td><b>{r['Ptot']:.1f}</b></td><td>kN</td><td>{'A strapped pad carries its own column only — the strap moves the moment, not the load' if r['arrangement']=='strap' else 'P₁ + self weight'}</td><td>—</td><td>—</td></tr>
<tr><td>Gross pressure, if it were central</td><td>{r['bp']['qavg']:.1f}</td><td>kN/m²</td><td>N / A, before eccentricity</td><td>—</td><td>—</td></tr>
<tr><td>Contact length (when e > L/6) — X / Y</td><td>{bp['contact_x']*1000:.0f} / {bp['contact_y']*1000:.0f}</td><td>mm</td><td>3·(L/2 − e) on the governing axis; soil cannot pull</td><td>—</td><td>—</td></tr>
<tr><td>Maximum pressure under pad</td><td><b>{bp['qmax']:.1f}</b></td><td>kN/m²</td><td>Trapezoidal inside the middle third, triangular outside; uniform when a strap carries the moment</td><td>—</td><td>—</td></tr>
<tr><td>Minimum pressure under pad</td><td>{bp['qmin']:.1f}</td><td>kN/m²</td><td>Zero once contact is lost over part of the pad</td><td>—</td><td>—</td></tr>
<tr><td>Pad still in contact with soil</td>
    <td>{bp['fraction']*100:.0f}%</td><td>—</td>
    <td>Soil cannot pull. Keeping at least two-thirds of a single pad bearing is the usual practical limit; a strapped pad bears over all of itself</td>
    <td>≥ 67% (IS 1904:2021 Cl 15)</td><td>{yn(bp['fraction']>=2/3-1e-6)}</td></tr>
<tr><td>Pressure compared with SBC (gross)</td>
    <td>{bp['qmax']:.1f}</td><td>kN/m²</td>
    <td>Gross SBC = net {SBC:.0f} + γ_s×Df = {SBC_GROSS:.1f} kN/m² (IS 1904:2021 Cl 18)</td>
    <td>≤ {SBC_GROSS:.1f}</td><td>{yn(bp['qmax']<=SBC_GROSS+1e-6)}</td></tr>
</table>

<h2>4 · The Pad as a Cantilever <span class="clause">IS 456, Cl 34.2.3 and Annex G-1.1</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>How it is worked out</th><th>Limit</th><th>Status</th></tr>
<tr><td>Factored pressure, peak (qu)</td><td>{r['qu']:.4f}</td><td>kN/m²</td><td>1.5 × service peak, in units that work with millimetres</td><td>—</td><td>—</td></tr>
<tr><td>Cantilever inward from column face (along L)</td><td>{r['cant_x']*1000:.0f}</td><td>mm</td><td>Inner column face to far edge of pad — conservative, because the pressure falls away from the property line</td><td>—</td><td>—</td></tr>
<tr><td>Cantilever across (along B)</td><td>{r['cant_y']*1000:.0f}</td><td>mm</td><td>Column face to side edge of pad</td><td>—</td><td>—</td></tr>
<tr><td>Design cantilever (longer governs depth)</td><td>{max(r['cant_x'],r['cant_y'])*1000:.0f}</td><td>mm</td><td>The longer of the two governs the depth requirement</td><td>—</td><td>—</td></tr>
<tr><td>Effective depth d</td><td>{r['d']*1000:.0f}</td><td>mm</td><td>d = D − cover − φ/2 (T12)</td><td>—</td><td>—</td></tr>
<tr><td>Moment inward, Mu (kN·m)</td><td>{r['Mux']:.2f}</td><td>kN·m</td><td>qu × c²/2 — conservative because the pressure falls away from the property line</td><td>—</td><td>—</td></tr>
<tr><td>Moment across, Mu (kN·m)</td><td>{r['Muy']:.2f}</td><td>kN·m</td><td>qu × c²/2 — the cantilever across the width</td><td>—</td><td>—</td></tr>
<tr><td>Balanced moment capacity Mu,lim — inward / across</td>
    <td>{r['Mulim_x']:.1f} / {r['Mulim_y']:.1f}</td><td>kN·m</td>
    <td>R·b·d²; beyond it the section needs compression steel (Annex G)</td>
    <td>Mu,lim ≥ Mu</td><td>{yn(r['Mux']<=r['Mulim_x'] and r['Muy']<=r['Mulim_y'])}</td></tr>
<tr><td>Steel inward required (Ast)</td><td>{r['Ast_x']:.0f}</td><td>mm²</td><td>Annex G-1.1 solved for Ast</td><td>—</td><td>—</td></tr>
<tr><td>Steel across required (Ast)</td><td>{r['Ast_y']:.0f}</td><td>mm²</td><td>Annex G-1.1 solved for Ast</td><td>—</td><td>—</td></tr>
<tr><td>Minimum steel inward (0.12% gross B×D)</td><td>{r['Ast_min_x']:.0f}</td><td>mm²</td><td>0.12% of gross section (IS 456 Cl 34.5.1)</td><td>—</td><td>—</td></tr>
<tr><td>Minimum steel across (0.12% gross L×D)</td><td>{r['Ast_min_y']:.0f}</td><td>mm²</td><td>0.12% of gross section</td><td>—</td><td>—</td></tr>
<tr><td><b>Provide — inward (along L, over width B)</b></td>
    <td><b>T12 — {r['nx']} nos @ {r['spx']:.0f} mm c/c</b></td>
    <td>({r['Apx']:.0f} mm²)</td><td>T12 bars, spacing ≤ 200 mm c/c (IS 456 Cl 26.3.3)</td><td>—</td><td>—</td></tr>
<tr><td><b>Provide — across (along B, over length L)</b></td>
    <td><b>T12 — {r['ny']} nos @ {r['spy']:.0f} mm c/c</b></td>
    <td>({r['Apy']:.0f} mm²)</td><td>T12 bars, spacing ≤ 200 mm c/c</td><td>—</td><td>—</td></tr>
</table>

<h2>5 · Shear <span class="clause">IS 456, Cl 31.6 (punching) and Cl 33.2.4 (one-way)</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>How it is worked out</th><th>Limit</th><th>Status</th></tr>
<tr><td>One-way shear — inward: V / τv / τc</td>
    <td>{r['shex']['V']:.1f} / {r['shex']['tv']:.0f} / {r['shex']['tc']:.0f}</td><td>kN / kN/m²</td>
    <td>Critical section at d from column face; τc from IS 456 Table 19</td><td>τv ≤ τc</td><td>{yn(r['shex']['ok'])}</td></tr>
<tr><td>One-way shear — across: V / τv / τc</td>
    <td>{r['shey']['V']:.1f} / {r['shey']['tv']:.0f} / {r['shey']['tc']:.0f}</td><td>kN / kN/m²</td>
    <td>At distance d from column face</td><td>τv ≤ τc</td><td>{yn(r['shey']['ok'])}</td></tr>
<tr><td>Punching shear Vp</td><td>{r['pun']['V']:.1f}</td><td>kN</td>
    <td>Load outside the critical perimeter at d/2 from column face (IS 456 Cl 31.6.1)</td><td>—</td><td>—</td></tr>
<tr><td>Punching perimeter b₀</td><td>{r['pun']['per']:.2f}</td><td>m</td>
    <td>{'3-sided: one face on property line (edge column)' if r['pos'] in ('edge_x','edge_y') else '2-sided: two faces on property lines (corner column)' if r['pos']=='corner' else 'Full 4-sided perimeter (interior column)'}</td>
    <td>—</td><td>—</td></tr>
<tr><td>Punching τv / τc,allow</td>
    <td>{r['pun']['tv']:.0f} / {r['pun']['tc']:.0f}</td><td>kN/m²</td>
    <td>τc,allow = ks × 0.25 × √fck × 1000 kN/m²; ks = 0.5 + βc ≤ 1.0 (IS 456 Cl 31.6.3)</td>
    <td>τv ≤ τc</td><td>{yn(r['pun']['ok'])}</td></tr>
</table>

<h2>6 · Bearing at Column Base <span class="clause">IS 456, Cl 34.4</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>How it is worked out</th><th>Limit</th><th>Status</th></tr>
<tr><td>Column-base bearing stress (Pu / A_col)</td><td>{r['brg']['f']:.0f}</td><td>kN/m²</td>
    <td>Factored column load ÷ column plan area</td><td>—</td><td>—</td></tr>
<tr><td>Allowable: 0.45 × fck × √(A1/A2)</td><td>{r['brg']['fall']:.0f}</td><td>kN/m²</td>
    <td>√(A1/A2) limited to 2.0; A1 = dispersed area in footing, A2 = column area (Cl 34.4)</td>
    <td>—</td><td>{yn(r['brg']['ok'])}</td></tr>
</table>

<h2>7 · Anchorage / Development Length <span class="clause">IS 456, Cl 26.2.1</span></h2>
<table>
<tr><th>Item</th><th>Value</th><th>Unit</th><th>How it is worked out</th><th>Limit</th><th>Status</th></tr>
<tr><td>Development length Ld (T12 bar, tension)</td><td>{r['bond']['Ld']:.0f}</td><td>mm</td>
    <td>(φ × 0.87 × fy) / (4 × τbd,t) — Cl 26.2.1; τbd,t = {TAU_BD_T:.2f} N/mm² for M25</td><td>—</td><td>—</td></tr>
<tr><td>Available anchorage — inward / across</td>
    <td>{r['bond']['avail_x']:.0f} / {r['bond']['avail_y']:.0f}</td><td>mm</td>
    <td>Cantilever − cover; bend and upturn credited (IS 456 Cl 26.2.2)</td>
    <td>≥ Ld</td><td>{yn(r['bond']['ok_x'] and r['bond']['ok_y'])}</td></tr>
</table>

{strap_blk}

<div class="res">
<h2 style="background:transparent;padding:0;margin:0">Summary — {r['name']}</h2>
<p><b>{r['L']*1000:.0f} × {r['B']*1000:.0f} × {r['D']*1000:.0f} mm</b> |
Bearing {r['qmax_svc']:.1f} / {SBC_GROSS:.1f} kN/m² |
T12 — {r['nx']} nos @ {r['spx']:.0f} mm c/c (inward) / T12 — {r['ny']} nos @ {r['spy']:.0f} mm c/c (across) |
{status}</p>
<p class="note">Working loads from STRUDS schedule (RAJATFDR.html). Boundary projection = {OUTER*1000:.0f} mm (column face on property line). Self weight = RC pad + PCC blinding + backfill. {'Strap carries P·e + column base moment to the adjacent footing; strap must not bear on soil (100 mm void below).' if r['straps'] else 'Single eccentric pad — partial contact allowed but contact fraction ≥ 2/3 (IS 1904:2021 Cl 15). Strap arrangement could also be used to unload the eccentricity if required.'}</p>
<p class="note">Code: IS 456:2000 Cl 22, 26.2, 26.5, 31.6, 34.1–34.3, 40, Table 19, Annex G; IS 1904:2021 Cl 15 and 18. Strap footing theory per standard Indian foundation texts (fieldReady methodology). NOT a construction document — qualified engineer sign-off required.</p>
</div>
</body></html>"""

# ================= strap junction plumbing (CODE-JUNCTION 0027) =============
# Consumes the strap-component candidate flag inside the generator run and
# writes the strap comparison schedule; a rejected strap is recorded as a
# row with its verdict, never an aborted run.

#: Setback a strap falls back to when the plain pad was derived, not stated.
STRAP_DEFAULT_SETBACK_MM = 300.0

STRAP_COLUMNS = ("pad", "governing", "reason", "front_mm", "beam_mm",
                 "rear_mm", "e_mm", "beam_top_mm2")


def strap_row(pad, plain, rear_gap_mm):
    """A strap attempt for this pad, or None when the pad is not a candidate.

    The strap inherits the setback the plain pad already had, so the two rows
    differ only in the mechanism and can be compared directly.  A strap that
    fails is recorded with its verdict — evidence about the plot, not an error
    in the run.

    ``needs_strap()`` returns False for infeasible pads because an infeasible
    plain pad never got a shape to judge.  But if the caller explicitly provided
    an overhang over the strap trigger the pad IS a candidate regardless of
    feasibility — the reason it failed is precisely the eccentricity the strap
    is meant to relieve.  We attempt the strap in both cases; ``needs_strap``
    covers the feasible path, the overhang check covers the infeasible one.
    """
    geom = plain.get("geometry", {})
    overhang = geom.get("outer_overhang_mm") or 0.0
    pos = geom.get("position", "center")
    is_candidate = (strap.needs_strap(plain)
                    or (not plain.get("feasible")
                        and pos in ("edge_x", "edge_y")
                        and overhang > strap.STRAP_TRIGGER_OVERHANG_MM))
    if not is_candidate:
        return None
    if rear_gap_mm is None:
        return {"pad": pad, "governing": "no_rear_gap",
                "reason": "no rear clear distance in the fixture table"}
    setback = overhang or STRAP_DEFAULT_SETBACK_MM
    try:
        r = strap.design_strap(
            plain["loads"]["P_kN"],
            setback_mm=setback, gap_mm=rear_gap_mm,
            net_sbc_kpa=None, sbc_gross_kpa=SBC_GROSS, df_mm=DF * 1000.0,
            col_x_mm=plain["geometry"]["col_x_mm"],
            col_y_mm=plain["geometry"]["col_y_mm"],
            position=plain["geometry"]["position"])
    except (CodeViolation, GeometryError, InputError,
            ValueError, ArithmeticError) as exc:
        return {"pad": pad, "governing": getattr(exc, "field", None) or "strap_error",
                "reason": str(exc)}
    governing = r.get("governing")
    if governing:
        return {"pad": pad, "governing": governing,
                "reason": r.get("infeasible_reason") or ""}
    return {"pad": pad, "governing": None,
            "front_mm": (r["front"]["geometry"]["length_mm"],
                         r["front"]["geometry"]["width_mm"]),
            "beam_mm": (r["beam"]["width_mm"], r["beam"]["depth_mm"]),
            "rear_mm": ((r["rear"]["geometry"]["length_mm"],
                         r["rear"]["geometry"]["width_mm"])
                        if r.get("rear") else None),
            "e_mm": r["e_mm"], "beam_top_mm2": r["beam"]["top"].get("provided_mm2")}


def write_strap_summary(rows, path="strap_summary.csv"):
    """Write the strap comparison. Header only when no pad is a candidate."""
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(STRAP_COLUMNS)
        for row in rows:
            writer.writerow([row.get(c, "") for c in STRAP_COLUMNS])
    return len([r for r in rows if not r.get("governing")])


# ================= strap schedule writers ====================================

_VOID_NOTE = (
    "100 mm compressible void required below every strap soffit"
    " \u2014 strap must NOT bear on soil (IS\u00a0456 Cl\u00a022.2)"
)

_STRAP_CSV_HEADER = (
    "name,axis,e_mm,Mu,Vu,b_mm,D_mm,d_mm,Ast_req,Ast_prov,"
    "flex_ok,shear_ok,sv_max_mm,Ld_mm,anch_near_ok,anch_far_ok,"
    "ld_ratio,ld_perm,sd_ok,torsion_review,void_warning,ok_all"
)


def _chk(val, skipped_list=None, field_name=""):
    """Return 'PASS'/'FAIL'/'SKIP' for a boolean or None check value."""
    if val is None:
        return "SKIP"
    if skipped_list and field_name in skipped_list:
        return "SKIP"
    return "PASS" if val else "FAIL"


def write_strap_html(strap_results: list, path) -> "Path":
    """Write STRAP_BEAM_DESIGN.html via a staged .tmp file.

    Parameters
    ----------
    strap_results : list of dicts from strap_check()
    path          : pathlib.Path for the final output file

    Returns
    -------
    pathlib.Path of the written file.
    """
    from pathlib import Path as _Path
    path = _Path(path)
    tmp = path.with_suffix(".html.tmp")

    # --- failure banner -------------------------------------------------------
    from html import escape
    failing = [escape(s.get("name", "?")) for s in strap_results
               if not s.get("ok_all", True) and not s.get("check_error")]
    incomplete = [f"{escape(s['name'])}: {escape(s['check_error'])}"
                  for s in strap_results if s.get("check_error")]
    banner = ""
    if failing:
        banner = (
            f'<div style="background:#ffdddd;border:2px solid #cc0000;padding:8px 12px;'
            f'border-radius:4px;margin-bottom:12px;font-weight:bold;color:#cc0000">'
            f'{len(failing)} strap(s) have failing checks: '
            f'{", ".join(failing)}</div>'
        )

    if incomplete:
        banner += '<p><b>Incomplete verification</b></p><ul>' + ''.join(
            f'<li>{note}</li>' for note in incomplete
        ) + '</ul>'

    diag = [escape(s.get("name", "?")) for s in strap_results if s.get("diag_review")]
    if diag:
        banner += (
            '<div style="background:#fff4dd;border:2px solid #996600;padding:8px 12px;'
            'border-radius:4px;margin-bottom:12px;color:#996600">'
            f'{len(diag)} strap(s) are DIAGONAL grid links (FG4–FG7 → FG2): the '
            'designed axial span is not the real column-to-column length '
            '(5.57–8.97 m centre-to-centre). Redesign as an aligned tie, a '
            'combined footing or a two-span strap before construction issue: '
            f'{", ".join(diag)}</div>'
        )

    # --- table rows -----------------------------------------------------------
    rows = []
    for s in strap_results:
        sk = s.get("checks_skipped", [])
        # Map check fields to display classes
        def _cls(tag):
            t = tag.upper()
            if t == "PASS":   return "ok"
            if t == "FAIL":   return "fail"
            return ""  # SKIP

        def _cell(v):
            tag = _chk(v)
            return f'<td class="{_cls(tag)}">{tag}</td>'

        def _bool_cell(v):
            if v is None:
                return '<td class="">SKIP</td>'
            return f'<td class="{"ok" if v else "fail"}">{"PASS" if v else "FAIL"}</td>'

        # Anchorage: separate near/far
        anch_near = _chk(s.get("anch_near_ok"))
        anch_far  = _chk(s.get("anch_far_ok"))
        anch_near_cls = _cls(anch_near)
        anch_far_cls  = _cls(anch_far)

        # Torsion is a flag, not pass/fail — show as a notice
        tor = s.get("torsion_review", False)
        tor_cell = (
            '<td style="color:#996600;font-weight:bold">REVIEW</td>'
            if tor else
            '<td class="ok">—</td>'
        )

        ok_all = s.get("ok_all", False)
        ok_cell = (
            '<td class="ok" style="font-weight:bold">PASS</td>'
            if ok_all else
            ('<td style="font-weight:bold">REVIEW</td>' if s.get("check_error") else
             '<td class="fail" style="font-weight:bold">FAIL</td>')
        )

        # Hook note tooltip (truncated)
        hook_note = s.get("anch_hook_note") or ""
        hook_title = f' title="{escape(hook_note, quote=True)}"' if hook_note else ""

        def _fmt(v, fmt=".1f"):
            if v is None:
                return "—"
            try:
                return format(float(v), fmt)
            except (TypeError, ValueError):
                return str(v)

        rows.append(
            f"<tr>"
            f"<td>{escape(s.get('name','—'))}</td>"
            f"<td>{s.get('axis','—')}</td>"
            f"<td>{_fmt(s.get('e_mm'), '.0f')}</td>"
            f"<td>{_fmt(s.get('Mu'), '.1f')}</td>"
            f"<td>{_fmt(s.get('Vu'), '.1f')}</td>"
            f"<td>{_fmt(s.get('bw', s.get('b_mm')), '.0f') if s.get('b_mm') else _fmt((s.get('bw') or 0)*1000, '.0f')}</td>"
            f"<td>{_fmt((s.get('D') or 0)*1000, '.0f')}</td>"
            f"<td>{_fmt((s.get('d') or 0)*1000, '.0f')}</td>"
            f"<td>{_fmt(s.get('Ast_req_mm2') or s.get('Ast'), '.0f')}</td>"
            f"<td>{_fmt(s.get('aprov'), '.0f')}</td>"
            f"<td>{_fmt(s.get('nt'), '.0f')}</td>"
            f"<td>{_fmt(s.get('sv'), '.0f')}</td>"
            f"{_cell(s.get('flex_ok'))}"
            f"{_cell(s.get('shear_ok'))}"
            f"<td>{_fmt(s.get('Ld_mm'), '.0f')}</td>"
            f'<td class="{anch_near_cls}"{hook_title}>{anch_near}</td>'
            f'<td class="{anch_far_cls}"{hook_title}>{anch_far}</td>'
            f"<td>{_fmt(s.get('ld_ratio'), '.2f')}</td>"
            f"<td>{_fmt(s.get('ld_perm'), '.2f')}</td>"
            f"{_cell(s.get('sd_ok'))}"
            f"{tor_cell}"
            f"{ok_cell}"
            f"</tr>"
        )

    rows_html = "\n".join(rows)

    html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>Strap / Grade Beam Schedule \u2014 RAJAT VILLA (ULS Checks)</title>
<style>
{CSS}
.ok  {{color:#006600;font-weight:bold}}
.fail{{color:#cc0000;font-weight:bold}}
</style>
</head><body>
<h1>Strap / Grade Beam Schedule \u2014 RAJAT VILLA (IS\u00a0456 ULS Verification)</h1>
{banner}
<table>
<tr>
  <th>Strap</th><th>Axis</th><th>e&nbsp;(mm)</th>
  <th>M\u1d64&nbsp;(kN\u00b7m)</th><th>V\u1d64&nbsp;(kN)</th>
  <th>b (mm)</th><th>D&nbsp;(mm)</th><th>d&nbsp;(mm)</th>
  <th>A\u209b\u209c req&nbsp;(mm\u00b2)</th><th>A\u209b\u209c prov&nbsp;(mm\u00b2)</th>
  <th>Main bars (T20)</th><th>T8 spacing (mm)</th><th>Flexure</th><th>Shear</th>
  <th>L\u1d05&nbsp;(mm)</th><th>Anch&nbsp;Near</th><th>Anch&nbsp;Far</th>
  <th>l/d act</th><th>l/d perm</th><th>Span-Depth</th>
  <th>Torsion</th><th>ok_all</th>
</tr>
{rows_html}
</table>
<p class="note" style="margin-top:14px;border-top:1px solid #ccc;padding-top:6px">
  <b>&#9888; Void note:</b> {_VOID_NOTE}
</p>
<p class="note">Torsion REVIEW = span &gt; {STRAP_SPAN_MAX}\u00a0m; IS\u00a0456 Cl\u00a041 combined flexure-torsion
check required before construction issue. Anchorage note shown as tooltip on cells where
straight anchorage is insufficient; re-evaluated with 90\u00b0 hook (IS\u00a0456 Cl\u00a026.2.2).</p>
<p class="note">NOT a construction document \u2014 qualified engineer sign-off required.</p>
</body></html>"""

    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(path)
    return path


def write_strap_csv(strap_results: list, path) -> "Path":
    """Write STRAP_BEAM_DESIGN.csv via a staged .tmp file.

    Parameters
    ----------
    strap_results : list of dicts from strap_check()
    path          : pathlib.Path for the final output file

    Returns
    -------
    pathlib.Path of the written file.
    """
    from pathlib import Path as _Path
    import io as _io

    path = _Path(path)
    tmp = path.with_suffix(".csv.tmp")

    buf = _io.StringIO()
    # Comment row — required by spec (Requirement 6.1)
    buf.write("# 100mm void required below strap soffit \u2014 must NOT bear on soil\n")
    # Header row — exactly the 22 columns specified in design.md Data Models
    buf.write(_STRAP_CSV_HEADER + "\n")

    for s in strap_results:
        def _v(key):
            val = s.get(key)
            return "" if val is None else val

        def _fv(key, fmt=".1f"):
            val = s.get(key)
            if val is None:
                return ""
            try:
                return format(float(val), fmt)
            except (TypeError, ValueError):
                return str(val)

        def _bool(key):
            v = s.get(key)
            return "" if v is None else str(v)

        bw = s.get("bw")
        b_mm = s.get("b_mm") or (bw * 1000 if bw is not None else None)
        D = s.get("D")
        d = s.get("d")
        D_mm = D * 1000 if D is not None else None
        d_mm = d * 1000 if d is not None else None
        ast_req = s.get("Ast_req_mm2") if s.get("Ast_req_mm2") is not None else s.get("Ast")

        row = [
            _v("name"),
            _v("axis"),
            _fv("e_mm", ".0f"),
            _fv("Mu",   ".3f"),
            _fv("Vu",   ".3f"),
            f"{float(b_mm):.0f}" if b_mm is not None else "",
            f"{float(D_mm):.0f}" if D_mm is not None else "",
            f"{float(d_mm):.0f}" if d_mm is not None else "",
            f"{float(ast_req):.1f}" if ast_req is not None else "",
            _fv("aprov", ".1f"),
            _bool("flex_ok"),
            _bool("shear_ok"),
            _fv("sv_max_mm", ".1f"),
            _fv("Ld_mm",     ".1f"),
            _bool("anch_near_ok"),
            _bool("anch_far_ok"),
            _fv("ld_ratio", ".3f"),
            _fv("ld_perm",  ".3f"),
            _bool("sd_ok"),
            _bool("torsion_review"),
            _bool("void_warning"),
            _bool("ok_all"),
        ]
        buf.write(",".join(str(c) for c in row) + "\n")

    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(buf.getvalue(), encoding="utf-8")
    tmp.replace(path)
    return path


# ================= main ======================================================

def checked_strap_rows(pads):
    """Check each scheduled strap once both connection depths are available."""
    by_name = {pad["name"]: pad for pad in pads}
    rows = []
    for pad in pads:
        for strap in pad.get("straps", []):
            target = strap["target"]
            row = {**strap, "source": pad["name"], "name": f"{pad['name']} → {target}",
                   "axis": strap["dir"], "e_mm": strap["e"] * 1000,
                   "diag_review": bool(strap.get("diag")),
                   "span_nodes_m": strap.get("span_nodes_m")}
            try:
                near = pad.get("D")
                far = by_name.get(target, {}).get("D")
                if not near or not far:
                    raise ValueError("Verify both pad depths before checking anchorage.")
                checked = strap_check(row, near, far)
                if checked["checks_skipped"]:
                    missing = ", ".join(checked["checks_skipped"])
                    checked.update(ok_all=False, check_error=f"Checks skipped: {missing}")
                rows.append(checked)
            except (TypeError, ValueError, ArithmeticError) as exc:
                rows.append({**row, "ok_all": False, "check_error": str(exc)})
    return rows


def _generate_reports():
    os.makedirs(OUT_DIR, exist_ok=True)
    res = []
    for name, l, b, P1, WMx, WMy, pos in FOOTINGS:
        r = design_pad(name, l, b, P1, WMx, WMy, pos, STRAPS.get(name, []))
        res.append(r)
        if r.get('infeasible'):
            print('INFEASIBLE', name)
        else:
            smax = max((s['D'] for s in r['straps']), default=0.0)
            print(f"wrote {name}: {r['L']*1000:.0f}x{r['B']*1000:.0f}x{r['D']*1000:.0f} "
                  f"{r['arrangement']} q={r['qmax_svc']:.0f} frac={r['bp']['fraction']:.2f} "
                  f"strapMaxD={smax*1000:.0f} ok={r['ok_all']}")

    # FG2 (interior concentric flat pad) for completeness
    n2, l2, b2, P1_2, WMx2, WMy2, mode2 = FG2
    r2 = design_pad(n2, l2, b2, P1_2, WMx2, WMy2, mode2, [])
    res.append(r2)
    if not r2.get('infeasible'):
        print(f"wrote {n2}: {r2['L']*1000:.0f}x{r2['B']*1000:.0f}x{r2['D']*1000:.0f} {r2['pos']} q={r2['qmax_svc']:.0f}")

    # Resolve both pad depths after all pads have been sized.
    strap_results = checked_strap_rows(res)
    write_strap_html(strap_results, Path(OUT_DIR) / "STRAP_BEAM_DESIGN.html")
    write_strap_csv(strap_results, Path(OUT_DIR) / "STRAP_BEAM_DESIGN.csv")

    for f in TOPOLOGY_FINDINGS:
        print(f"TOPOLOGY REVIEW {f['strap']}: axis {f['axis']}, table span "
              f"{f['span_table_m']} m vs node distance {f['span_nodes_m']} m — "
              f"{f['note']}")

    # Strap junction (CODE-JUNCTION 0027): consume the strap-candidate flag on
    # a plain setback-pad result per boundary footing and write the strap
    # comparison schedule; rejected straps become evidence rows, not errors.
    #
    # Bug fix 2026-12-22: previously this called _ef.design(P1, Mx=0, My=0)
    # which produced a *concentric* pad — needs_strap() always returned False
    # and the schedule was always "0 designed". Pass the actual moments so the
    # plain pad eccentricity triggers strap candidacy correctly.
    strap_rows = []
    try:
        from struds.components import eccentric_footing as _ef
    except ImportError:
        _ef = None
    for r in res:
        if _ef is None or r.get('infeasible') or r['pos'] == 'center':
            continue
        try:
            plain = _ef.design(
                r['P1'], r['WMx'], r['WMy'],
                r['l'] * 1000.0, r['b'] * 1000.0,
                net_sbc_kpa=SBC, df_mm=DF * 1000.0,
                position=r['pos'],
                outer_overhang_mm=OUTER * 1000.0)
        except Exception:
            continue
        span = r['straps'][0]['span'] if r['straps'] else None
        gap = None if span is None else max(
            900, int(span * 1000 - max(r['L'], r['B']) * 1000))
        row = strap_row(r['name'], plain, gap)
        if row is not None:
            strap_rows.append(row)
    ok_straps = write_strap_summary(strap_rows,
                                    Path(OUT_DIR) / "strap_summary.csv")
    print(f"straps: {ok_straps} designed, {len(strap_rows) - ok_straps} rejected")

    # Only genuine check failures downgrade the pad; torsion_review and
    # void_warning are advisory notices (Req 5.2 / 6.1) already surfaced in
    # the strap schedule — they must not veto ok_all.
    strap_review = {row["source"] for row in strap_results
                    if not row["ok_all"] or row.get("over")}
    for record in res:
        if record["name"] in strap_review:
            record["ok_all"] = False
        (Path(OUT_DIR) / f"{record['name']}.html").write_text(rep(record), encoding="utf-8")

    # ---- master summary --------------------------------------------------------
    def prow(r):
        if r.get('infeasible'):
            return f"<tr><td>{r['name']}</td><td colspan=7>INFEASIBLE</td></tr>"
        st = 'OK' if r['ok_all'] else 'REVIEW'
        smax = max((s['D'] for s in r['straps']), default=0.0)
        strap = ', '.join(f"{s['target']}({s['dir']})" for s in r['straps']) or '—'
        return (f"<tr><td><a href='{r['name']}.html'>{r['name']}</a></td><td>{mode_text(r['pos'])}</td>"
                f"<td>{arr_text(r['arrangement'], r['pos'])}</td>"
                f"<td>{r['L']*1000:.0f}×{r['B']*1000:.0f}×{r['D']*1000:.0f}</td><td>{r['qmax_svc']:.1f}</td>"
                f"<td>T12–{r['nx']}@{r['spx']:.0f} / T12–{r['ny']}@{r['spy']:.0f}</td>"
                f"<td>{strap}{(' (' + str(int(smax*1000)) + ' mm)') if smax else ''}</td>"
                f"<td style='color:{'#070' if r['ok_all'] else '#b00'};font-weight:bold'>{st}</td></tr>")

    # Task 4.2 (strap-beam-uls spec): collect strap rows that raised exceptions
    # during strap_check() — these are the "failed_ids" referenced in the spec.
    # checked_strap_rows() stores them as rows with ok_all=False and check_error set.
    failed_ids = [row for row in strap_results if row.get("check_error")]

    _failed_block = ""
    if failed_ids:
        from html import escape as _esc
        items = "".join(
            f'<li><b>{_esc(row.get("name", "?"))}</b>: {_esc(row["check_error"])}</li>'
            for row in failed_ids
        )
        _failed_block = (
            f'<div style="background:#ffdddd;border:2px solid #cc0000;padding:8px 12px;'
            f'margin:8px 0;border-radius:4px">'
            f'<b style="color:#cc0000">Strap verification incomplete — '
            f'{len(failed_ids)} strap(s) could not be fully checked:</b>'
            f'<ul style="margin:4px 0 0 0">{items}</ul>'
            f'Review STRAP_BEAM_DESIGN.html for per-check detail.</div>'
        )

    summ = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>Eccentric Footing Summary — RAJAT VILLA</title>
    <style>{CSS}</style></head><body>
    <h1>RAJAT VILLA — Eccentric Footing Design Summary (IS 456:2000, fieldReady methodology)</h1>
    <p>SBC {SBC:.0f} kN/m² <b>{'net' if SBC_NET else 'gross'}</b> → gross = {SBC_GROSS:.1f} kN/m² |
    M25/Fe415 | T12 footing bars | Df = {DF*1000:.0f} mm | Date: 09/12/2026</p>
    <p>Boundary projection = {OUTER*1000:.0f} mm (column face on property line). Two arrangements:
    <b>single eccentric pad</b> (partial contact allowed, contact ≥ 2/3 per IS 1904:2021 Cl 15) or
    <b>strap / grade beam</b> (strap carries the out-of-balance moment, pad bears uniformly).
    Self weight = RC pad + PCC blinding ({PCC_EXT*1000:.0f} mm wider all round) + backfill above pad.</p>
    <p>FG1,FG3 = corner | FG2,FG9 = interior (concentric flat pad; FG9 zero-eccentricity) | FG4,FG5,FG6,FG7,FG8,FG10 = edge X boundary.</p>
    {''.join(f'<p style="color:#996600;font-weight:bold">TOPOLOGY REVIEW — strap {f["strap"]}: '
             f'axis {f["axis"]}, designed span {f["span_table_m"]} m but the columns are '
             f'{f["span_nodes_m"]} m apart centre-to-centre. {f["note"]}</p>'
             for f in TOPOLOGY_FINDINGS)}
    {_failed_block}
    <p class="note">FG2 is concentric (interior), so its pad projects ~1300 mm past the front grid
    line — valid provided the front plot line is at least 1300 mm beyond the grid line (the plot is
    2820 mm longer than the grid). Confirm the front set-back before construction.</p>
    <p class="note">Code: IS 456:2000 Cl 22, 26.2, 26.5, 31.6, 34.1–34.3, 40, Table 19, Annex G;
    IS 1904:2021 Cl 15 and 18. NOT a construction document — qualified engineer sign-off required.</p>
    <table><tr><th>Footing</th><th>Position</th><th>Arrangement</th><th>Pad L×B×D (mm)</th><th>q_max (kN/m²)</th>
    <th>Bars inward / across</th><th>Strap → target (depth mm)</th><th>Status</th></tr>
    {''.join(prow(r) for r in res)}</table>
    <p class="note">Self weight = RC pad + PCC + backfill above pad. Min steel 0.12% gross (IS 456 Cl 34.5.1).
    Punching perimeter: 3-sided for edge columns (Cl 31.6.2), 2-sided for corner columns.
    τc,allow = ks·0.25·√fck for M25 concrete. Bearing checked against gross SBC = {SBC_GROSS:.1f} kN/m².</p>
    </body></html>"""
    open(os.path.join(OUT_DIR, 'FOOTING_DESIGN_SUMMARY.html'), 'w', encoding='utf-8').write(summ)

    with open(os.path.join(OUT_DIR, 'edge_corner_summary.csv'), 'w', encoding='utf-8') as f:
        f.write('Footing,Position,Arrangement,LxBxD_mm,q_service_kNm2,ContactFrac,Inward,Across,Strap_to,Strap_D_mm,Status\n')
        for r in res:
            if r.get('infeasible'):
                f.write(f"{r['name']},INFEASIBLE\n"); continue
            smax = max((s['D'] for s in r['straps']), default=0.0)
            strap = ';'.join(f"{s['target']}:{s['dir']}" for s in r['straps'])
            f.write(f"{r['name']},{r['pos']},{r['arrangement']},{r['L']:.3f}x{r['B']:.3f}x{r['D']:.3f},"
                    f"{r['qmax_svc']:.1f},{r['bp']['fraction']:.2f},"
                    f"T12-{r['nx']}@{r['spx']:.0f},T12-{r['ny']}@{r['spy']:.0f},{strap},{smax*1000:.0f},"
                    f"{'OK' if r['ok_all'] else 'REVIEW'}\n")

    # Supplement native geometry even when the optional DXF writer is absent.
    from eccentric_sheets import geometry, save
    try:
        print("Eccentric review sheets", save(geometry(res), Path(OUT_DIR) / "A4"))
    except (ImportError, ValueError) as exc:
        print("HOLD: A4 eccentric detail set unavailable:", exc)

    # ---- DXF / BBS drafting (footing_drafting.py) -----------------------------
    # Runs only after every design record exists.  ezdxf is optional: on
    # ImportError the HTML/CSV deliverables above are already complete.
    try:
        import footing_drafting
        report = footing_drafting.generate_all(res, Path(OUT_DIR) / "DXF")
        print(f"DXF deliverables: {report.get('dxf_dir', OUT_DIR)} "
              f"({report.get('record_count', len(res))} records)")
    except ImportError:
        print("DXF drafting skipped: ezdxf not installed "
              "(pip install ezdxf to enable FOOT-PAD/FOOT-COL/BBS outputs)")

    print('DONE', len(res))


if __name__ == "__main__":
    reason = ISSUE_HOLD or hold_reason()
    if reason:
        raise SystemExit(reason)
    _generate_reports()
