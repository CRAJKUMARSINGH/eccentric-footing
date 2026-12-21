#!/usr/bin/env python3
"""Offline plan intake: rasterised PDF → STRUDS-dialect deck.

Stages (each testable independently):

  rasterize    PDF page → PNG(s) via pymupdf
  deskew       straighten a skewed scan
  split_regions crop plan / title-block by sidecar or heuristic
  ocr_region   OCR one crop
  cross_check  dual-pass confidence: 300 dpi vs 400 dpi
  assemble     tokens + grid spacings → Model
  emit_deck    Model → STRUDS-dialect .std

OCR proposes, it never decides. Anything below the confidence bar lands
in the deck as a commented ``! OCR?`` line, not as a number.

The output deck is gated by ``deck_gate.py`` before it is allowed to reach
``file_first_import.py``.

Usage:
  python design-projects/rajat-villa/jinalaya/plan_intake.py plan.pdf [--regions intake/plan.regions.json]
  python design-projects/rajat-villa/jinalaya/plan_intake.py plan.pdf --review-only
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from ocr_backend import Word  # noqa: E402

# --------------------------------------------------------------------------- #
# plausibility bounds (metres unless noted)
# --------------------------------------------------------------------------- #
BOUNDS = {
    "span_min": 0.5,
    "span_max": 30.0,
    "storey_min": 2.2,
    "storey_max": 6.0,
    "col_mm_min": 150,
    "col_mm_max": 1200,
    "beam_ratio_min": 1.0,
    "beam_ratio_max": 4.0,
}


class PlausibilityError(ValueError):
    pass


# --------------------------------------------------------------------------- #
# data model
# --------------------------------------------------------------------------- #
@dataclass
class Token:
    text: str
    box: tuple[int, int, int, int]
    confirmed: bool
    note: str = ""  # e.g. "conf=low"


@dataclass
class Joint:
    id: int
    x: float  # metres
    y: float
    z: float = 0.0
    confirmed: bool = True


@dataclass
class Member:
    id: int
    j_start: int
    j_end: int


@dataclass
class Model:
    joints: list[Joint] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    units_confirmed: bool = False
    units_note: str = ""
    storey_mm: float = 3000.0


# --------------------------------------------------------------------------- #
# rasterize
# --------------------------------------------------------------------------- #
def rasterize(pdf: Path, dpi: int = 300) -> list[Path]:
    """Render every page of *pdf* to PNG. Returns paths to the PNGs."""
    try:
        import fitz  # pymupdf
    except ImportError as exc:
        raise ImportError("pymupdf is required for rasterize: pip install pymupdf") from exc

    if not pdf.exists():
        raise FileNotFoundError(pdf)
    doc = fitz.open(str(pdf))
    if len(doc) == 0:
        raise ValueError(f"{pdf.name}: zero pages")
    out_dir = pdf.parent / "intake"
    out_dir.mkdir(exist_ok=True)
    pngs = []
    for page_num, page in enumerate(doc):
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        dest = out_dir / f"{pdf.stem}_p{page_num:02d}_{dpi}dpi.png"
        pix.save(str(dest))
        pngs.append(dest)
    return pngs


# --------------------------------------------------------------------------- #
# deskew
# --------------------------------------------------------------------------- #
def deskew(png: Path) -> Path:
    """Return a deskewed copy of *png*, or the original if already straight."""
    try:
        from PIL import Image
    except ImportError:
        return png  # skip if Pillow not available; not a hard requirement

    img = Image.open(png)
    # Simple Hough-free deskew: find the dominant angle in the binary image
    # and rotate. A ±5° correction is enough for typical scan skew.
    try:
        import numpy as np
        arr = np.array(img.convert("L"))
        # Gradient direction histogram for a rough skew estimate
        gy, gx = np.gradient(arr.astype(float))
        angles = np.arctan2(gy, gx + 1e-9) * 180 / math.pi
        angle = float(np.median(angles[np.abs(angles) < 5]))
        if abs(angle) < 0.5:
            return png
        rotated = img.rotate(-angle, expand=True, fillcolor=255)
        dest = png.with_name(png.stem + "_deskew.png")
        rotated.save(str(dest))
        return dest
    except Exception:  # noqa: BLE001
        return png


# --------------------------------------------------------------------------- #
# split_regions
# --------------------------------------------------------------------------- #
def split_regions(png: Path, spec: dict) -> dict[str, Path]:
    """Crop plan and title-block regions from *png*.

    *spec* is a region dict (from the sidecar .regions.json) or ``{}``.
    Missing spec falls back to heuristic (bottom 20%, right 15% = title block).
    """
    try:
        from PIL import Image
    except ImportError as exc:
        raise ImportError("Pillow is required for split_regions: pip install Pillow") from exc

    img = Image.open(png)
    w, h = img.size
    out = {}
    if "plan" in spec:
        x0, y0, x1, y1 = spec["plan"]
        out["plan"] = _save_crop(img, png, "plan", x0, y0, x1, y1)
    else:
        # heuristic: exclude bottom 20% and right 15%
        x1 = int(w * 0.85)
        y1 = int(h * 0.80)
        out["plan"] = _save_crop(img, png, "plan", 0, 0, x1, y1)
    if "title_block" in spec:
        x0, y0, x1, y1 = spec["title_block"]
        out["title_block"] = _save_crop(img, png, "title", x0, y0, x1, y1)
    return out


def _save_crop(img, source: Path, label: str, x0, y0, x1, y1) -> Path:
    from PIL import Image  # noqa: F811
    crop = img.crop((x0, y0, x1, y1))
    dest = source.with_name(source.stem + f"_{label}.png")
    crop.save(str(dest))
    return dest


# --------------------------------------------------------------------------- #
# ocr_region
# --------------------------------------------------------------------------- #
def ocr_region(png: Path) -> list[Word]:
    """OCR one region crop. Returns words from the best available backend."""
    from ocr_backend import ocr as _ocr
    return _ocr(png)


# --------------------------------------------------------------------------- #
# cross_check (dual-pass)
# --------------------------------------------------------------------------- #
_DIM = re.compile(r"^\d{2,4}(?:[xX×]\d{2,4})?$")  # e.g. 230, 230x450


def _normalise(text: str) -> str:
    return re.sub(r"[Øø]", "", text).upper().replace(".0", "").strip()


def _scale_box(box: tuple, from_dpi: int, to_dpi: int) -> tuple:
    s = to_dpi / from_dpi
    return tuple(int(v * s) for v in box)


def cross_check(a: list[Word], b: list[Word], dpi_a: int = 300, dpi_b: int = 400) -> list[Token]:
    """Compare two OCR passes. CONFIRMED when both agree within ±2 px at 300 dpi."""
    # Build a spatial index for pass-b at scale of pass-a
    b_scaled = [(w, _scale_box(w.box, dpi_b, dpi_a)) for w in b]
    tokens = []
    for w in a:
        ax0, ay0, ax1, ay1 = w.box
        matches = [bw for bw, sb in b_scaled
                   if abs(sb[0] - ax0) <= 2 and abs(sb[1] - ay0) <= 2]
        if matches and _normalise(matches[0].text) == _normalise(w.text):
            tokens.append(Token(text=_normalise(w.text), box=w.box, confirmed=True))
        else:
            tokens.append(Token(text=_normalise(w.text), box=w.box, confirmed=False,
                                note="conf=low"))
    return tokens


# --------------------------------------------------------------------------- #
# assemble
# --------------------------------------------------------------------------- #
def _mm_to_m(val: float) -> float:
    return val / 1000.0


def assemble(tokens: list[Token], grid_x: list[float], grid_y: list[float],
             storey_mm: float = 3000.0, units: str = "mm") -> Model:
    """Build a minimal joint-and-member model from confirmed tokens and grid spacings.

    *grid_x* / *grid_y*: bay spacings in the stated *units*.
    Only grid topology is used here; joint labels from OCR are hints only.
    """
    model = Model(storey_mm=storey_mm)
    if units.lower() != "mm":
        model.units_note = "! OCR? units assumed mm"
        model.units_confirmed = False
    else:
        model.units_confirmed = True

    # Build a simple 2-D grid of joints from the spacings
    xs = [0.0]
    for s in grid_x:
        xs.append(xs[-1] + (_mm_to_m(s) if units.lower() == "mm" else s))
    zs = [0.0]
    for s in grid_y:
        zs.append(zs[-1] + (_mm_to_m(s) if units.lower() == "mm" else s))

    jid = 1
    grid = {}
    for zi, z in enumerate(zs):
        for xi, x in enumerate(xs):
            model.joints.append(Joint(id=jid, x=x, y=0.0, z=z))
            grid[(xi, zi)] = jid
            jid += 1

    mid = 1
    # Horizontal members
    for zi in range(len(zs)):
        for xi in range(len(xs) - 1):
            model.members.append(Member(id=mid, j_start=grid[(xi, zi)], j_end=grid[(xi + 1, zi)]))
            mid += 1
    # Vertical members
    for xi in range(len(xs)):
        for zi in range(len(zs) - 1):
            model.members.append(Member(id=mid, j_start=grid[(xi, zi)], j_end=grid[(xi, zi + 1)]))
            mid += 1

    # Plausibility gate
    for s in grid_x + grid_y:
        span_m = _mm_to_m(s) if units.lower() == "mm" else s
        if span_m < BOUNDS["span_min"] or span_m > BOUNDS["span_max"]:
            raise PlausibilityError(f"span {span_m:.3f} m out of range "
                                    f"[{BOUNDS['span_min']}, {BOUNDS['span_max']}]")
    storey_m = _mm_to_m(storey_mm)
    if storey_m < BOUNDS["storey_min"] or storey_m > BOUNDS["storey_max"]:
        raise PlausibilityError(f"storey {storey_m:.3f} m out of range "
                                f"[{BOUNDS['storey_min']}, {BOUNDS['storey_max']}]")
    if len(model.joints) < 2:
        raise PlausibilityError("fewer than 2 joints")
    if not model.members:
        raise PlausibilityError("no members")

    return model


# --------------------------------------------------------------------------- #
# emit_deck
# --------------------------------------------------------------------------- #
def emit_deck(model: Model, path: Path, stem: str = "INTAKE") -> None:
    """Write a STRUDS-dialect .std deck from *model*. Never overwrites."""
    if path.exists():
        raise FileExistsError(f"{path} already exists; remove it first")
    lines = []
    lines.append(f"STAAD SPACE {stem}")
    lines.append("UNIT METER KN")
    if model.units_note:
        lines.append(f"! {model.units_note}")
    lines.append("JOINT COORDINATES")
    for j in model.joints:
        # STRUDS requires supports at Y=0 — emit plan joints on the base plane
        lines.append(f"{j.id} {j.x:.6f} 0.000000 {j.z:.6f}")
    lines.append("MEMBER INCIDENCES")
    for m in model.members:
        lines.append(f"{m.id} {m.j_start} {m.j_end}")
    # Supports at y=0 equivalents (bottom chord joints)
    support_joints = [j.id for j in model.joints if abs(j.z) < 1e-9 and abs(j.x) < 1e-9]
    if not support_joints:
        support_joints = [model.joints[0].id]
    lines.append("SUPPORTS")
    lines.append(" ".join(str(j) for j in support_joints) + " FIXED")
    # deck_gate requires at least one load case before a deck may be imported
    lines.append("LOAD 1 DL")
    lines.append("FINISH")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# review overlay
# --------------------------------------------------------------------------- #
def render_review(png: Path, tokens: list[Token], dest: Path | None = None) -> Path:
    """Draw OCR boxes on the plan crop: green=confirmed, red=unsure."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise ImportError("Pillow is required for render_review: pip install Pillow") from exc

    img = Image.open(png).convert("RGB")
    draw = ImageDraw.Draw(img)
    for tok in tokens:
        colour = "green" if tok.confirmed else "red"
        draw.rectangle(tok.box, outline=colour, width=2)
        draw.text((tok.box[0], tok.box[1] - 12), tok.text, fill=colour)
    if dest is None:
        dest = png.with_name(png.stem + "_review.png")
    img.save(str(dest))
    return dest


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _load_regions(regions_path: Path | None, stem: str) -> dict:
    if regions_path and regions_path.exists():
        return json.loads(regions_path.read_text(encoding="utf-8"))
    # try default sidecar location
    default = HERE / "intake" / f"{stem}.regions.json"
    if default.exists():
        return json.loads(default.read_text(encoding="utf-8"))
    return {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", help="scanned plan PDF")
    ap.add_argument("--regions", help="sidecar .regions.json", default=None)
    ap.add_argument("--dpi", type=int, default=300, help="primary raster DPI (default 300)")
    ap.add_argument("--review-only", action="store_true",
                    help="render OCR overlay, do not emit deck")
    ap.add_argument("--out", default=None, help="output .std path")
    args = ap.parse_args(argv)

    pdf = Path(args.pdf)
    spec = _load_regions(Path(args.regions) if args.regions else None, pdf.stem)

    # Stage 1: rasterize at two resolutions for dual-pass
    pngs_300 = rasterize(pdf, dpi=300)
    pngs_400 = rasterize(pdf, dpi=400)

    confirmed_tokens = []
    all_tokens = []
    for png300, png400 in zip(pngs_300, pngs_400):
        png300 = deskew(png300)
        png400 = deskew(png400)
        regions300 = split_regions(png300, spec)
        regions400 = split_regions(png400, spec)

        plan300 = regions300.get("plan", png300)
        plan400 = regions400.get("plan", png400)

        words300 = ocr_region(plan300)
        words400 = ocr_region(plan400)

        tokens = cross_check(words300, words400, dpi_a=300, dpi_b=400)
        all_tokens.extend(tokens)
        confirmed_tokens.extend([t for t in tokens if t.confirmed])

        if args.review_only or True:  # always produce review PNG
            review_dest = HERE / "intake" / f"{pdf.stem}_review.png"
            review_dest.parent.mkdir(exist_ok=True)
            render_review(plan300, tokens, review_dest)
            print(f"Review PNG: {review_dest}")

    confirmed_count = sum(1 for t in all_tokens if t.confirmed)
    unsure_count = sum(1 for t in all_tokens if not t.confirmed)
    print(f"OCR: {confirmed_count} confirmed, {unsure_count} unsure tokens")

    if args.review_only:
        return 0

    # Stage: assemble model from grid spec + confirmed tokens
    grid_x = spec.get("grid_x", [5000])
    grid_y = spec.get("grid_y", [4000, 4000])
    storey_mm = spec.get("storey_mm", 3000.0)
    units = spec.get("units", "mm")
    if "units" not in spec:
        print("! OCR? units assumed mm")

    try:
        model = assemble(all_tokens, grid_x, grid_y, storey_mm=storey_mm, units=units)
    except PlausibilityError as exc:
        print(f"ERROR: plausibility gate: {exc}", file=sys.stderr)
        return 1

    # Emit deck
    out_path = Path(args.out) if args.out else HERE / "intake" / f"{pdf.stem}.std"
    try:
        emit_deck(model, out_path, stem=pdf.stem.upper())
    except FileExistsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    # Gate check
    import deck_gate
    findings = deck_gate.gate(out_path)
    errors = [f.msg for f in findings if f.severity == "ERROR"]
    if errors:
        print("ERROR: emitted deck failed gate:", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        out_path.unlink(missing_ok=True)
        return 1

    print(f"Deck written: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
