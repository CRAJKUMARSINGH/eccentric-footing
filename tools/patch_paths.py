#!/usr/bin/env python3
"""Patch all RAJAT VILLA / Jinalaya path strings in source files.
Runs in targeted passes over specific subtrees to avoid memory issues.
"""
from __future__ import annotations
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Ordered replacements (specific before generic)
REPLACEMENTS = [
    ("design-projects/rajat-villa/output/FOOTING DESIGN",        "design-projects/rajat-villa/output/FOOTING DESIGN"),
    ("design-projects/rajat-villa/output/LIFT DESIGN",           "design-projects/rajat-villa/output/LIFT DESIGN"),
    ("design-projects/rajat-villa/output/STAIRCASE DESIGN",      "design-projects/rajat-villa/output/STAIRCASE DESIGN"),
    ("design-projects/rajat-villa/output/SUNSHADE DESIGN",       "design-projects/rajat-villa/output/SUNSHADE DESIGN"),
    ("design-projects/rajat-villa/output/SHEAR WALL DESIGN",     "design-projects/rajat-villa/output/SHEAR WALL DESIGN"),
    ("design-projects/rajat-villa/output/LINTEL DESIGN",         "design-projects/rajat-villa/output/LINTEL DESIGN"),
    ("design-projects/rajat-villa/output/PLINTH BEAM DESIGN",    "design-projects/rajat-villa/output/PLINTH BEAM DESIGN"),
    ("design-projects/rajat-villa/output/COLUMN BIAXIAL CHECK",  "design-projects/rajat-villa/output/COLUMN BIAXIAL CHECK"),
    ("design-projects/rajat-villa/input/project_basis.json",    "design-projects/rajat-villa/input/project_basis.json"),
    ("design-projects/rajat-villa/input/RAJAT_FIXED.std",       "design-projects/rajat-villa/input/RAJAT_FIXED.std"),
    ("design-projects/rajat-villa/input/RAJAT.std",             "design-projects/rajat-villa/input/RAJAT.std"),
    ("design-projects/rajat-villa/input/RAJATFDR.html",         "design-projects/rajat-villa/input/RAJATFDR.html"),
    ("design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html",
                                          "design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html"),
    ('"design-projects/rajat-villa/input"',                     '"design-projects/rajat-villa/input"'),
    ("'design-projects/rajat-villa/input'",                     "'design-projects/rajat-villa/input'"),
    ('"design-projects/rajat-villa/jinalaya"',                        '"design-projects/rajat-villa/jinalaya"'),
    ("'design-projects/rajat-villa/jinalaya'",                        "'design-projects/rajat-villa/jinalaya'"),
    ("design-projects/rajat-villa/jinalaya/",                         "design-projects/rajat-villa/jinalaya/"),
    ("Path(\"Jinalaya\")",                "Path(\"design-projects/rajat-villa/jinalaya\")"),
    ("Path('design-projects/rajat-villa/jinalaya')",                  "Path('design-projects/rajat-villa/jinalaya')"),
]

SKIP_DIRS = {".venv", "node_modules", "__pycache__", ".git", ".hypothesis",
             ".ruff_cache", "dist", "build", "design-projects"}
SKIP_FILES = {"migrate_to_design_projects.py", "run_patch_step.py", "patch_paths.py",
              "migrate_dryrun.txt", "migrate_dryrun2.txt", "migrate_live.txt", "patch_out.txt"}
EXTENSIONS = {".py", ".md", ".toml", ".json", ".bat", ".ps1", "", ".txt"}  # "" = Makefile


def patch_file(path: Path) -> bool:
    if path.suffix not in EXTENSIONS and path.name != "Makefile":
        return False
    try:
        original = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False
    text = original
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    if text == original:
        return False
    try:
        path.write_text(text, encoding="utf-8")
        subprocess.run(["git", "add", str(path)], cwd=ROOT, capture_output=True)
        return True
    except Exception as e:
        print(f"  ERROR writing {path.name}: {e}")
        return False


def scan_dir(directory: Path, label: str) -> int:
    changed = 0
    for f in sorted(directory.rglob("*")):
        if f.is_dir():
            continue
        if any(p in f.parts for p in SKIP_DIRS):
            continue
        if f.name in SKIP_FILES:
            continue
        if patch_file(f):
            print(f"  patched {f.relative_to(ROOT).as_posix()}")
            changed += 1
    print(f"  [{label}] {changed} files patched")
    return changed


def main() -> int:
    total = 0

    # Scan subtrees one at a time to control memory
    subtrees = [
        (ROOT,                       "root *.py + *.md + Makefile (non-recursive for root)"),
        (ROOT / "scripts",           "scripts/"),
        (ROOT / "tools",             "tools/"),
        (ROOT / "tests",             "tests/"),
        (ROOT / "docs",              "docs/"),
        (ROOT / "src",               "src/"),
        (ROOT / "output",            "output/ (run JSONs)"),
        (ROOT / "Rajat",             "Rajat/"),
        (ROOT / "scratch",           "scratch/"),
        (ROOT / "auto-struct-pack",  "auto-struct-pack/"),
        (ROOT / "CODE-JUNCTION",     "CODE-JUNCTION/"),
        (ROOT / "diagnostics",       "diagnostics/"),
        (ROOT / "struds-design-automation", "struds-design-automation/"),
        (ROOT / ".kiro",             ".kiro/"),
    ]

    # Root-level files only (not recursive — subdirs handled above)
    root_changed = 0
    for f in sorted(ROOT.iterdir()):
        if f.is_dir():
            continue
        if f.name in SKIP_FILES:
            continue
        if patch_file(f):
            print(f"  patched {f.name}")
            root_changed += 1
    print(f"  [root files] {root_changed} files patched")
    total += root_changed

    # Subdirectories
    for path, label in subtrees[1:]:
        if path.exists():
            total += scan_dir(path, label)

    # project_paths.py targeted update
    pp = ROOT / "tools" / "project_paths.py"
    old = '_DEFAULT_PROJECT = _REPO_ROOT / "design-projects/rajat-villa/input"'
    new = '_DEFAULT_PROJECT = _REPO_ROOT / "design-projects" / "rajat-villa" / "input"'
    text = pp.read_text(encoding="utf-8")
    if old in text:
        pp.write_text(text.replace(old, new), encoding="utf-8")
        subprocess.run(["git", "add", str(pp)], cwd=ROOT, capture_output=True)
        print("  project_paths.py default updated")
        total += 1

    print(f"\nTotal: {total} files patched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
