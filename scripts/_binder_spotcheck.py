"""Spot-check the latest regenerated Binder A header basis lines."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.project_paths import project_output_dir

folder = project_output_dir() / "FOOTING DESIGN"
pdfs = sorted(folder.glob("BINDER_A_CALCULATIONS_*.pdf"))
if not pdfs:
    sys.exit("no dated Binder A PDF found")
pdf = pdfs[-1]
print("checking:", pdf.name)

import fitz  # PyMuPDF

doc = fitz.open(pdf)
text = "".join(page.get_text() for page in doc)
doc.close()

keys = ("SBC", "Df =", "Founding depth", "net")
hits = [ln.strip() for ln in text.splitlines() if any(k in ln for k in keys)]
for h in hits[:16]:
    print(">", h)

ok_sbc = any("250" in h and "SBC" in h for h in hits)
ok_df = any("1800" in h for h in hits)
print("SBC 250 present:", ok_sbc)
print("Df 1800 present:", ok_df)
print("SPOT-CHECK:", "PASS" if (ok_sbc and ok_df) else "FAIL")
