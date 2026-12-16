"""Stage, commit Txt.txt patches and delete applied CODE-JUNCTION txt files."""
import subprocess, sys, os

ROOT = r"E:\Rajkumar\eccentric-footing"
OUT  = os.path.join(ROOT, "output", "commit_txt.txt")

def run(cmd, **kw):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)
    return r.stdout + r.stderr, r.returncode

lines = []

# --- stage files
to_add = [
    "struds-design-automation/src/struds/design/strap_footing.py",
    "struds-design-automation/src/struds/units",
    "struds-design-automation/src/struds/codes",
    "struds-design-automation/src/struds/errors.py",
    "struds-design-automation/tests/test_txt_patches.py",
    "struds-design-automation/tests/golden",
    "output/.gitkeep",
    "scripts",
]
for p in to_add:
    out, rc = run(["git", "add", p])
    lines.append(f"git add {p}: rc={rc} {out.strip()}")

# --- commit
msg = """fix(strap/is456): apply Txt.txt W01-W04 W16 patches

PATCH-W01  struds/units/ Qty dimensional safety wrapper + boundary helpers
PATCH-W02  struds/codes/tables.py grade-aware IS 456 Table 19/20
           strap_footing._tau_c fixed: single M25 row + wrong tail (0.86)
           corrected to M20/M25/M30/M40, M25 tail now 0.92
PATCH-W03  strap_footing._bars: n starts from steel demand, never under-provides
PATCH-W04  design_single_pad: qmax always assigned (cx guard >1e-6 not >0)
           struds/errors.py: InputError/CodeViolation/GeometryError/InteropError
PATCH-W16  tests/test_txt_patches.py partial-contact regression + unit tests"""

out, rc = run(["git", "commit", "-m", msg])
lines.append(f"commit rc={rc}\n{out.strip()}")

# --- delete applied txt files (non-GEN)
cj = os.path.join(ROOT, "CODE-JUNCTION")
to_del = [
    "CREAT.txt", "due done.txt", "due instructions in codex.txt",
    "VEN16.txt", "VEN17.txt", "Txt.txt",
]
for fname in to_del:
    p = os.path.join(cj, fname)
    if os.path.exists(p):
        os.remove(p)
        lines.append(f"DELETED {fname}")
    else:
        lines.append(f"NOT FOUND (already gone?): {fname}")

# --- delete GENERATE SHEETS 28.txt (already applied last session)
gs = os.path.join(cj, "GENERATE SHEETS 28.txt")
if os.path.exists(gs):
    os.remove(gs)
    lines.append("DELETED GENERATE SHEETS 28.txt")

# --- report remaining
remaining = [f for f in os.listdir(cj) if f.endswith(".txt")]
lines.append(f"Remaining *.txt in CODE-JUNCTION: {remaining}")

content = "\n".join(lines)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(content)
print(content)
sys.exit(rc)
