#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared black-and-white, A4-landscape drawing/report PDF framework.

Monochrome only (black / white / grey) — no colour is ever emitted, so the
sheets print cleanly on any office printer. Used by :mod:`lift_design` and
:mod:`staircase_design` (and, through them, :mod:`make_pack`).
"""
from __future__ import annotations

import math
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak)
from reportlab.platypus.flowables import Flowable

PAGE = landscape(A4)          # 297 × 210 mm
PW, PH = PAGE
MG = 15 * mm                  # uniform margin
TB = 8 * mm                   # black title-block footer strip
CW = PW - 2 * MG              # content width
CONTENT_H = PH - 2 * MG - TB  # content height available to flowables
FRAME_W = CW - 14             # reportlab frame reserves 6 pt padding per side
FRAME_H = CONTENT_H - 14
BLK = colors.black
WHT = colors.white
GREY = colors.HexColor("#888888")
HDR_FILL = colors.HexColor("#333333")
ROW_ALT = colors.HexColor("#f0f0f0")
_SS = getSampleStyleSheet()


def sty(name, **kw):
    return ParagraphStyle(name, parent=_SS["Normal"], **kw)


H2 = sty("DrawH2", fontName="Helvetica-Bold", fontSize=12, textColor=BLK, spaceAfter=2)
NOTE = sty("DrawNote", fontName="Helvetica", fontSize=7, textColor=GREY, leading=9)


class View(Flowable):
    """Maps a model-millimetre bbox onto a centred drawing band."""

    def __init__(self, bbox, title, subtitle="", pad=10 * mm):
        super().__init__()
        self.width = FRAME_W
        self.height = FRAME_H
        mx0, my0, mx1, my1 = bbox
        self.mx0, self.my0 = mx0, my0
        self._title, self._sub = title, subtitle
        band = self.height - 17 * mm            # title strip reserved at the top
        mw, mh = (mx1 - mx0), (my1 - my0)
        self.s = min((self.width - 2 * pad) / mw, (band - 2 * pad) / mh)
        self.ox = (self.width - mw * self.s) / 2
        self.oy = (band - mh * self.s) / 2

    def X(self, mx):
        return self.ox + (mx - self.mx0) * self.s

    def Y(self, my):
        return self.oy + (my - self.my0) * self.s

    def L(self, ml):
        return ml * self.s

    # drawing primitives (stroke widths / fonts stay in points - page-true) --
    def _rect(self, c, x0, y0, x1, y1, lw=0.7, fill=WHT, stroke=BLK):
        c.setLineWidth(lw)
        c.setStrokeColor(stroke)
        x, y, w, h = self.X(x0), self.Y(y0), self.L(x1 - x0), self.L(y1 - y0)
        if fill is None:
            c.rect(x, y, w, h, fill=0, stroke=1)
        else:
            c.setFillColor(fill)
            c.rect(x, y, w, h, fill=1, stroke=1)

    def _line(self, c, x0, y0, x1, y1, lw=0.7, color=BLK, dash=None):
        c.setLineWidth(lw)
        c.setStrokeColor(color)
        if dash:
            c.setDash(dash)
        c.line(self.X(x0), self.Y(y0), self.X(x1), self.Y(y1))
        if dash:
            c.setDash([])

    def _poly(self, c, pts, lw=0.8, fill=None, stroke=BLK):
        """Closed polygon from model-mm points."""
        c.setLineWidth(lw)
        c.setStrokeColor(stroke)
        p = c.beginPath()
        p.moveTo(self.X(pts[0][0]), self.Y(pts[0][1]))
        for x, y in pts[1:]:
            p.lineTo(self.X(x), self.Y(y))
        p.close()
        if fill is None:
            c.drawPath(p, fill=0, stroke=1)
        else:
            c.setFillColor(fill)
            c.drawPath(p, fill=1, stroke=1)

    def _text(self, c, s, x, y, size=7, bold=False, color=BLK, anchor="l"):
        c.setFillColor(color)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        px, py = self.X(x), self.Y(y)
        if anchor == "c":
            c.drawCentredString(px, py, s)
        elif anchor == "r":
            c.drawRightString(px, py, s)
        else:
            c.drawString(px, py, s)

    def _arrow(self, c, x0, y0, x1, y1, lw=0.6, color=BLK, head=110.0):
        self._line(c, x0, y0, x1, y1, lw, color)
        ang = math.atan2(self.Y(y1) - self.Y(y0), self.X(x1) - self.X(x0))
        hl = head * self.s
        c.setLineWidth(lw)
        c.setStrokeColor(color)
        for da in (math.radians(150), -math.radians(150)):
            c.line(self.X(x1), self.Y(y1),
                   self.X(x1) + hl * math.cos(ang + da),
                   self.Y(y1) + hl * math.sin(ang + da))

    def _hatch(self, c, x0, y0, x1, y1, step=150.0, lw=0.25):
        """Grey 45-degree hatching clipped to a model rectangle."""
        c.saveState()
        path = c.beginPath()
        path.rect(self.X(x0), self.Y(y0), self.L(x1 - x0), self.L(y1 - y0))
        c.clipPath(path, stroke=0, fill=0)
        c.setLineWidth(lw)
        c.setStrokeColor(GREY)
        b = y0 - x1
        while b <= y1 - x0:
            c.line(self.X(x0), self.Y(x0 + b), self.X(x1), self.Y(x1 + b))
            b += step
        c.restoreState()

    def draw(self):
        c = self.canv
        c.saveState()
        c.setFillColor(BLK)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(0, self.height - 11 * mm, self._title)
        if self._sub:
            c.setFont("Helvetica", 7)
            c.setFillColor(GREY)
            c.drawString(0, self.height - 15 * mm, self._sub)
        c.setStrokeColor(BLK)
        c.setLineWidth(0.8)
        c.line(0, self.height - 12.5 * mm, self.width, self.height - 12.5 * mm)
        c.restoreState()
        c.saveState()
        self.body(c)
        c.restoreState()


class Footer:
    """Black title-block strip at the foot of every sheet."""

    def __init__(self, left, centre, right):
        self.left, self.centre, self.right = left, centre, right
        self.page = 0

    def __call__(self, canv, doc):
        self.page += 1
        canv.saveState()
        canv.setFillColor(BLK)
        canv.rect(0, 0, PW, TB, fill=1, stroke=0)
        canv.setFillColor(WHT)
        canv.setFont("Helvetica-Bold", 7)
        canv.drawString(MG, TB * 0.35, self.left)
        canv.drawCentredString(PW / 2, TB * 0.35, self.centre)
        canv.drawRightString(PW - MG, TB * 0.35,
                             self.right.format(page=self.page))
        canv.setStrokeColor(BLK)
        canv.setLineWidth(0.8)
        canv.line(MG, PH - MG, PW - MG, PH - MG)
        canv.restoreState()


def schedule_table(mapping: dict):
    """Two-column Item/Value table from a schedule mapping."""
    rows = [["Item", "Value"]]
    for key, value in mapping.items():
        text = " x ".join(map(str, value)) if isinstance(value, list) else str(value)
        rows.append([str(key).replace("_", " ").title(), text])
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), HDR_FILL),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHT),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("TEXTCOLOR", (0, 1), (-1, -1), BLK),
        ("GRID", (0, 0), (-1, -1), 0.3, GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHT, ROW_ALT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    table = Table(rows, colWidths=[FRAME_W * 0.42, FRAME_W * 0.58])
    table.setStyle(TableStyle(style))
    return table


def build_doc(path: Path, story: list, footer: Footer, title: str,
              author: str = "StructCalc") -> Path:
    doc = SimpleDocTemplate(
        str(path), pagesize=PAGE, leftMargin=MG, rightMargin=MG,
        topMargin=MG, bottomMargin=MG + TB, title=title, author=author)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return path


__all__ = ["PAGE", "PW", "PH", "MG", "TB", "CW", "CONTENT_H", "FRAME_W", "FRAME_H",
           "BLK", "WHT", "GREY", "HDR_FILL", "ROW_ALT", "H2", "NOTE", "sty",
           "View", "Footer", "schedule_table", "build_doc", "mm",
           "SimpleDocTemplate", "Paragraph", "Spacer", "Table", "TableStyle",
           "PageBreak", "Flowable"]
