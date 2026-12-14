"""Assemble a binder. Atomic: temp dir, validate, then move into place."""
from __future__ import annotations

import datetime as dt
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz

from struds.binder import manifest, order, pdfa
from struds.binder.page_layout import HEIGHT, MARGIN, WIDTH, append_sheet
from struds.binder.registry import Registry, SheetRecord


class BuildError(Exception):
    pass


@dataclass(slots=True)
class BuildRequest:
    code: str
    project: str
    rev: str
    title: str
    approver: str
    pdfa: str = "2b"
    sign: bool = True
    pins: dict[str, str] | None = None
    out_dir: Path = Path("out")


def _cover(req: BuildRequest, total: int) -> fitz.Document:
    doc = fitz.open()
    p = doc.new_page(width=WIDTH, height=HEIGHT)
    p.insert_textbox(fitz.Rect(MARGIN, 105, WIDTH - MARGIN, 205),
                     req.title.upper(), fontsize=23, fontname="hebo")
    p.insert_text((MARGIN, 235), f"PROJECT {req.project}  |  REVISION {req.rev}", fontsize=13)
    p.insert_text((MARGIN, 260), f"{dt.date.today().isoformat()}  |  {total} SHEETS", fontsize=11)
    p.insert_text((MARGIN, HEIGHT - MARGIN - 8), f"APPROVED {req.approver}", fontsize=10)
    return doc


def _revision_register(req: BuildRequest, rows: list[SheetRecord]) -> fitz.Document:
    doc = fitz.open()
    page = None
    y = HEIGHT
    for row in rows:
        if y > HEIGHT - MARGIN - 5:
            page = doc.new_page(width=WIDTH, height=HEIGHT)
            page.insert_text((MARGIN, MARGIN + 16), "REVISION REGISTER", fontsize=14)
            y = MARGIN + 38
        page.insert_text((MARGIN, y), f"{row.number}   {row.type}   {row.scope}", fontsize=9)
        y += 13
    return doc


def _bookmark(out: fitz.Document, index: dict[int, SheetRecord]) -> None:
    toc = [[1, "COVER", 1], [1, "REVISION REGISTER", 2]]
    for i, rec in index.items():
        toc.append([1, f"{rec.number}  {rec.type}", i + 1])
    out.set_toc(toc)


def _labels(out: fitz.Document, index: dict[int, SheetRecord]) -> None:
    """Per-page labels where the pymupdf build supports them; the TOC always
    carries the sheet numbers, so this is best-effort."""
    try:
        for i, rec in index.items():
            out[i].set_label(rec.number)
    except AttributeError:
        pass


def build(req: BuildRequest, registry: Registry) -> dict:
    rows = registry.for_binder(req.code)
    if not rows:
        raise BuildError(f"no sheets for binder {req.code}")
    rows = order.ordered(rows)
    if req.pins:
        rows = order.apply_pins(rows, req.pins)
    registry.number(rows)

    missing = [r.number for r in rows if not Path(r.file).exists()]
    if missing:
        raise BuildError(f"missing sheet files: {missing[:5]}")

    tmp = Path(tempfile.mkdtemp(prefix="struds-build-"))
    try:
        out = fitz.open()
        with _cover(req, len(rows)) as cover, _revision_register(req, rows) as register:
            expected = len(cover) + len(register)
            out.insert_pdf(cover)
            out.insert_pdf(register)
        index: dict[int, SheetRecord] = {}
        for rec in rows:
            index[len(out)] = rec
            with fitz.open(rec.file) as src:
                if not len(src):
                    raise BuildError(f"empty sheet file: {rec.file}")
                for page_index in range(len(src)):
                    append_sheet(out, src, page_index)
                    expected += 1

        if out.page_count != expected:
            raise BuildError(f"page count {out.page_count} != expected {expected}")

        _bookmark(out, index)
        _labels(out, index)
        out.set_metadata({"title": req.title, "author": "STRUDS",
                          "subject": req.project, "keywords": req.rev})
        raw = tmp / f"{req.code}.raw.pdf"
        out.save(raw, garbage=4, deflate=True, clean=True)
        out.close()

        final = tmp / f"BINDER-{req.code}.pdf"
        pdfa_note = ""
        if req.pdfa == "2b":
            try:
                pdfa.convert(raw, final)
                pdfa_note = pdfa.LAST_NOTE or "PDF/A-2b conversion attempted"
            except pdfa.PdfaError as e:
                shutil.move(raw, final)
                pdfa_note = f"PDF/A-2b skipped ({e}) — plain PDF issued"
        else:
            shutil.move(raw, final)

        if req.sign:
            _sign(final, req.approver)

        req.out_dir.mkdir(parents=True, exist_ok=True)
        dest = req.out_dir / final.name
        shutil.move(final, dest)

        sheets = [(r.number, Path(r.file)) for r in rows]
        prov = {"project": req.project, "rev": req.rev, "binder": req.code,
                "sheet_count": len(rows), "built": dt.datetime.now().isoformat()}
        man = manifest.write(dest, sheets, prov)
        return {"binder": dest, "manifest": man, "pages": expected,
                "sheets": len(rows), "pdfa": pdfa_note}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _sign(pdf: Path, approver: str) -> None:
    """Placeholder hook: real PKCS#7 signing slots in here."""
    with fitz.open(pdf) as doc:
        page = doc[0]
        page.insert_text((WIDTH / 2, HEIGHT - MARGIN - 8),
                         f"/s/ {approver}", fontsize=8, fontname="helv")
        doc.saveIncr()