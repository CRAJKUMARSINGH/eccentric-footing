"""Text sheets: general notes and design basis."""
from __future__ import annotations

from struds.draw.sheet import Sheet

GENERAL = [
    ("1. CODES", "IS 456:2000, SP 34, SP 16. Ductile detailing per IS 13920 where noted."),
    ("2. MATERIALS", "Concrete and steel grades as scheduled. Cement OPC 43 or better."),
    ("3. COVER", "Slab 20, beam 25, column 40, footing earth face 50 mm minimum."),
    ("4. LAPS", "Tension lap 50d, compression 40d, staggered 50%. No laps at supports."),
    ("5. HOOKS", "Standard 135 deg seismic hooks to ties. 90 deg hooks to stirrup ends."),
    ("6. CHAIRS", "T10 chairs at 1000 c/c to top steel of slabs, tied to bottom mesh."),
    ("7. SPACERS", "Cover blocks 40 MPa, one per 500 mm of bar."),
    ("8. CURING", "7 days minimum, keep formwork 14 days to soffit."),
    ("9. TOLERANCE", "+/- 5 mm plan, +/- 10 mm level, +/- 10 mm bar position."),
    ("10. POUR JOINTS", "At third points. Roughen, clean, wet, apply bonding agent."),
]

BASIS = [
    ("STRUCTURE", "Multi-storey RC framed, seismic zone III, medium soil."),
    ("LOAD CASES", "1.5(DL+LL), 1.2(DL+LL+EQ), 0.9DL+1.5EQ per IS 875 and IS 1893."),
    ("SBC", "As scheduled per borehole. Verify against geotechnical report."),
    ("EXPOSURE", "Moderate, mild for interior. Cover per IS 456:26.4."),
    ("FIRE", "2 hour rating, member sizes per SP 7 Table 1."),
    ("DEFLECTION", "Span/depth per IS 456:23.2.1, no separate check unless flagged."),
]


def notes(sheet: Sheet, heading: str, rows: list[tuple[str, str]], sub: str = "") -> None:
    sheet.text(50, sheet.h - 45, heading, size=6.5)
    if sub:
        sheet.text(50, sheet.h - 56, sub, size=2.6, layer=__import__(
            "struds.draw.layers", fromlist=["DIM"]).DIM)
    y = sheet.h - 75
    for head, body in rows:
        sheet.text(50, y, head, size=3.0)
        sheet.text(50, y - 8, body, size=2.6)
        y -= 24


def general(sheet: Sheet) -> None:
    notes(sheet, "GENERAL NOTES", GENERAL)


def basis(sheet: Sheet, project: str, rev: str) -> None:
    notes(sheet, "DESIGN BASIS", BASIS, f"{project} rev {rev}")