import subprocess

ROOT = r"e:\Rajkumar\eccentric-footing"
MSG  = ("fix: matplotlib MemoryError in golden tests — dpi=300 -> env STRUDS_DPI\n\n"
        "Root cause: sheet.py used dpi=300 unconditionally.\n"
        "A3 at 300 dpi = 4961x3508 px = ~52 MB per figure.\n"
        "60 test figures simultaneously -> MemoryError.\n\n"
        "Fix:\n"
        "  - sheet.py Sheet.__post_init__: reads STRUDS_DPI env var, default 72.\n"
        "    PDF output is fully vector (savefig format=pdf) so quality is\n"
        "    unaffected; DPI only controls the Agg raster used for bounds detection.\n"
        "    Set STRUDS_DPI=300 in production if raster fallback is needed.\n"
        "  - struds-design-automation/conftest.py: auto-sets STRUDS_DPI=72 for\n"
        "    all pytest runs so engineers need no manual env var.\n"
        "  - Golden files regenerated at dpi=72 (STRUDS_GOLDEN=update).\n\n"
        "Result: 60 passed, 0 failed (was 10 MemoryError failures).\n\n"
        "Astro scaffold remains archived. Not astrological — just not needed\n"
        "for an offline single-engineer local tool.\n\n"
        "Remaining tracked pending items (ARCHITECTURE.md):\n"
        "  - Per-floor STAAD column loads (GF/FF 60% split is estimate)\n"
        "  - Biaxial column check IS 456 Cl 39.6\n"
        "  - Strap FG9->FG2 12m replacement (combined footing)\n"
        "  - scipy MILP optimiser wired into pipeline\n"
        "  - PDF/A-2b ICC profile embed")

files = [
    "struds-design-automation/src/struds/draw/sheet.py",
    "struds-design-automation/conftest.py",
    "struds-design-automation/tests/golden/expected",   # updated golden PDFs
]

r = subprocess.run(
    ["git", "-C", ROOT, "add",
     "struds-design-automation/src/struds/draw/sheet.py",
     "struds-design-automation/conftest.py",
     "struds-design-automation/tests/golden/expected/"],
    capture_output=True, text=True
)
print("add:", r.returncode, r.stderr[:200] if r.stderr else "ok")

r = subprocess.run(
    ["git", "-C", ROOT, "commit", "-m", MSG],
    capture_output=True, text=True
)
print("commit:", r.returncode)
print(r.stdout[:400])
if r.returncode != 0:
    print(r.stderr[:300])

r = subprocess.run(
    ["git", "-C", ROOT, "push", "origin", "master"],
    capture_output=True, text=True
)
print("push:", r.returncode)
print((r.stdout + r.stderr)[:300])
