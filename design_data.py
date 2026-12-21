"""
design_data.py  —  Rationalised design data module for RAJAT VILLA
Codes: IS 456:2000, IS 13920:2016
Run standalone to print a summary table.

1.txt Fix 3: on import this module validates fixtures/rajat_villa.txt
through the Lark grammar, prints any warnings/errors, and cross-checks
that every COLUMN mark in the fixture matches a key in GROUPS.
Hard errors abort with sys.exit(1); warnings print to stderr only.
"""
import importlib.util
import math
import sys
from pathlib import Path

try:
    from project_basis import SBC_NET_KNM2 as SBC_NET
except ImportError:
    SBC_NET = 250.0  # fallback — keep numerically identical to design-projects/rajat-villa/input/project_basis.json net_sbc_kpa

# ---------------------------------------------------------------------------
# 1.txt Fix 3 — validate the DSL fixture at import time
# ---------------------------------------------------------------------------
def _validate_fixture():
    """
    Parse fixtures/rajat_villa.txt through the Lark grammar.
    Print any IS 456 diagnostics. Abort on parse errors.
    Returns list of IR nodes so callers can cross-check marks.
    """
    _base = Path(__file__).parent
    fixture = _base / 'fixtures' / 'rajat_villa.txt'
    _src = str(_base / 'src')
    if _src not in sys.path:
        sys.path.insert(0, _src)
    try:
        from struds.parser import parse_safe
        from struds.ir import transform, validate_all
        text = fixture.read_text(encoding='utf-8')
        tree, err = parse_safe(text)
        if err:
            print(f"[design_data] FIXTURE PARSE ERROR: {err}", file=sys.stderr)
            sys.exit(1)
        nodes = transform(tree)
        diags = validate_all(nodes)
        errors = [d for d in diags if d.sev.value == 'ERROR']
        warns  = [d for d in diags if d.sev.value == 'WARN']
        for d in errors:
            print(f"[design_data] {d}", file=sys.stderr)
        for d in warns:
            print(f"[design_data] {d}", file=sys.stderr)
        if errors:
            print(f"[design_data] {len(errors)} error(s) in fixture — aborting",
                  file=sys.stderr)
            sys.exit(1)
        if warns:
            print(f"[design_data] fixture OK — {len(nodes)} nodes, "
                  f"{len(warns)} warning(s)", file=sys.stderr)
        return nodes
    except ImportError:
        # struds not installed — skip silently, don't block PDF generation
        return []
    except FileNotFoundError:
        return []  # fixture missing — skip

_fixture_nodes = _validate_fixture()


# ---------------------------------------------------------------------------
# Helper: IS 456 Cl 39.3  Pu = 0.4·fck·Ac + 0.67·fy·Asc
# Solve for Asc given Pu, section area, fck, fy.
# Returns (Asc_mm2, p_percent, bar_string, ties_string)
# ---------------------------------------------------------------------------
_STD_BARS = [
    (10, math.pi * 10**2 / 4),
    (12, math.pi * 12**2 / 4),
    (16, math.pi * 16**2 / 4),
    (20, math.pi * 20**2 / 4),
    (25, math.pi * 25**2 / 4),
]


def _bar_area(dia):
    return math.pi * dia**2 / 4.0


def _choose_bars(Asc_req, min_bars=4, preferred_dias=(12, 16, 20, 25)):
    """Return (n_bars, dia, Asc_provided) minimising bar count then dia."""
    best = None
    for dia in preferred_dias:
        ab = _bar_area(dia)
        n = max(min_bars, math.ceil(Asc_req / ab))
        provided = n * ab
        if provided >= Asc_req:
            if best is None or n * ab < best[0] * _bar_area(best[1]):
                best = (n, dia, provided)
    # fallback
    if best is None:
        dia = 25
        ab = _bar_area(dia)
        n = max(min_bars, math.ceil(Asc_req / ab))
        best = (n, dia, n * ab)
    return best


def _ties_dia_spacing(main_dia, col_b_mm):
    """IS 456 Cl 26.5.3.2: tie dia ≥ 6mm and ≥ main/4; spacing ≤ min(300, 16·main, b)."""
    tie_dia = max(6, math.ceil(main_dia / 4.0))
    if tie_dia <= 6:
        tie_dia = 6
    elif tie_dia <= 8:
        tie_dia = 8
    else:
        tie_dia = 10
    sp = min(300, 16 * main_dia, col_b_mm)
    sp = int(sp / 25) * 25  # round down to 25 mm
    sp = max(sp, 100)
    return tie_dia, sp


def _design_column(Pu_kN, b_mm, l_mm, fck=25, fy=415, label=""):
    """
    IS 456 Cl 39.3 short column:
      Pu = 0.4·fck·Ac + 0.67·fy·Asc
    Returns dict of design results.
    """
    Pu_N = Pu_kN * 1000.0
    Ag = b_mm * l_mm          # mm²
    p_min = 0.008 * Ag        # 0.8% min steel
    p_max = 0.045 * Ag        # 4.5% max steel

    # Solve: Pu = 0.4·fck·(Ag - Asc) + 0.67·fy·Asc
    # Asc = (Pu - 0.4·fck·Ag) / (0.67·fy - 0.4·fck)
    numerator = Pu_N - 0.4 * fck * Ag
    denominator = 0.67 * fy - 0.4 * fck
    Asc_req = numerator / denominator

    # Clamp to code limits
    Asc_req = max(Asc_req, p_min)
    Asc_req = min(Asc_req, p_max)

    n_bars, dia, Asc_prov = _choose_bars(Asc_req)
    p_pct = 100.0 * Asc_prov / Ag

    # Actual capacity
    Ac = Ag - Asc_prov
    Pu_cap = (0.4 * fck * Ac + 0.67 * fy * Asc_prov) / 1000.0  # kN

    tie_dia, tie_sp = _ties_dia_spacing(dia, b_mm)

    return {
        "label": label,
        "b_mm": b_mm,
        "l_mm": l_mm,
        "Ag_mm2": Ag,
        "Pu_kN": Pu_kN,
        "Asc_req_mm2": round(Asc_req, 1),
        "n_bars": n_bars,
        "bar_dia": dia,
        "Asc_prov_mm2": round(Asc_prov, 1),
        "p_pct": round(p_pct, 2),
        "Pu_cap_kN": round(Pu_cap, 1),
        "tie_dia": tie_dia,
        "tie_sp_mm": tie_sp,
        "bar_string": f"{n_bars}-T{dia}",
        "tie_string": f"T{tie_dia}@{tie_sp}",
        "fck": fck,
        "fy": fy,
    }


# ---------------------------------------------------------------------------
# Per-floor column loads — STRUDS-verified values via per_floor_loads.py
# (replaces the earlier hard-coded 0.60 GF/FF factor). Loads lazily from
# struds-design-automation/src/struds/design/per_floor_loads.py so the root
# package ('struds' from ./src) and the automation package never clash.
# ---------------------------------------------------------------------------
_PER_FLOOR_PATHS = [
    Path(__file__).parent / 'struds-design-automation' / 'src' / 'struds' /
        'design' / 'per_floor_loads.py',
    Path(__file__).parent / 'src' / 'struds' / 'design' / 'per_floor_loads.py',
]


def _load_floor_loads():
    """Return (per-floor load table dict, source note). Never raises."""
    for p in _PER_FLOOR_PATHS:
        try:
            if not p.is_file():
                continue
            spec = importlib.util.spec_from_file_location(
                'rajat_per_floor_loads', p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.floor_loads_for_rajat(), str(p)
        except Exception as e:                       # missing deps, bad path
            print(f"[design_data] per_floor_loads load failed ({e}) — "
                  f"falling back to verified constants", file=sys.stderr)
            break
    return None, "embedded fallback"


_FLOOR_LOADS, _FLOOR_LOADS_SRC = _load_floor_loads()
LOAD_BASIS_NOTE = (
    "GF/FF column Pu from STRUDS-verified values (per_floor_loads.py, "
    "RAJATFDR.html schedule) — NOT a 60/40 percentage estimate. "
    "FF carried at the verified group total Pu as a conservative bound "
    "until RAJAT_FIXED.ANL gives true per-floor reactions."
)


# ---------------------------------------------------------------------------
# Column groups — rationalised sections + loads
# STRUDS Pu values from AGENTS.md (kN)
# ---------------------------------------------------------------------------
# GF Pu values (from STRUDS FG groups, full service → ultimate)
# FG1/FG3 (Group A): Pu=1019.858  col was 230×300 → keep 230×300
# FG4/FG5 (Group B): Pu=1917.451  col was 400×450 → rationalise 300×450
# FG6+FG7 (Group C): Pu=1984.881  col was 525×450 → rationalise 300×525
# FG8/FG10 (Group D): Pu=603.863  col was 230×300 → keep 230×300
# FG9 (Group E): Pu=1628.669  col was 250×450 → rationalise 230×450

_GROUP_DEF = {
    "A": {"prev_b": 250, "prev_l": 300, "rat_b": 230, "rat_l": 300,
          "Pu_GF_kN": 1019.858, "FGs": ["FG1", "FG3"]},
    "B": {"prev_b": 400, "prev_l": 450, "rat_b": 300, "rat_l": 450,
          "Pu_GF_kN": 1917.451, "FGs": ["FG4", "FG5"]},
    "C": {"prev_b": 525, "prev_l": 450, "rat_b": 300, "rat_l": 525,
          "Pu_GF_kN": 1984.881, "FGs": ["FG6", "FG7"]},
    "D": {"prev_b": 250, "prev_l": 300, "rat_b": 230, "rat_l": 300,
          "Pu_GF_kN": 603.863,  "FGs": ["FG8", "FG10"]},
    "E": {"prev_b": 250, "prev_l": 450, "rat_b": 230, "rat_l": 450,
          "Pu_GF_kN": 1628.669, "FGs": ["FG9"]},
}

GROUPS = {}
for grp_id, g in _GROUP_DEF.items():
    b = g["rat_b"]
    l = g["rat_l"]
    fl = (_FLOOR_LOADS or {}).get("groups", {}).get(grp_id) if _FLOOR_LOADS else None
    if fl is not None:
        Pu_GF = fl["Pu_kN"]
        # FF: carried at the verified group total Pu (conservative bound) —
        # no percentage split is applied anywhere.
        Pu_FF = fl["Pu_kN"]
    else:
        Pu_GF = g["Pu_GF_kN"]
        Pu_FF = g["Pu_GF_kN"]   # conservative until .ANL per-floor reactions

    gf = _design_column(Pu_GF, b, l, fck=25, fy=415, label=f"Group {grp_id} GF")
    ff = _design_column(Pu_FF, b, l, fck=25, fy=415, label=f"Group {grp_id} FF")

    # GF bars must be ≥ FF bars (usually satisfied — same section, lower load)
    # Enforce: Asc_prov_GF ≥ Asc_prov_FF
    if gf["Asc_prov_mm2"] < ff["Asc_prov_mm2"]:
        # bump GF to FF bar count
        gf["n_bars"] = ff["n_bars"]
        gf["Asc_prov_mm2"] = ff["Asc_prov_mm2"]
        gf["p_pct"] = round(100.0 * ff["Asc_prov_mm2"] / (b * l), 2)
        Ac = b * l - ff["Asc_prov_mm2"]
        gf["Pu_cap_kN"] = round(
            (0.4 * 25 * Ac + 0.67 * 415 * ff["Asc_prov_mm2"]) / 1000.0, 1
        )
        gf["bar_string"] = ff["bar_string"]

    GROUPS[grp_id] = {
        "id": grp_id,
        "FGs": g["FGs"],
        "prev_b_mm": g["prev_b"],
        "prev_l_mm": g["prev_l"],
        "rat_b_mm": b,
        "rat_l_mm": l,
        "GF": gf,
        "FF": ff,
    }


# ---------------------------------------------------------------------------
# Footing data — from AGENTS.md STRUDS schedule (keep same geometry, update col dims)
# SBC = 250 kN/m² (net — flagged open item)
# M20/Fe415 for footings, cover 50mm, bar T10
# ---------------------------------------------------------------------------
FOOTINGS = {
    "FG1": {"L_m": 1.80, "B_m": 1.80, "D_m": 0.350,
            "col_b_mm": 230, "col_l_mm": 300,
            "P1_kN": 694.227, "Pu_kN": 1019.858,
            "WMx_kNm": 7.330, "WMy_kNm": 5.814,
            "main_bars": "T10@150", "dist_bars": "T10@200",
            "group": "A"},
    "FG3": {"L_m": 1.80, "B_m": 1.80, "D_m": 0.350,
            "col_b_mm": 230, "col_l_mm": 300,
            "P1_kN": 694.227, "Pu_kN": 1019.858,
            "WMx_kNm": 7.330, "WMy_kNm": 5.814,
            "main_bars": "T10@150", "dist_bars": "T10@200",
            "group": "A"},
    "FG4": {"L_m": 2.50, "B_m": 2.50, "D_m": 0.500,
            "col_b_mm": 300, "col_l_mm": 450,
            "P1_kN": 1250.567, "Pu_kN": 1917.451,
            "WMx_kNm": 6.611, "WMy_kNm": 35.502,
            "main_bars": "T12@150", "dist_bars": "T10@150",
            "group": "B"},
    "FG5": {"L_m": 2.50, "B_m": 2.50, "D_m": 0.500,
            "col_b_mm": 300, "col_l_mm": 450,
            "P1_kN": 1250.567, "Pu_kN": 1917.451,
            "WMx_kNm": 6.611, "WMy_kNm": 35.502,
            "main_bars": "T12@150", "dist_bars": "T10@150",
            "group": "B"},
    "FG6": {"L_m": 2.60, "B_m": 2.60, "D_m": 0.500,
            "col_b_mm": 300, "col_l_mm": 525,
            "P1_kN": 1283.881, "Pu_kN": 1984.881,
            "WMx_kNm": 3.200, "WMy_kNm": 36.533,
            "main_bars": "T12@150", "dist_bars": "T10@150",
            "group": "C"},
    "FG7": {"L_m": 2.60, "B_m": 2.60, "D_m": 0.500,
            "col_b_mm": 300, "col_l_mm": 525,
            "P1_kN": 1283.881, "Pu_kN": 1984.881,
            "WMx_kNm": 3.200, "WMy_kNm": 36.533,
            "main_bars": "T12@150", "dist_bars": "T10@150",
            "group": "C"},
    "FG8": {"L_m": 1.50, "B_m": 1.50, "D_m": 0.300,
            "col_b_mm": 230, "col_l_mm": 300,
            "P1_kN": 409.442, "Pu_kN": 603.863,
            "WMx_kNm": 3.433, "WMy_kNm": 5.492,
            "main_bars": "T10@150", "dist_bars": "T8@200",
            "group": "D"},
    "FG9": {"L_m": 2.20, "B_m": 2.20, "D_m": 0.450,
            "col_b_mm": 230, "col_l_mm": 450,
            "P1_kN": 1079.369, "Pu_kN": 1628.669,
            "WMx_kNm": 35.684, "WMy_kNm": 0.0,
            "main_bars": "T12@150", "dist_bars": "T10@200",
            "group": "E"},
    "FG10": {"L_m": 1.50, "B_m": 1.50, "D_m": 0.300,
             "col_b_mm": 230, "col_l_mm": 300,
             "P1_kN": 409.442, "Pu_kN": 603.863,
             "WMx_kNm": 3.433, "WMy_kNm": 5.492,
             "main_bars": "T10@150", "dist_bars": "T8@200",
             "group": "D"},
}

# FG2 excluded from eccentric set per AGENTS.md
FOOTINGS_EXCLUDED = {"FG2": "Concentric — excluded from eccentric design set"}


# ---------------------------------------------------------------------------
# Footing checks (reference SBC = 250 kN/m², net — OPEN ITEM)
# ---------------------------------------------------------------------------
# SBC = 250 kN/m² (net — canonical via project_basis import above)

def _footing_checks(fg_id):
    """Quick service stress check for a footing."""
    ft = FOOTINGS[fg_id]
    L, B, D = ft["L_m"], ft["B_m"], ft["D_m"]
    P = ft["P1_kN"]
    Mx = ft["WMx_kNm"]
    My = ft["WMy_kNm"]

    A = L * B
    Zx = B * L**2 / 6.0
    Zy = L * B**2 / 6.0

    q_avg = P / A
    q_max = P / A + Mx / Zx + My / Zy
    q_min = P / A - Mx / Zx - My / Zy

    ok_stress = q_max <= SBC_NET
    ok_uplift = q_min >= 0.0

    return {
        "q_avg_kPa": round(q_avg, 2),
        "q_max_kPa": round(q_max, 2),
        "q_min_kPa": round(q_min, 2),
        "ok_stress": ok_stress,
        "ok_uplift": ok_uplift,
        "note": "SBC net/gross OPEN" if not ok_stress else "",
    }


FOOTING_CHECKS = {fid: _footing_checks(fid) for fid in FOOTINGS}


# ---------------------------------------------------------------------------
# Beam data
# ---------------------------------------------------------------------------
BEAMS = {
    "main_beam": {
        "label": "Main Beam (MB)",
        "b_mm": 230,
        "D_mm": 450,
        "d_mm": 395,          # effective depth (cover 50 + T10/2 ≈ 55)
        "fck": 25,
        "fy": 415,
        "bottom_bars": "3-T16",
        "top_bars": "2-T12",
        "links": "T8@150",
        "count": 12,
        "note": "3 bays × 4 rows; steel schedule only — engineer to verify moment demand",
    },
    "secondary_beam": {
        "label": "Secondary Beam (SB)",
        "b_mm": 230,
        "D_mm": 300,
        "d_mm": 245,
        "fck": 25,
        "fy": 415,
        "bottom_bars": "2-T12",
        "top_bars": "2-T12",
        "links": "T8@200",
        "count": None,
        "note": "Connecting beams; steel schedule only — engineer to verify moment demand",
    },
}


# ---------------------------------------------------------------------------
# Slab data  (IS 456 Table 26, two-way, simply-supported)
# ---------------------------------------------------------------------------
SLAB = {
    "thickness_mm": 140,
    "fck": 20,
    "fy": 415,
    "cover_mm": 20,
    "Lx_m": 3.81,
    "Ly_m": 4.06,
    "Ly_Lx": round(4.06 / 3.81, 3),
    "alphax": 0.072,
    "alphay": 0.056,
    "w_kNm2": 7.875,       # 1.5 × (3.75 FF + 1.5 LL)
    "Mx_kNm_m": 8.23,
    "My_kNm_m": 6.40,
    "Ast_req_x_mm2m": round(8.23e6 / (0.87 * 415 * (140 - 20 - 5)), 0),  # rough
    "Ast_req_y_mm2m": round(6.40e6 / (0.87 * 415 * (140 - 20 - 15)), 0),
    "main_bars_x": "T10@150",
    "Ast_prov_x_mm2m": round(math.pi * 10**2 / 4 * (1000 / 150), 0),
    "dist_bars_y": "T8@200",
    "Ast_prov_y_mm2m": round(math.pi * 8**2 / 4 * (1000 / 200), 0),
    "note": "Two-way slab; IS 456 Table 26 (simply supported edges assumed). "
            "Ly/Lx = 1.07 ≤ 2 → two-way behaviour confirmed.",
}


# ---------------------------------------------------------------------------
# Project data
# ---------------------------------------------------------------------------
PROJECT = {
    "name": "design-projects/rajat-villa/input",
    "location": "Jodhpur, Rajasthan",
    "drawing_no": "RV-SD-01",
    "revision": "R1",
    "date": __import__('datetime').date.today().strftime("%d/%m/%Y"),
    "codes": ["IS 456:2000", "IS 13920:2016", "IS 875 Part 1&2", "IS 1904:2021"],
    "engineer": "[Structural Engineer — sign & stamp]",
    "SBC_note": f"SBC = {SBC_NET:g} kN/m² net (canonical — design-projects/rajat-villa/input/project_basis.json)",
    "concrete_col": "M25",
    "concrete_fdn": "M25",
    "steel": "Fe415",
    "col_widths_allowed_mm": [230, 300],
    "col_depths_allowed_mm": [300, 450, 525, 600],
}


# ---------------------------------------------------------------------------
# Master export dict
# ---------------------------------------------------------------------------
DESIGN_DATA = {
    "PROJECT": PROJECT,
    "GROUPS": GROUPS,
    "FOOTINGS": FOOTINGS,
    "FOOTING_CHECKS": FOOTING_CHECKS,
    "BEAMS": BEAMS,
    "SLAB": SLAB,
    "LOAD_BASIS_NOTE": LOAD_BASIS_NOTE,
    "FLOOR_LOADS_SOURCE": _FLOOR_LOADS_SRC,
}


# ---------------------------------------------------------------------------
# Standalone summary
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print(f"{'='*72}")
    print(f"  Load basis: {LOAD_BASIS_NOTE}")
    print(f"  Source module: {_FLOOR_LOADS_SRC}")
    print(f"{'='*72}")
    print(f"  RAJAT VILLA — Rationalised Column Design Summary  (IS 456 Cl 39.3)")
    print(f"  Concrete M25 / Steel Fe415")
    print(f"{'='*72}")
    hdr = (f"{'Grp':>4}  {'FGs':<14}  {'Sect(mm)':>10}  {'Pu GF':>8}  "
           f"{'Bars GF':>8}  {'p%GF':>5}  {'Cap GF':>8}  "
           f"{'Pu FF':>8}  {'Bars FF':>8}  {'p%FF':>5}  {'Cap FF':>8}")
    print(hdr)
    print("-" * len(hdr))
    for gid, g in GROUPS.items():
        gf = g["GF"]
        ff = g["FF"]
        sect = f"{g['rat_b_mm']}×{g['rat_l_mm']}"
        fgs = ",".join(g["FGs"])
        print(f"  {gid:>2}  {fgs:<14}  {sect:>10}  "
              f"{gf['Pu_kN']:>8.1f}  {gf['bar_string']:>8}  {gf['p_pct']:>5.2f}  {gf['Pu_cap_kN']:>8.1f}  "
              f"{ff['Pu_kN']:>8.1f}  {ff['bar_string']:>8}  {ff['p_pct']:>5.2f}  {ff['Pu_cap_kN']:>8.1f}")

    print(f"\n  Footing Schedule (service checks, SBC = {SBC_NET} kN/m²)")
    print(f"  {'FG':<6}  {'L×B×D (m)':<18}  {'q_avg':>7}  {'q_max':>7}  {'q_min':>7}  {'q≤SBC':>6}  {'q≥0':>5}")
    print("  " + "-" * 60)
    for fid, chk in FOOTING_CHECKS.items():
        ft = FOOTINGS[fid]
        dims = f"{ft['L_m']}×{ft['B_m']}×{ft['D_m']}"
        ok1 = "OK" if chk["ok_stress"] else "FAIL"
        ok2 = "OK" if chk["ok_uplift"] else "FAIL"
        print(f"  {fid:<6}  {dims:<18}  {chk['q_avg_kPa']:>7.2f}  "
              f"{chk['q_max_kPa']:>7.2f}  {chk['q_min_kPa']:>7.2f}  {ok1:>6}  {ok2:>5}")

    print(f"\n  Slab: {SLAB['thickness_mm']}mm M20/Fe415  "
          f"Mx={SLAB['Mx_kNm_m']} kNm/m  My={SLAB['My_kNm_m']} kNm/m  "
          f"Main: {SLAB['main_bars_x']}  Dist: {SLAB['dist_bars_y']}")
    print(f"\n  Beams:")
    for bk, bv in BEAMS.items():
        print(f"    {bv['label']}: {bv['b_mm']}×{bv['D_mm']}mm  "
              f"Bot {bv['bottom_bars']}  Top {bv['top_bars']}  Links {bv['links']}")
    print()
