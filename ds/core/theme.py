from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, Protection

INK, NAVY, WHITE, GREY = "1F1F1F", "1F3864", "FFFFFF", "808080"
INPUT_BG, INPUT_BOX = "FFF2CC", "F4B183"
PASS_BG, FAIL_BG, REVIEW_BG = "C6EFCE", "FFC7CE", "FFEB9C"
PASS_FG, FAIL_FG, REVIEW_FG = "006100", "9C0006", "9C6500"

# tone: (section fill, section text)
SECTIONS = {
    "input":     ("D6EAF0", "1F4E5F"),
    "bearing":   ("D9E2F3", "1F3864"),
    "flexure":   ("E4DFEC", "3F3151"),
    "shear":     ("F2DCDB", "632523"),
    "strap":     ("E2EFDA", "375623"),
    "anchorage": ("FBE5D6", "843C0C"),
    "check":     ("FFF2CC", "7F6000"),
    "data":      ("EDEDED", "3F3F3F"),
}

def fill(h):  return PatternFill("solid", fgColor=h)
def font(**kw): return Font(name="Calibri", size=kw.pop("size", 10), color=kw.pop("color", INK), **kw)
def box(h="F4B183", style="medium"):
    s = Side(style=style, color=h)
    return Border(left=s, right=s, top=s, bottom=s)

def locked(cell):
    cell.protection = Protection(locked=True)

def unlocked(cell):
    cell.protection = Protection(locked=False)
