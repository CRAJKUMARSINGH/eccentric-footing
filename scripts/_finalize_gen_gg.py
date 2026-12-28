"""Stage + commit Gen.txt / Gg11.txt patches and delete both files."""
import subprocess, sys, os

ROOT = r"E:\Rajkumar\eccentric-footing"
OUT  = os.path.join(ROOT, "output", "commit_gen_gg.txt")
os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)

def run(cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip(), r.returncode

lines = []

# Stage
for p in [
    "project_basis.py",
    "netlify.toml",
    "app_server.py",
    "run_struds_pipeline.py",
    "CHANGELOG.md",
    "DUE-TASKS.md",
    "creat.md",
    "docs/RULEBOOK.md",
]:
    out, rc = run(["git", "add", p])
    lines.append(f"add {p}: rc={rc} {out[:80]}")

msg = """feat(basis/netlify/struds): Gen.txt + Gg11.txt Supreme Patch

project_basis.py (new)
  Single source of truth for SBC 250 kNm2 net, Df 750 mm, setback 300 mm,
  FG_POSITION map, REQUIRED_SECTIONS, basis_dict(), is_boundary(), basis_line().

netlify.toml (replaced)
  Full redirect set: /app /design /new-project /deploy-pack /drafting /lift
  plus soft /api/* and /collections/* fallbacks. No more hard 404s.

app_server.py
  GET /calculator, /calculator/ -> React calc alias
  GET /api/basis -> project_basis.basis_dict() JSON
  GET /api/struds/sections -> desktop-free .std section inventory
  GET /lift, /lift/ -> lift page

run_struds_pipeline.py
  ATTACH_SEC_RANGE = 0x95F  (Range button, preferred over ALL)
  ATTACH_SEC_COL_BELOW_NODE = 0x423  (column fallback)
  REQUIRED_SECTIONS imported from project_basis
  sections_already_ok(): .std snapshot gate, skips GUI if sections present
  ensure_std_export(): forces fresh .std export when missing/stale

CHANGELOG.md / DUE-TASKS.md updated."""

out, rc = run(["git", "commit", "-m", msg])
lines.append(f"commit rc={rc}\n{out}")

# Delete the two txt files
cj = os.path.join(ROOT, "CODE-JUNCTION")
for fname in ["Gen.txt", "Gg11.txt"]:
    p = os.path.join(cj, fname)
    if os.path.exists(p):
        os.remove(p)
        lines.append(f"DELETED {fname}")
    else:
        lines.append(f"ALREADY GONE: {fname}")

# Report remaining
remaining = [f for f in os.listdir(cj) if f.endswith(".txt")]
lines.append(f"Remaining *.txt in CODE-JUNCTION: {remaining}")

content = "\n".join(lines)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(content)
print(content)
sys.exit(rc)
