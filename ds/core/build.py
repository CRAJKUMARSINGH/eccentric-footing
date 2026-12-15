import re
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Protection
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation
from . import theme as T
from . import sketch as SK
from .model import Row, Section, SheetSpec

REF = re.compile(r"@([A-Z]-\d{2,3})")
COL = {"ref": 1, "item": 2, "value": 3, "unit": 4, "how": 5, "limit": 6, "status": 7}
FIRST = 6

def _resolve(expr, refmap):
    if not isinstance(expr, str):
        return expr
    return REF.sub(lambda m: "$C$%d" % refmap[m.group(1)], expr)

def build(spec: SheetSpec, outdir):
    wb = Workbook()
    ws = wb.active
    ws.title = "Design"
    wb.calculation.fullCalcOnLoad = True

    for c, w in zip("ABCDEFG", (9, 48, 15, 11, 46, 13, 11)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = "A6"
    ws.sheet_view.showGridLines = False

    # ---- title block
    ws.merge_cells("A1:G1")
    ws["A1"].value = spec.title
    ws["A1"].font = T.font(size=15, bold=True, color=T.WHITE)
    ws["A1"].fill = T.fill(T.NAVY)
    ws["A1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 26

    ws.merge_cells("A2:G2")
    ws["A2"].value = spec.subtitle
    ws["A2"].font = T.font(size=9, italic=True, color=T.GREY)

    ws.merge_cells("A3:G3")
    ws["A3"].value = spec.headline          # filled after refmap
    ws["A3"].font = T.font(size=11, bold=True, color=T.NAVY)
    ws["A3"].fill = T.fill("F2F2F2")
    ws["A3"].alignment = Alignment(vertical="center")
    ws.row_dimensions[3].height = 22

    hdr = ("Ref", "Item", "Value", "Unit", "How it is worked out", "Limit", "Status")
    for i, h in enumerate(hdr, start=1):
        c = ws.cell(row=5, column=i, value=h)
        c.font = T.font(bold=True, color=T.WHITE)
        c.fill = T.fill(T.NAVY)
        c.alignment = Alignment(horizontal="center")

    # ---- pass 1: layout
    refmap, rowmap, r = {}, {}, FIRST
    for s in spec.sections:
        rowmap[id(s)] = (r, r + len(s.rows))
        r += 1  # section header
        for row in s.rows:
            if row.ref:
                refmap[row.ref] = r
            r += 1
    last = r

    # ---- pass 2: content
    r = FIRST
    for s in spec.sections:
        fillc, textc = T.SECTIONS[s.tone]
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
        h = ws.cell(row=r, column=1, value=s.title)
        h.font = T.font(bold=True, color=textc)
        h.fill = T.fill(fillc)
        r += 1
        for row in s.rows:
            if row.kind == "blank":
                r += 1
                continue
            if row.kind == "note":
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
                c = ws.cell(row=r, column=1, value=row.item)
                c.font = T.font(size=9, italic=True, color=T.GREY)
                c.alignment = Alignment(wrap_text=True, vertical="top")
                ws.row_dimensions[r].height = 28
                r += 1
                continue

            if row.ref:
                ws.cell(row=r, column=COL["ref"], value=row.ref).font = T.font(size=8, color=T.GREY)
            ic = ws.cell(row=r, column=COL["item"], value=row.item)
            ic.alignment = Alignment(wrap_text=True, vertical="center")
            vc = ws.cell(row=r, column=COL["value"])
            uc = ws.cell(row=r, column=COL["unit"], value=row.unit)
            uc.font = T.font(size=9, color=T.GREY)
            hc = ws.cell(row=r, column=COL["how"], value=row.how)
            hc.font = T.font(size=9, italic=True, color=T.GREY)
            hc.alignment = Alignment(wrap_text=True, vertical="center")

            if row.kind == "in":
                ic.font = T.font(bold=True)
                vc.value = row.val
                vc.fill = T.fill(T.INPUT_BG)
                vc.border = T.box(T.INPUT_BOX)
                vc.font = T.font(bold=True, color="7F6000")
                T.unlocked(vc)
                if row.fmt != "General":
                    vc.number_format = row.fmt
            else:
                ic.font = T.font()
                vc.value = _resolve(row.val, refmap)
                vc.number_format = row.fmt
                vc.font = T.font(color=T.INK)

            if row.limit not in (None, ""):
                lc = ws.cell(row=r, column=COL["limit"])
                lc.value = _resolve(row.limit, refmap)
                lc.number_format = "0.000"
                lc.font = T.font(size=9)

            if row.kind == "chk":
                v = "$C$%d" % r
                lim = "$F$%d" % r
                op = "<=" if row.direction == "max" else ">="
                ws.cell(row=r, column=COL["status"]).value = (
                    '=IF(AND(ISNUMBER(%s),ISNUMBER(%s)),IF(%s%s%s,"PASS","FAIL"),"REVIEW")'
                    % (v, lim, v, op, lim))
                ws.cell(row=r, column=COL["status"]).font = T.font(bold=True)
                ws.cell(row=r, column=COL["status"]).alignment = Alignment(horizontal="center")
            r += 1

    # ---- verdict
    vr = last + 1
    ws.merge_cells(start_row=vr, start_column=1, end_row=vr, end_column=6)
    vcell = ws.cell(row=vr, column=1)
    vcell.value = "VERDICT"
    vcell.font = T.font(bold=True, color=T.WHITE)
    vcell.fill = T.fill(T.NAVY)
    res = ws.cell(row=vr, column=7)
    res.value = ('=IF(COUNTIF($G$%d:$G$%d,"FAIL")>0,"REVIEW REQUIRED",'
                 'IF(COUNTIF($G$%d:$G$%d,"REVIEW")>0,"REVIEW REQUIRED","ALL CHECKS PASS"))'
                 % (FIRST, last, FIRST, last))
    res.font = T.font(bold=True)
    res.alignment = Alignment(horizontal="center")

    # ---- conditional formatting
    rng = "G%d:G%d" % (FIRST, last)
    for formula, bg, fg in (('"PASS"', T.PASS_BG, T.PASS_FG),
                            ('"FAIL"', T.FAIL_BG, T.FAIL_FG),
                            ('"REVIEW"', T.REVIEW_BG, T.REVIEW_FG)):
        ws.conditional_formatting.add(rng, FormulaRule(
            formula=["$G%d=%s" % (FIRST, formula)],
            fill=T.fill(bg), font=T.font(color=fg, bold=True), stopIfTrue=False))
    ws.conditional_formatting.add("G%d" % vr, FormulaRule(
        formula=['$G%d="FAIL"' % vr], fill=T.fill(T.FAIL_BG), font=T.font(color=T.FAIL_FG, bold=True)))
    ws.conditional_formatting.add("G%d" % vr, FormulaRule(
        formula=['$G%d="PASS"' % vr], fill=T.fill(T.PASS_BG), font=T.font(color=T.PASS_FG, bold=True)))

    ws["A3"].value = _resolve(spec.headline, refmap)

    # ---- dropdowns
    for cellref, opts in spec.choices.items():
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(opts), allow_blank=False)
        ws.add_data_validation(dv)
        dv.add(cellref)

    # ---- extra sheets
    if spec.sketch:
        sk = wb.create_sheet("Sketch")
        sk.sheet_view.showGridLines = False
        sk["A1"].value = "SKETCH — proportions from the inputs on the Design sheet"
        sk["A1"].font = T.font(bold=True, color=T.NAVY)
        SK.draw(sk, 3, spec.sketch["L"], spec.sketch["B"], spec.sketch["D"], spec.sketch["tag"])
        for i in range(1, 60):
            sk.column_dimensions[get_column_letter(i)].width = 3.4

    if spec.tables:
        ts = wb.create_sheet("Tables")
        row = 1
        for title, head, body in spec.tables:
            ts.cell(row=row, column=1, value=title).font = T.font(bold=True, color=T.WHITE)
            ts.cell(row=row, column=1).fill = T.fill(T.NAVY)
            row += 1
            for j, h in enumerate(head, start=1):
                c = ts.cell(row=row, column=j, value=h)
                c.font = T.font(bold=True, size=9)
                c.fill = T.fill("D9E2F3")
            row += 1
            for line in body:
                for j, v in enumerate(line, start=1):
                    ts.cell(row=row, column=j, value=v).font = T.font(size=9)
                row += 1
            row += 2
        for i, w in zip("ABCDE", (14, 14, 40, 12, 12)):
            ts.column_dimensions[i].width = w

    g = wb.create_sheet("Guide")
    g.column_dimensions["A"].width = 108
    g["A1"].value = "GUIDE"
    g["A1"].font = T.font(size=14, bold=True, color=T.NAVY)
    r = 3
    for head, body in spec.guide.items():
        g.cell(row=r, column=1, value=head.upper()).font = T.font(bold=True, color=T.NAVY)
        r += 1
        c = g.cell(row=r, column=1, value=body)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = T.font(size=10)
        g.row_dimensions[r].height = max(28, 14 * (len(body) // 95 + 1))
        r += 2

    rv = wb.create_sheet("Revision")
    rv.column_dimensions["A"].width = 6
    rv.column_dimensions["B"].width = 100
    rv["A1"].value = "REVISION"
    rv["A1"].font = T.font(bold=True, color=T.NAVY)
    rv["A2"].value = "1"
    rv["B2"].value = ("Rev 1 — built by the generator from the fieldReady sheet set. "
                      "Same section tones, live status cells, locked arithmetic, no password.")
    for c in ("A2", "B2"):
        rv[c].alignment = Alignment(wrap_text=True, vertical="top")

    ws.sheet_properties.tabColor = spec.tab
    ws.protection.sheet = True
    ws.protection.selectLockedCells = False

    import os
    path = os.path.join(outdir, spec.key + ".xlsx")
    wb.save(path)
    return path
