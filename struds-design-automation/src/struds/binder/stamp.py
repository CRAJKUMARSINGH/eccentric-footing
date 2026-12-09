"""Issue stamp overlay. One page per sheet, merged at build time."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pymupdf as fitz


@dataclass(slots=True)
class Stamp:
    name: str
    licence: str
    revision: str
    discipline: str = "S"


def overlay(width: float, height: float, stamp: Stamp) -> fitz.Document:
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    x0, y0 = width - 232, height - 118
    page.draw_rect(fitz.Rect(x0, y0, width - 40, height - 40), color=(0.04, 0.31, 0.61), width=1.4)
    page.draw_line(fitz.Point(x0, y0 + 26), fitz.Point(width - 40, y0 + 26),
                   color=(0.04, 0.31, 0.61), width=1.0)
    page.insert_text((x0 + 8, y0 + 18), "STRUCTURAL ISSUE", fontsize=9,
                     fontname="hebo", color=(0.04, 0.31, 0.61))
    page.insert_text((x0 + 8, y0 + 40), stamp.name, fontsize=8, fontname="helv")
    page.insert_text((x0 + 8, y0 + 52), f"Licence {stamp.licence}", fontsize=7, fontname="helv")
    page.insert_text((x0 + 8, y0 + 64), f"Discipline {stamp.discipline}", fontsize=7, fontname="helv")
    page.insert_text((x0 + 8, y0 + 76), date.today().isoformat(), fontsize=7, fontname="helv")
    return doc


def apply(pdf: fitz.Document, stamp: Stamp) -> None:
    """Stamp every page in place."""
    for page in pdf:
        ov = overlay(page.rect.width, page.rect.height, stamp)
        page.show_pdf_page(page.rect, ov, 0)