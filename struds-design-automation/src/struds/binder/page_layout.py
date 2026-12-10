"""Print geometry shared by the packaged binder and drawing renderer."""
from io import BytesIO

import pymupdf as fitz
from PIL import Image

MM = 72 / 25.4
WIDTH, HEIGHT = 297 * MM, 210 * MM
MARGIN = 15 * MM


def printable(page):
    return page.rect + (MARGIN, MARGIN, -MARGIN, -MARGIN)


def append_sheet(output, source, index):
    """Fit visible content, preserving monochrome vectors and text where possible."""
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
    muted |= any(item.get("color") not in (0, 0xffffff, (0.,), (1.,), (0., 0., 0.), (1., 1., 1.)) for item in original.get_texttrace())
    if original.rotation:
        bounds *= original.rotation_matrix
    bounds &= original.rect
    page = output.new_page(width=WIDTH, height=HEIGHT)
    if bounds.is_empty:
        return
    target = printable(page)
    tolerance = 1.
    if (not muted and abs(original.rect.width - WIDTH) < tolerance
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
        page.insert_image(target, stream=buffer.getvalue(), keep_proportion=True)
    else:
        page.show_pdf_page(target, source, index, clip=bounds, keep_proportion=True)
