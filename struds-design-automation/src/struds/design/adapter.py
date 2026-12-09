"""IR -> Model. Where design becomes something a draughtsman can read."""
from __future__ import annotations

from pathlib import Path

from struds.design import layout, marks as mk, moment, rebar
from struds.draw import detail_junction, plan_beam, plan_column, plan_footing, plan_slab
from struds.draw import sect_beam, sect_column, sect_footing, sect_slab
from struds.draw.dispatch import Model, Row
from struds.ir import Beam, Column, Footing, Slab

COVER = {"M20": 30, "M25": 30, "M30": 40, "M35": 40, "M40": 45}


class AdapterError(Exception):
    pass


def _cover(grade: str) -> int:
    return COVER[grade]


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
        letters.append(n.grid[0]); numbers.append(int(n.grid[1:]))
    for f in foots:
        letters.append(f.under and f.grid[0] if hasattr(f, "grid") else "A")
    if not letters:
        raise AdapterError("no columns — cannot lay out a grid")
    frame = layout.frame_for(letters, numbers, sheet_w, sheet_h)

    m_cols: list[dict] = []
    m_beams: list[dict] = []
    m_slabs: list[dict] = []
    m_foots: list[dict] = []
    bbs: list[dict] = []

    for c in cols:
        d_eff = c.d - _cover(c.grade) - 8
        mu = moment.mu_udl(1.5 * 40, c.level_to - c.level_from)
        ast_req = moment.ast_required(mu, c.b, d_eff, c.grade) / 10
        bars = rebar.column_bars(ast_req, c.b, c.d)
        tie_d, tie_sp = rebar.stirrup(c.d, bars.dia)
        perim = 2 * (c.b + c.d) - 8 * _cover(c.grade)
        tie_n = rebar.perimeter_count(perim, tie_d, tie_sp)

        main_m = ledger.allocate(c.mark, "COLUMN", "main", bars.dia, "straight",
                                 c.level_to - c.level_from + 40 * bars.dia, bars.count, rev)
        tie_m = ledger.allocate(c.mark, "COLUMN", "tie", tie_d, "tie",
                                perim + 20 * tie_d, tie_n, rev)

        m_cols.append(Row({
            "mark": c.mark, "grid": c.grid, "b": c.b, "d": c.d, "group": c.group,
            "main_bars": f"{bars.count}-T{bars.dia}", "ties": f"T{tie_d}@{tie_sp}",
            "bar_marks": [(main_m.id, bars.dia, bars.count), (tie_m.id, tie_d, tie_n)],
            "section": sect_column.ColumnSection(
                c.mark, c.b, c.d, _cover(c.grade),
                [(main_m.id, bars.dia, bars.count), (main_m.id, bars.dia, bars.count)],
                (tie_m.id, tie_d, tie_sp)),
        }))
        bbs += [_bbs_row(main_m, c.mark), _bbs_row(tie_m, c.mark)]

    for b in beams:
        d_eff = b.d - _cover(b.grade) - 8
        mu = moment.mu_udl(moment.beam_load(b.b, b.d, b.load_udl), 5000)
        ast_req = moment.ast_required(mu, b.b, d_eff, b.grade)
        bot = rebar.column_bars(ast_req, b.b, b.d, min_bars=2)
        top = rebar.column_bars(ast_req * 0.5, b.b, b.d, min_bars=2)
        s_d, s_sp = rebar.stirrup(b.d, bot.dia)
        stir_n = int(5000 / s_sp) + 1

        bot_m = ledger.allocate(b.mark, "BEAM", "bottom", bot.dia, "straight", 5000, bot.count, rev)
        top_m = ledger.allocate(b.mark, "BEAM", "top", top.dia, "straight", 5000, top.count, rev)
        st_m = ledger.allocate(b.mark, "BEAM", "stirrup", s_d, "stirrup",
                               2 * (b.b + b.d) - 8 * _cover(b.grade) + 20 * s_d, stir_n, rev)

        m_beams.append(Row({
            "mark": b.mark, "grid_from": b.grid_from, "grid_to": b.grid_to,
            "b": b.b, "group": b.group, "top": (top_m.id, top.dia, 150),
            "bottom": (bot_m.id, bot.dia, 150),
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
        ast_req = moment.ast_required(mu, 1000, s.thick - _cover(s.grade) - 6, s.grade)
        m1 = rebar.mesh(ast_req, s.thick)
        m2 = rebar.mesh(ast_req, s.thick)

        x_m = ledger.allocate(s.mark, "SLAB", "bottom_x", m1.dia, "mesh",
                              s.span_a + 40 * m1.dia, int(s.span_b / m1.spacing) + 1, rev)
        y_m = ledger.allocate(s.mark, "SLAB", "bottom_y", m2.dia, "mesh",
                              s.span_b + 40 * m2.dia, int(s.span_a / m2.spacing) + 1, rev)

        m_slabs.append(Row({
            "mark": s.mark, "thick": s.thick, "group": s.group,
            "corners": [], "supports": s.support,
            "bottom_x": (x_m.id, m1.dia, m1.spacing), "bottom_y": (y_m.id, m2.dia, m2.spacing),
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
        ast_req = moment.ast_required(mu * 1e3, 1000, f.depth - 60, f.grade)
        mm1 = rebar.mesh(ast_req, f.depth, dia_max=20)
        mm2 = rebar.mesh(ast_req, f.depth, dia_max=20)

        mx = ledger.allocate(f.mark, "FOOTING", "mesh_x", mm1.dia, "mesh",
                             f.l + 40 * mm1.dia, int(f.w / mm1.spacing) + 1, rev)
        my = ledger.allocate(f.mark, "FOOTING", "mesh_y", mm2.dia, "mesh",
                             f.w + 40 * mm2.dia, int(f.l / mm2.spacing) + 1, rev)

        m_foots.append(Row({
            "mark": f.mark, "grid": col.grid, "l": f.l, "w": f.w, "group": f.group,
            "col_b": col.b, "col_d": col.d, "cover": 50,
            "mesh_x": (mx.id, mm1.dia, mm1.spacing), "mesh_y": (my.id, mm2.dia, mm2.spacing),
            "section": sect_footing.FootingSection(
                f.mark, f.l, f.depth, col.b, 50, (mx.id, mm1.dia, mm1.spacing)),
        }))
        bbs += [_bbs_row(mx, f.mark), _bbs_row(my, f.mark)]

    junction = detail_junction.JunctionDetail(
        cols[0].mark, beams[0].mark if beams else "-", cols[0].b, cols[0].d,
        beams[0].d if beams else 450, _cover(cols[0].grade),
        47 * 16, 16, "CH-1")

    return Model(frame=frame, columns=m_cols, beams=m_beams, slabs=m_slabs,
                 footings=m_foots, bbs=bbs, junction=junction,
                 project=project, rev=rev, approver=approver)