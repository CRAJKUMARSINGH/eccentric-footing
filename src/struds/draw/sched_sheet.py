"""Schedule sheets. One renderer per element class, plus BBS."""
from __future__ import annotations

from struds.draw import layers as L
from struds.draw.sheet import Sheet
from struds.draw.table import Col, draw
from struds.sched.weight import kg

COLS_COL = [Col("mark", "MARK", 16), Col("grid", "GRID", 14), Col("size", "SIZE", 22),
            Col("levels", "LEVEL RANGE", 30), Col("grade", "CONC", 16),
            Col("main", "MAIN STEEL", 46),
            Col("ties", "TIES", 32), Col("splice", "SPLICE", 24), Col("cover", "COVER", 16),
            Col("bbs", "BAR MARKS", 30), Col("kg", "KG", 14, "right")]


def columns(sheet: Sheet, rows: list[dict]) -> None:
    sheet.text(50, sheet.h - 40, "COLUMN SCHEDULE", size=6.0)
    sheet.text(50, sheet.h - 50, f"{len(rows)} columns — all dimensions mm", size=2.4, layer=L.DIM)
    footer = {"mark": "TOTAL", "kg": f"{sum(float(r.get('kg', 0)) for r in rows):.1f}"}
    draw(sheet, 40, sheet.h - 62, COLS_COL, rows, footer)


COLS_BEAM = [Col("mark", "MARK", 16), Col("span", "FROM-TO", 30), Col("size", "SIZE", 20),
             Col("top", "TOP STEEL", 44), Col("bottom", "BOTTOM STEEL", 44),
             Col("stirrups", "STIRRUPS", 40), Col("cover", "COVER", 14),
             Col("bbs", "BAR MARKS", 30), Col("kg", "KG", 14, "right")]


def beams(sheet: Sheet, rows: list[dict]) -> None:
    sheet.text(50, sheet.h - 40, "BEAM SCHEDULE", size=6.0)
    sheet.text(50, sheet.h - 50, f"{len(rows)} beams — all dimensions mm", size=2.4, layer=L.DIM)
    footer = {"mark": "TOTAL", "kg": f"{sum(float(r.get('kg', 0)) for r in rows):.1f}"}
    draw(sheet, 40, sheet.h - 62, COLS_BEAM, rows, footer)


COLS_SLAB = [Col("mark", "MARK", 16), Col("panel", "PANEL", 30), Col("thick", "THK", 14),
             Col("grade", "CONC", 14), Col("bx", "BOTTOM X", 40), Col("by", "BOTTOM Y", 40),
             Col("tx", "TOP X", 36), Col("ty", "TOP Y", 36), Col("cover", "COVER", 14),
             Col("kg", "KG", 14, "right")]


def slabs(sheet: Sheet, rows: list[dict]) -> None:
    sheet.text(50, sheet.h - 40, "SLAB SCHEDULE", size=6.0)
    sheet.text(50, sheet.h - 50, f"{len(rows)} panels — all dimensions mm", size=2.4, layer=L.DIM)
    footer = {"mark": "TOTAL", "kg": f"{sum(float(r.get('kg', 0)) for r in rows):.1f}"}
    draw(sheet, 40, sheet.h - 62, COLS_SLAB, rows, footer)


COLS_FOOT = [Col("mark", "MARK", 16), Col("under", "UNDER COL", 22), Col("size", "PLAN", 26),
             Col("depth", "DEPTH", 18), Col("sbc", "SBC", 16), Col("grade", "CONC", 14),
             Col("mesh", "BOTTOM MESH BOTH WAYS", 62), Col("cover", "COVER", 14),
             Col("kg", "KG", 14, "right")]


def footings(sheet: Sheet, rows: list[dict]) -> None:
    sheet.text(50, sheet.h - 40, "FOOTING SCHEDULE", size=6.0)
    sheet.text(50, sheet.h - 50, f"{len(rows)} footings — all dimensions mm, SBC kN/m2",
               size=2.4, layer=L.DIM)
    footer = {"mark": "TOTAL", "kg": f"{sum(float(r.get('kg', 0)) for r in rows):.1f}"}
    draw(sheet, 40, sheet.h - 62, COLS_FOOT, rows, footer)


COLS_BBS = [Col("mark", "BAR MARK", 20), Col("dia", "DIA", 14), Col("shape", "SHAPE", 16),
            Col("len", "CUT LEN", 22), Col("count", "NOS", 14, "right"),
            Col("element", "ELEMENT", 40), Col("kg", "KG", 16, "right")]


def bbs(sheet: Sheet, rows: list[dict]) -> None:
    sheet.text(50, sheet.h - 40, "BAR BENDING SCHEDULE", size=6.0)
    total = sum(kg(int(r["dia"]), float(r["len"]), int(r["count"])) for r in rows)
    sheet.text(50, sheet.h - 50, f"{len(rows)} bar marks — shape codes per SP 34",
               size=2.4, layer=L.DIM)
    footer = {"mark": "TOTAL", "kg": f"{total:.1f}"}
    draw(sheet, 40, sheet.h - 62, COLS_BBS, rows, footer)