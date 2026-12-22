"""IR -> Model. Where design becomes something a draughtsman can read."""
from __future__ import annotations

from struds.design import layout, moment, rebar
from struds.design import marks as mk
from struds.draw import (
    detail_junction,
    sect_beam,
    sect_column,
    sect_footing,
    sect_slab,
)
from struds.draw.dispatch import Model, Row
from struds.ir import Beam, Column, Footing, Slab
from struds.sched import weight

COVER = {"M20": 30, "M25": 30, "M30": 40, "M35": 40, "M40": 45}


class AdapterError(Exception):
    pass


class _Spec(tuple):
    """(bar_mark, dia, spacing) that prints as 'B-01 T16@150' in schedules."""

    def __str__(self) -> str:
        return f"{self[0]} T{self[1]}@{self[2]}"


def _cover(grade: str) -> int:
    return COVER[grade]


def _ast(mu: float, b: int, d: int, grade: str, fallback: float) -> float:
    """Required steel, or the minimum when the section is overstressed.

    Overstressed elements still get drawn (minimum reinforcement) — the
    IS456 rules pass reports the failure; the issue gate blocks the binder.
    """
    try:
        return moment.ast_required(mu, b, d, grade)
    except ValueError:
        return fallback


def _bars(ast_req: float, b: int, d: int, min_bars: int = 4) -> rebar.Bars:
    try:
        return rebar.column_bars(ast_req, b, d, min_bars=min_bars)
    except rebar.NoRebar:
        return rebar.column_bars(0.0, b, d, min_bars=min_bars)


def _mesh(ast_req: float, thick: int, **kw) -> rebar.Mesh:
    try:
        return rebar.mesh(ast_req, thick, **kw)
    except rebar.NoRebar:
        return rebar.mesh(0.0, thick, **kw)


def _bbs_row(m: mk.BarMark, element: str) -> dict:
    return {"mark": m.id, "dia": m.dia, "shape": m.shape, "len": f"{m.length:.0f}",
            "count": m.count, "element": element,
            "kg": f"{rebar.AREA and 0.006165 * m.dia ** 2 * m.length * m.count / 1000:.2f}"}


def build(nodes: list, project: str, rev: str, approver: str,
          ledger: mk.Ledger, sheet_w: float = 841.0, sheet_h: float = 594.0) -> Model:
    cols = [n for n in nodes if isinstance(n, Column)]
    beams = [n for n in nodes if isinstance(n, Beam)]
    slabs = [n for n in nodes if isinstance(n, Slab)]
    foots = [n for n in nodes if isinstance(n, Footing)]

    letters, numbers = [], []
    for n in cols:
        letters.append(n.grid[0])
        numbers.append(int(n.grid[1:]))
    for b in beams:
        for ref in (b.grid_from, b.grid_to):
            if ref and ref[0].isalpha() and ref[1:].isdigit():
                letters.append(ref[0])
                numbers.append(int(ref[1:]))
    if not letters:
        raise AdapterError("no columns — cannot lay out a grid")
    frame = layout.frame_for(letters, numbers, sheet_w, sheet_h)

    beam_pts = {b.mark: (b.grid_from, b.grid_to) for b in beams}
    col_pt = {c.mark: c.grid for c in cols}
    foot_pt = {f.mark: next((c.grid for c in cols if c.mark == f.under), "") for f in foots}
    all_nums = sorted({int(r[1:]) for r in
                       [c.grid for c in cols] + [x for b in beams for x in (b.grid_from, b.grid_to)]
                       if r[1:].isdigit()})
    all_lets = sorted({r[0] for r in
                       [c.grid for c in cols] + [x for b in beams for x in (b.grid_from, b.grid_to)]
                       if r and r[0].isalpha()})

    def _corners(supports: list[str]) -> list[str]:
        refs: list[str] = []
        for s in supports:
            if s in beam_pts:
                refs += [r for r in beam_pts[s] if r]
            elif s in col_pt:
                refs.append(col_pt[s])
            elif s in foot_pt and foot_pt[s]:
                refs.append(foot_pt[s])
        refs = list(dict.fromkeys(refs))
        lets = sorted({r[0] for r in refs if r and r[0].isalpha()})
        nums = sorted({int(r[1:]) for r in refs if r[1:].isdigit()})
        for pool, cur in ((all_lets, lets), (all_nums, nums)):
            if len(cur) == 1 and len(pool) > 1:
                cur.append(min((v for v in pool if v != cur[0]),
                               key=lambda v: abs(v - cur[0]) if isinstance(v, int) else 0))
                cur.sort()
        if len(lets) < 2 or len(nums) < 2:
            return []
        l0, l1, n0, n1 = lets[0], lets[-1], nums[0], nums[-1]
        return [f"{l0}{n0}", f"{l1}{n0}", f"{l1}{n1}", f"{l0}{n1}"]

    m_cols: list[dict] = []
    m_beams: list[dict] = []
    m_slabs: list[dict] = []
    m_foots: list[dict] = []
    bbs: list[dict] = []

    for c in cols:
        d_eff = c.d - _cover(c.grade) - 8
        mu = moment.mu_udl(1.5 * 40, c.level_to - c.level_from)
        ast_req = _ast(mu, c.b, d_eff, c.grade, 0.0) / 10
        bars = _bars(ast_req, c.b, c.d)
        tie_d, tie_sp = rebar.stirrup(c.d, bars.dia)
        perim = 2 * (c.b + c.d) - 8 * _cover(c.grade)
        tie_n = rebar.perimeter_count(perim, tie_d, tie_sp)

        main_m = ledger.allocate(c.mark, "COLUMN", "main", bars.dia, "straight",
                                 c.level_to - c.level_from + 40 * bars.dia, bars.count, rev)
        tie_m = ledger.allocate(c.mark, "COLUMN", "tie", tie_d, "tie",
                                perim + 20 * tie_d, tie_n, rev)

        kg_col = (weight.kg(main_m.dia, main_m.length, main_m.count)
                  + weight.kg(tie_m.dia, tie_m.length, tie_m.count))
        m_cols.append(Row({
            "mark": c.mark, "grid": c.grid, "b": c.b, "d": c.d, "group": c.group,
            "main_bars": f"{bars.count}-T{bars.dia}", "ties": f"T{tie_d}@{tie_sp}",
            "bar_marks": [(main_m.id, bars.dia, bars.count), (tie_m.id, tie_d, tie_n)],
            "size": f"{c.b}x{c.d}",
            "levels": f"{c.level_from / 1000:+.3f} to {c.level_to / 1000:+.3f}",
            "grade": c.grade, "main": f"{bars.count}-T{bars.dia}", "splice": "-",
            "cover": _cover(c.grade), "bbs": f"{main_m.id},{tie_m.id}", "kg": f"{kg_col:.1f}",
            "section": sect_column.ColumnSection(
                c.mark, c.b, c.d, _cover(c.grade),
                [(main_m.id, bars.dia, bars.count), (main_m.id, bars.dia, bars.count)],
                (tie_m.id, tie_d, tie_sp)),
        }))
        bbs += [_bbs_row(main_m, c.mark), _bbs_row(tie_m, c.mark)]

    for b in beams:
        d_eff = b.d - _cover(b.grade) - 8
        mu = moment.mu_udl(moment.beam_load(b.b, b.d, b.load_udl), 5000)
        ast_req = _ast(mu, b.b, d_eff, b.grade, 0.0)
        bot = _bars(ast_req, b.b, b.d, min_bars=2)
        top = _bars(ast_req * 0.5, b.b, b.d, min_bars=2)
        s_d, s_sp = rebar.stirrup(b.d, bot.dia)
        stir_n = int(5000 / s_sp) + 1

        bot_m = ledger.allocate(b.mark, "BEAM", "bottom", bot.dia, "straight", 5000, bot.count, rev)
        top_m = ledger.allocate(b.mark, "BEAM", "top", top.dia, "straight", 5000, top.count, rev)
        st_m = ledger.allocate(b.mark, "BEAM", "stirrup", s_d, "stirrup",
                               2 * (b.b + b.d) - 8 * _cover(b.grade) + 20 * s_d, stir_n, rev)

        kg_beam = sum(weight.kg(m.dia, m.length, m.count) for m in (bot_m, top_m, st_m))
        m_beams.append(Row({
            "mark": b.mark, "grid_from": b.grid_from, "grid_to": b.grid_to,
            "b": b.b, "group": b.group,
            "top": _Spec((top_m.id, top.dia, 150)),
            "bottom": _Spec((bot_m.id, bot.dia, 150)),
            "stirrups": f"T{s_d}@{s_sp}", "span": f"{b.grid_from}-{b.grid_to}",
            "size": f"{b.b}x{b.d}", "cover": _cover(b.grade),
            "bbs": f"{bot_m.id},{top_m.id},{st_m.id}", "kg": f"{kg_beam:.1f}",
            "stirrup_zones": [(0.0, 0.2, st_m.id, s_d, s_sp), (0.8, 1.0, st_m.id, s_d, s_sp)],
            "section": sect_beam.BeamSection(
                b.mark, b.b, b.d, _cover(b.grade),
                (top_m.id, top.dia, top.count), (bot_m.id, bot.dia, bot.count),
                (st_m.id, s_d, s_sp)),
        }))
        bbs += [_bbs_row(bot_m, b.mark), _bbs_row(top_m, b.mark), _bbs_row(st_m, b.mark)]

    for s in slabs:
        w = moment.slab_load(s.thick, s.dl, s.ll)
        mu = moment.mu_udl(w, max(s.span_a, s.span_b))
        ast_req = _ast(mu, 1000, s.thick - _cover(s.grade) - 6, s.grade,
                       0.0012 * 1000 * s.thick)
        m1 = _mesh(ast_req, s.thick)
        m2 = _mesh(ast_req, s.thick)

        x_m = ledger.allocate(s.mark, "SLAB", "bottom_x", m1.dia, "mesh",
                              s.span_a + 40 * m1.dia, int(s.span_b / m1.spacing) + 1, rev)
        y_m = ledger.allocate(s.mark, "SLAB", "bottom_y", m2.dia, "mesh",
                              s.span_b + 40 * m2.dia, int(s.span_a / m2.spacing) + 1, rev)

        corners = _corners(s.support)
        kg_slab = (weight.kg(x_m.dia, x_m.length, x_m.count)
                   + weight.kg(y_m.dia, y_m.length, y_m.count))
        m_slabs.append(Row({
            "mark": s.mark, "thick": s.thick, "group": s.group,
            "corners": corners, "supports": s.support, "lap_axis": "x",
            "panel": "-".join(corners) if corners else s.mark,
            "grade": s.grade, "cover": _cover(s.grade),
            "bx": f"T{m1.dia}@{m1.spacing}", "by": f"T{m2.dia}@{m2.spacing}",
            "tx": "-", "ty": "-", "kg": f"{kg_slab:.1f}",
            "bottom_x": _Spec((x_m.id, m1.dia, m1.spacing)),
            "bottom_y": _Spec((y_m.id, m2.dia, m2.spacing)),
            "top_x": None, "top_y": None,
            "section": sect_slab.SlabSection(
                s.mark, s.thick, _cover(s.grade), max(s.span_a, s.span_b),
                (x_m.id, m1.dia, m1.spacing), None),
        }))
        bbs += [_bbs_row(x_m, s.mark), _bbs_row(y_m, s.mark)]

    for f in foots:
        col = next((c for c in cols if c.mark == f.under), None)
        if col is None:
            raise AdapterError(f"footing {f.mark} under unknown column {f.under}")
        pu = f.sbc * 0.9
        mu = pu * (f.l - col.b) ** 2 / 8
        ast_req = _ast(mu, 1000, f.depth - 60, f.grade, 0.0012 * 1000 * f.depth)
        mm1 = _mesh(ast_req, f.depth, dia_max=20)
        mm2 = _mesh(ast_req, f.depth, dia_max=20)

        mx = ledger.allocate(f.mark, "FOOTING", "mesh_x", mm1.dia, "mesh",
                             f.l + 40 * mm1.dia, int(f.w / mm1.spacing) + 1, rev)
        my = ledger.allocate(f.mark, "FOOTING", "mesh_y", mm2.dia, "mesh",
                             f.w + 40 * mm2.dia, int(f.l / mm2.spacing) + 1, rev)

        kg_foot = weight.kg(mx.dia, mx.length, mx.count) + weight.kg(my.dia, my.length, my.count)
        m_foots.append(Row({
            "mark": f.mark, "grid": col.grid, "l": f.l, "w": f.w, "group": f.group,
            "col_b": col.b, "col_d": col.d, "cover": 50, "under": f.under,
            "size": f"{f.l}x{f.w}", "depth": f.depth, "sbc": f.sbc, "grade": f.grade,
            "mesh": f"T{mm1.dia}@{mm1.spacing} c/c both ways", "kg": f"{kg_foot:.1f}",
            "mesh_x": (mx.id, mm1.dia, mm1.spacing), "mesh_y": (my.id, mm2.dia, mm2.spacing),
            "section": sect_footing.FootingSection(
                f.mark, f.l, f.depth, col.b, 50, (mx.id, mm1.dia, mm1.spacing)),
        }))
        bbs += [_bbs_row(mx, f.mark), _bbs_row(my, f.mark)]

    if cols:
        junction = detail_junction.JunctionDetail(
            cols[0].mark, beams[0].mark if beams else "-", cols[0].b, cols[0].d,
            beams[0].d if beams else 450, _cover(cols[0].grade),
            47 * 16, 16, "CH-1")
    else:
        junction = detail_junction.JunctionDetail(
            "-", beams[0].mark if beams else "-", 230, 450, 450, 30, 750, 16, "-")

    return Model(frame=frame, columns=m_cols, beams=m_beams, slabs=m_slabs,
                 footings=m_foots, bbs=bbs, junction=junction,
                 project=project, rev=rev, approver=approver)