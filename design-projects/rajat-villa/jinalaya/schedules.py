"""Jinalaya (JINLY) — PRELIMINARY member schedules (IS 456:2000).

Phase E of the app-versatility roadmap.  Given a regular RCC frame *brief*
(see :mod:`building`) derive deterministic, defensible PRELIMINARY member
schedules for beams, columns and slabs, and render them as JSON / CSV /
Markdown.

These are early-stage sizing aids — an envelope from simple analysis, not a
substitute for the full STAAD/STRUDS analysis + detailing.  Every figure is
PRELIMINARY and must be confirmed before it is issued for construction.

Method (IS 456:2000 — singly reinforced, simple-analysis envelopes)
------------------------------------------------------------------
* Concrete M25 (fck = 25 N/mm2), steel Fe415 (fy = 415 N/mm2).
* Balanced depth ratio xu_max/d = 0.479 (Cl 38.1) -> Mu_lim = R*b*d^2 with
  R = 0.36*fck*(xu_max/d)*(1 - 0.42*xu_max/d) ~ 3.445 N/mm2 for M25.
* Required tension steel (Annex G-1.1(b)):
      Ast = (0.5*fck/fy)*(1 - sqrt(1 - 4.6*Mu/(fck*b*d^2)))*b*d
* BEAMS: one row per horizontal member; w_u = 1.5*(DL+LL) kN/m,
  Mu = w_u*span^2/8 kNm, Vu = w_u*span/2 kN, d = D - cover - phi/2.
  Min steel 0.85*b*d/fy (Cl 26.5.1.1); max 0.04*b*D.  Shear strength tau_c
  from IS 456 Table 19 (M25), linearly interpolated in pt = 100*Ast/(b*d).
* COLUMNS: one row per distinct section; axial
  Pu = 1.5*(DL+LL per m2)*trib_area accumulated over the storeys above;
  Asc clamped to [0.008*Ag, 0.04*Ag] (Cl 26.5.3.1).
* SLABS: one row per grid panel, short span Lx, simply supported;
  min steel 0.15% of gross (Cl 26.5.2.1); bars at <= 200 mm c/c.

All output is deterministic (no timestamps) so it can be diffed and locked
down by tests.

CLI
    python design-projects/rajat-villa/jinalaya/schedules.py                      # markdown, TASK-01 defaults
    python design-projects/rajat-villa/jinalaya/schedules.py --out sheets.json --report
    python design-projects/rajat-villa/jinalaya/schedules.py --brief brief.json --report
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import building  # noqa: E402
import loads  # noqa: E402

_TOL = 1e-9

# IS 456 Table 19 (M25) — pt (%) -> tau_c (N/mm2)
XU_MAX_D = 0.479
_TAU_C_TABLE: list[tuple[float, float]] = [
    (0.15, 0.28), (0.25, 0.36), (0.50, 0.48), (0.75, 0.56),
    (1.00, 0.62), (1.25, 0.67), (1.50, 0.72), (1.75, 0.75),
    (2.00, 0.79), (2.50, 0.82), (3.00, 0.82),
]
# IS 456 Table 20 — maximum shear stress tau_c,max (N/mm2)
_TAU_C_MAX: dict[int, float] = {20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}
STIRRUP_DIA_MM = 8.0
STIRRUP_LEGS = 2


# ------------------------------------------------------------------- parameters

def default_schedule_params() -> dict:
    """Canonical TASK-01 schedule parameters (mm / m / kPa / N per mm2)."""
    return {
        "fck": 25.0,
        "fy": 415.0,
        "cover_beam_mm": 25,
        "cover_col_mm": 40,
        "cover_slab_mm": 20,
        "slab_thickness_m": 0.125,
        "bar_beam_mm": 16,
        "bar_col_mm": 16,
        "bar_slab_mm": 10,
        "spacing_max_mm": 200,
        "ll_kpa": 2.0,
        "floor_finish_kpa": 1.5,
        "partition_kpa": 1.0,
    }


# ---------------------------------------------------------------- code helpers

def a_bar(dia_mm: float) -> float:
    """Cross-sectional area of one round bar (mm2)."""
    return math.pi * dia_mm * dia_mm / 4.0


def mu_lim(b_mm: float, d_mm: float, fck: float) -> float:
    """Singly-reinforced balanced moment Mu_lim (kNm) for width *b*, depth *d*."""
    r = 0.36 * fck * XU_MAX_D * (1.0 - 0.42 * XU_MAX_D)
    return r * b_mm * d_mm * d_mm / 1e6


def ast_flexure(mu_kNm: float, b_mm: float, d_mm: float,
                fck: float, fy: float) -> float:
    """Required tension steel (mm2) for a singly-reinforced section (Annex G-1.1(b))."""
    den = fck * b_mm * d_mm * d_mm
    term = max(0.0, 1.0 - 4.6 * mu_kNm * 1e6 / den)
    return (0.5 * fck / fy) * (1.0 - math.sqrt(term)) * b_mm * d_mm


def tau_c(pt_pct: float) -> float:
    """Concrete shear strength tau_c (N/mm2) from IS 456 Table 19 (M25)."""
    tbl = _TAU_C_TABLE
    if pt_pct <= tbl[0][0]:
        return tbl[0][1]
    if pt_pct >= tbl[-1][0]:
        return tbl[-1][1]
    for (x0, y0), (x1, y1) in zip(tbl, tbl[1:]):
        if x0 <= pt_pct <= x1:
            return y0 + (y1 - y0) * (pt_pct - x0) / (x1 - x0)
    return tbl[-1][1]


def _bar_count(ast_req: float, dia: float, minimum: int = 2) -> int:
    """Smallest EVEN bar count of *dia* bars giving >= ast_req (>= minimum)."""
    n = int(math.ceil(ast_req / a_bar(dia))) if ast_req > 0 else 0
    if n < minimum:
        n = minimum
    if n % 2:
        n += 1
    return n


def _section(yd_m: float, zd_m: float) -> str:
    """Section tag '<zd*x><yd*>' — width (zd) x depth (yd), in mm."""
    return f"{zd_m * 1000:.0f}x{yd_m * 1000:.0f}"


def _trib_area(x: float, z: float, grid_x: list[float],
               grid_z: list[float]) -> float:
    """Column tributary area (m2) from the bounding mid-grid lines."""
    def axis(grid: list[float], c: float) -> float:
        idx = min(range(len(grid)), key=lambda i: abs(grid[i] - c))
        left = grid[idx] - grid[idx - 1] if idx > 0 else 0.0
        right = grid[idx + 1] - grid[idx] if idx < len(grid) - 1 else 0.0
        return 0.5 * (left + right)

    return axis(grid_x, x) * axis(grid_z, z)


# --------------------------------------------------------------- beam schedule

def beam_schedule(brief: dict, params: dict | None = None) -> list[dict]:
    """PRELIMINARY beam bending + shear schedule (one row per horizontal member)."""
    p: dict = {**default_schedule_params(), **(params or {})}
    fck, fy = float(p["fck"]), float(p["fy"])
    spec = building.build_spec(brief)
    joints: dict[int, dict] = {int(j["id"]): j for j in spec["joints"]}
    res = loads.beam_loads(brief, {
        "floor_ll_kpa": p["ll_kpa"],
        "floor_finish_kpa": p["floor_finish_kpa"],
        "partition_kpa": p["partition_kpa"],
    })
    dl_all, ll_all = res["dl"], res["ll"]

    bar_dia = float(p["bar_beam_mm"])
    rows: list[dict] = []
    idx = 0
    for m in sorted(spec["members"], key=lambda m: int(m["id"])):
        a = joints[int(m["start"])]
        b = joints[int(m["end"])]
        if abs(a["y"] - b["y"]) > _TOL:
            continue  # vertical member -> column
        mid = int(m["id"])

        span = abs(a["x"] - b["x"]) if abs(a["x"] - b["x"]) > _TOL else abs(a["z"] - b["z"])
        dl = float(dl_all.get(mid, 0.0))
        ll = float(ll_all.get(mid, 0.0))

        b_mm = float(m["zd"]) * 1000.0
        depth_mm = float(m["yd"]) * 1000.0
        d_mm = depth_mm - float(p["cover_beam_mm"]) - bar_dia / 2.0

        w_u = 1.5 * (dl + ll)
        mu = w_u * span * span / 8.0
        vu = w_u * span / 2.0

        mu_limit = mu_lim(b_mm, d_mm, fck)
        section_ok = mu <= mu_limit + 1e-6
        ast_flex = ast_flexure(min(mu, mu_limit), b_mm, d_mm, fck, fy)
        ast_min = 0.85 * b_mm * d_mm / fy
        ast_max = 0.04 * b_mm * depth_mm
        ast_req = min(max(ast_flex, ast_min), ast_max)

        n = _bar_count(ast_req, bar_dia)
        ast_prov = n * a_bar(bar_dia)

        pt = 100.0 * ast_prov / (b_mm * d_mm)
        # --- shear: concrete tau_c + 2-legged 8 mm stirrups (IS 456 Cl 40.4) ---
        tau_v = vu * 1000.0 / (b_mm * d_mm)                 # N/mm2
        tau_c_v = tau_c(pt)
        tau_c_max_v = _TAU_C_MAX.get(int(round(fck)), 3.1)
        asv = STIRRUP_LEGS * a_bar(STIRRUP_DIA_MM)
        if tau_v <= tau_c_v + 1e-9:
            sv = min(0.75 * d_mm, 300.0)                    # nominal spacing
            shear_ok = True
        else:
            denom = (tau_v - tau_c_v) * b_mm
            sv_req = (asv * 0.87 * fy / denom) if denom > 0 else 1e9
            sv = math.floor(min(sv_req, 0.75 * d_mm) / 25.0) * 25.0
            shear_ok = (tau_v <= tau_c_max_v + 1e-9) and sv >= 75.0

        idx += 1
        rows.append({
            "mark": f"B{idx}",
            "section": _section(float(m["yd"]), float(m["zd"])),
            "span_m": round(span, 3),
            "Mu_kNm": round(mu, 3),
            "Vu_kN": round(vu, 3),
            "Ast_req_mm2": round(ast_req, 2),
            "Ast_prov_mm2": round(ast_prov, 2),
            "bars": n,
            "d_mm": round(d_mm, 1),
            "section_ok": bool(section_ok),
            "stirrup_sv_mm": round(sv, 0),
            "shear_ok": bool(shear_ok),
        })
    return rows


# ------------------------------------------------------------- column schedule

def column_schedule(brief: dict, params: dict | None = None) -> list[dict]:
    """PRELIMINARY column axial schedule (one row per distinct section)."""
    p: dict = {**default_schedule_params(), **(params or {})}
    fck, fy = float(p["fck"]), float(p["fy"])
    spec = building.build_spec(brief)
    joints: dict[int, dict] = {int(j["id"]): j for j in spec["joints"]}
    grid_x = sorted(float(v) for v in brief["grid_x"])
    grid_z = sorted(float(v) for v in brief["grid_z"])
    storeys = int(brief.get("storeys", 1))

    bar_dia = float(p["bar_col_mm"])
    floor_ll = float(p["ll_kpa"])
    floor_dl = float(p["floor_finish_kpa"]) + float(p["partition_kpa"])
    per_m2 = floor_dl + floor_ll  # service floor load, kN/m2

    # group vertical members by distinct section tag
    groups: dict[str, dict] = {}
    for m in sorted(spec["members"], key=lambda m: int(m["id"])):
        a = joints[int(m["start"])]
        b = joints[int(m["end"])]
        if abs(a["x"] - b["x"]) > _TOL or abs(a["z"] - b["z"]) > _TOL:
            continue  # horizontal member -> beam
        sec = _section(float(m["yd"]), float(m["zd"]))
        g = groups.setdefault(sec, {"yd": float(m["yd"]), "zd": float(m["zd"]),
                                    "trib": 0.0})
        trib = _trib_area(float(a["x"]), float(a["z"]), grid_x, grid_z)
        g["trib"] = max(g["trib"], trib)

    rows: list[dict] = []
    idx = 0
    for sec in sorted(groups):
        g = groups[sec]
        ag = g["yd"] * 1000.0 * g["zd"] * 1000.0
        pu = 1.5 * per_m2 * g["trib"] * storeys  # kN
        asc_bal = (pu * 1000.0 - 0.4 * fck * ag) / (0.67 * fy - 0.4 * fck)
        asc_req = min(max(asc_bal, 0.008 * ag), 0.04 * ag)

        n = _bar_count(asc_req, bar_dia, minimum=4)
        asc_prov = n * a_bar(bar_dia)
        ratio = asc_prov / ag

        idx += 1
        rows.append({
            "mark": f"C{idx}",
            "section": sec,
            "Ag_mm2": round(ag, 1),
            "Pu_kN": round(pu, 3),
            "Asc_req_mm2": round(asc_req, 2),
            "Asc_prov_mm2": round(asc_prov, 2),
            "bars": n,
            "ratio": round(ratio, 6),
            "ok": bool(asc_prov + 1e-9 >= asc_req and ratio <= 0.04 + 1e-9),
        })
    return rows


# ---------------------------------------------------------------- slab schedule

def slab_schedule(brief: dict, params: dict | None = None) -> list[dict]:
    """PRELIMINARY slab schedule (one row per grid panel, simple span)."""
    p: dict = {**default_schedule_params(), **(params or {})}
    fck, fy = float(p["fck"]), float(p["fy"])
    grid_x = sorted(float(v) for v in brief["grid_x"])
    grid_z = sorted(float(v) for v in brief["grid_z"])

    t_mm = float(p["slab_thickness_m"]) * 1000.0
    bar_dia = float(p["bar_slab_mm"])
    slab_self = float(p["slab_thickness_m"]) * 25.0  # kPa
    w_u = 1.5 * (slab_self + float(p["floor_finish_kpa"])
                 + float(p["partition_kpa"]) + float(p["ll_kpa"]))
    d_mm = t_mm - float(p["cover_slab_mm"]) - bar_dia / 2.0

    rows: list[dict] = []
    idx = 0
    for iz in range(len(grid_z) - 1):
        for ix in range(len(grid_x) - 1):
            span_x = grid_x[ix + 1] - grid_x[ix]
            span_z = grid_z[iz + 1] - grid_z[iz]
            lx = min(span_x, span_z)

            mu = w_u * lx * lx / 8.0
            ast_flex = ast_flexure(mu, 1000.0, d_mm, fck, fy)
            ast_min = 0.0015 * 1000.0 * t_mm
            ast_req = max(ast_flex, ast_min)

            need_sp = a_bar(bar_dia) * 1000.0 / ast_req
            spacing = int(math.floor(min(float(p["spacing_max_mm"]), need_sp)))
            if spacing < 1:
                spacing = 1
            ast_prov = a_bar(bar_dia) * 1000.0 / spacing
            ok = ast_prov + 1e-9 >= ast_req and spacing <= int(p["spacing_max_mm"])

            idx += 1
            rows.append({
                "mark": f"S{idx}",
                "thickness_mm": round(t_mm, 1),
                "short_span_m": round(lx, 3),
                "Mu_kNm": round(mu, 3),
                "Ast_req_mm2": round(ast_req, 2),
                "bars": f"Y{bar_dia:.0f}@{spacing}",
                "spacing_mm": spacing,
                "ok": bool(ok),
            })
    return rows


# ------------------------------------------------------------------- rendering

def to_csv(rows: list[dict], path) -> None:
    """Write *rows* to *path* as CSV (keys of the first row are the header)."""
    path = Path(path)
    keys = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if not keys:
            return
        writer.writerow(keys)
        for r in rows:
            writer.writerow([r.get(k) for k in keys])


def _cell(v) -> str:
    if isinstance(v, bool):
        return "OK" if v else "FAIL"
    if isinstance(v, float):
        s = f"{v:.6f}".rstrip("0").rstrip(".")
        return s if s else "0"
    return str(v)


def to_markdown(rows: list[dict], title: str = "") -> str:
    """Render *rows* as a GitHub pipe table, optionally prefixed by *title*."""
    lines: list[str] = []
    if title:
        lines.append(f"# {title}")
        lines.append("")
    if not rows:
        lines.append("_(empty)_")
        return "\n".join(lines) + "\n"

    keys = list(rows[0].keys())
    lines.append("| " + " | ".join(keys) + " |")
    lines.append("| " + " | ".join("---" for _ in keys) + " |")
    for r in rows:
        lines.append("| " + " | ".join(_cell(r.get(k)) for k in keys) + " |")
    return "\n".join(lines) + "\n"


def _report_markdown(beams: list[dict], columns: list[dict],
                     slabs: list[dict]) -> str:
    parts = [
        to_markdown(beams, "Beam schedule (preliminary)"),
        "",
        to_markdown(columns, "Column schedule (preliminary)"),
        "",
        to_markdown(slabs, "Slab schedule (preliminary)"),
    ]
    return "\n".join(parts)


# -------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", type=Path, help="brief JSON file (default: built-in)")
    ap.add_argument("--out", type=Path, help="write the schedules JSON here")
    ap.add_argument("--report", action="store_true",
                    help="print the markdown schedule set")
    args = ap.parse_args(argv)

    brief = (json.loads(args.brief.read_text(encoding="utf-8"))
             if args.brief else building.default_brief())

    beams = beam_schedule(brief)
    columns = column_schedule(brief)
    slabs = slab_schedule(brief)

    if args.out:
        args.out.write_text(
            json.dumps({"beam": beams, "column": columns, "slab": slabs},
                       indent=2),
            encoding="utf-8")

    if args.report or not args.out:
        sys.stdout.write(_report_markdown(beams, columns, slabs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
