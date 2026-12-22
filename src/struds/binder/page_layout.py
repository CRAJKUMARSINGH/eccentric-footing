"""Print geometry shared by the packaged binder and drawing renderer."""
from io import BytesIO

import pymupdf as fitz
from PIL import Image

MM = 72 / 25.4
WIDTH, HEIGHT = 297 * MM, 210 * MM
MARGIN = 15 * MM
MIN_FILL = 0.70          # BINDER-SPEC §2: drawing must fill >= 70% of frame


def printable(page):
    return page.rect + (MARGIN, MARGIN, -MARGIN, -MARGIN)


def _fill_ratio(b: fitz.Rect, target: fitz.Rect) -> float:
    """Fraction of the printable frame covered by ``b`` fitted with aspect kept."""
    if b.is_empty or target.is_empty or b.width <= 0 or b.height <= 0:
        return 0.0
    s = min(target.width / b.width, target.height / b.height)
    return (b.width * s) * (b.height * s) / (target.width * target.height)


def append_sheet(output, source, index):
    """Fit visible content, preserving monochrome vectors and text where possible.

    Returns a dict with ``fill`` (fraction of the printable frame used),
    ``rotated`` and ``warning`` — a warning is set when even the better of the
    two orientations cannot reach MIN_FILL (BINDER-SPEC §2 fit error).
    """
    original = source[index]
    muted = False
    bounds = fitz.Rect()
    for drawing in original.get_drawings():
        stroke, fill = drawing.get("color"), drawing.get("fill")
        colors = [tuple(c) for c in (stroke, fill) if c is not None]
        muted |= any(c not in ((0., 0., 0.), (1., 1., 1.)) for c in colors)
        if not colors or all(c == (1., 1., 1.) for c in colors):
            continue
        pad = (drawing.get("width") or 0) / 2
        bounds |= fitz.Rect(drawing["rect"]) + (-pad, -pad, pad, pad)
    for kind, bbox in original.get_bboxlog():
        if kind in {"fill-text", "stroke-text", "fill-image", "fill-shade"}:
            bounds |= fitz.Rect(bbox)
            muted |= kind in {"fill-image", "fill-shade"}
    muted |= any(
        item.get("color") not in (0, 0xffffff, (0.,), (1.,), (0., 0., 0.), (1., 1., 1.))
        for item in original.get_texttrace())
    if original.rotation:
        bounds *= original.rotation_matrix
    bounds &= original.rect
    page = output.new_page(width=WIDTH, height=HEIGHT)
    info = {"fill": 0.0, "rotated": False, "warning": None}
    if bounds.is_empty:
        return info
    target = printable(page)
    # BINDER-SPEC §2: if the content sits in half the frame in one orientation,
    # try the other before accepting the fit — a better-in-landscape drawing
    # must not be stranded on half a page.
    fill = _fill_ratio(bounds, target)
    rotated_bounds = fitz.Rect(bounds.y0, bounds.x0, bounds.y1, bounds.x1)
    fill_rot = _fill_ratio(rotated_bounds, target)
    rotate = 0
    if fill_rot > fill:
        rotate, fill = 90, fill_rot
    if fill < MIN_FILL:
        info["warning"] = (
            f"content fills only {fill:.0%} of the printable frame "
            f"(min {MIN_FILL:.0%}) — check source sheet extents")
    info["fill"], info["rotated"] = round(fill, 4), bool(rotate)
    tolerance = 1.
    if (not muted and not rotate and abs(original.rect.width - WIDTH) < tolerance
            and abs(original.rect.height - HEIGHT) < tolerance
            and (target + (-tolerance, -tolerance, tolerance, tolerance)).contains(bounds)
            and max(bounds.width / target.width, bounds.height / target.height) > .95):
        page.show_pdf_page(page.rect, source, index)
    elif muted:
        pix = original.get_pixmap(matrix=fitz.Matrix(4, 4), clip=bounds, colorspace=fitz.csGRAY)
        monochrome = Image.frombytes("L", (pix.width, pix.height), pix.samples).point(
            lambda value: 255 if value >= 210 else 0, mode="1"
        )
        buffer = BytesIO()
        monochrome.save(buffer, format="PNG")
        page.insert_image(target, stream=buffer.getvalue(), keep_proportion=True,
                          rotate=rotate)
    else:
        page.show_pdf_page(target, source, index, clip=bounds,
                           keep_proportion=True, rotate=rotate)
    return info
