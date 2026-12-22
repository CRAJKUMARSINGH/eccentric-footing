#!/usr/bin/env python3
"""
Restructure the repo so all project data lives under design-projects/rajat-villa/
and the root contains only platform code.

Target layout
─────────────
design-projects/
  rajat-villa/
    input/        ← RAJAT VILLA/* (source: std, bld, html, basis json, drawing)
    output/       ← RAJAT VILLA/FOOTING DESIGN, LIFT DESIGN, … (generated)
    jinalaya/     ← Jinalaya/ (whole folder, design-review engine + data)

Stays at root (platform code)
─────────────────────────────
  app_server.py, *.py lib modules, src/, scripts/, tools/, tests/, docs/,
  output/runs/, site/, dist/, fixtures/, Rajat/, auto-struct-pack/, …

After the moves:
  • tools/project_paths.py  default updated: "design-projects/rajat-villa/input"
  • Every hardcoded "RAJAT VILLA" path in root .py files patched via sed-style replace
  • AGENTS.md workspace-layout section updated
  • output/runs preserved at root (pipeline-agnostic; not project-specific data)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ── destination skeleton ───────────────────────────────────────────────────────
DP        = ROOT / "design-projects"
RV        = DP   / "rajat-villa"
RV_IN     = RV   / "input"
RV_OUT    = RV   / "output"
RV_JINLY  = RV   / "jinalaya"

# ── sources ───────────────────────────────────────────────────────────────────
SRC_VILLA = ROOT / "RAJAT VILLA"
SRC_JINLY = ROOT / "Jinalaya"

# ─────────────────────────────────────────────────────────────────────────────
# helpers
# ─────────────────────────────────────────────────────────────────────────────

def git_tracked(path: Path) -> bool:
    r = subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(path)],
        capture_output=True, cwd=ROOT
    )
    return r.returncode == 0


def move(src: Path, dst: Path, *, dry: bool = False) -> None:
    """Move src → dst using git mv if tracked, shutil.move otherwise."""
    if not src.exists():
        print(f"  SKIP (missing) {src.relative_to(ROOT)}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    rel_src = src.relative_to(ROOT).as_posix()
    rel_dst = dst.relative_to(ROOT).as_posix()
    if dry:
        print(f"  [dry] {rel_src}  →  {rel_dst}")
        return
    if git_tracked(src):
        r = subprocess.run(
            ["git", "mv", str(src), str(dst)],
            capture_output=True, text=True, cwd=ROOT
        )
        if r.returncode != 0:
            # git mv fails if dst parent untracked; fall back to shutil + git add
            shutil.move(str(src), str(dst))
            subprocess.run(["git", "add", str(dst)], cwd=ROOT)
            subprocess.run(["git", "rm", "--cached", str(src)], cwd=ROOT,
                           capture_output=True)
    else:
        shutil.move(str(src), str(dst))
    print(f"  moved {rel_src}  →  {rel_dst}")


def move_tree(src: Path, dst: Path, *, dry: bool = False) -> None:
    """Move all direct children of src into dst (keeps src as empty placeholder)."""
    if not src.is_dir():
        print(f"  SKIP tree (missing) {src.relative_to(ROOT)}")
        return
    dst.mkdir(parents=True, exist_ok=True)
    for child in list(src.iterdir()):
        move(child, dst / child.name, dry=dry)


def patch_file(path: Path, replacements: list[tuple[str, str]]) -> bool:
    """Apply str replacements to a file in-place. Returns True if changed."""
    try:
        original = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False
    text = original
    for old, new in replacements:
        text = text.replace(old, new)
    if text == original:
        return False
    path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", str(path)], cwd=ROOT, capture_output=True)
    print(f"  patched {path.relative_to(ROOT)}")
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Step 0 – create skeleton
# ─────────────────────────────────────────────────────────────────────────────

def create_skeleton() -> None:
    print("\n-- Step 0: create design-projects skeleton --")
    for d in (RV_IN, RV_OUT, RV_JINLY):
        d.mkdir(parents=True, exist_ok=True)
        keep = d / ".gitkeep"
        if not keep.exists():
            keep.write_text("")
        print(f"  {d.relative_to(ROOT).as_posix()}/")




# ─────────────────────────────────────────────────────────────────────────────
# Step 1 – move RAJAT VILLA
# ─────────────────────────────────────────────────────────────────────────────

# Sub-folders inside RAJAT VILLA that are generated output
OUTPUT_SUBDIRS = {
    "FOOTING DESIGN",
    "LIFT DESIGN",
    "STAIRCASE DESIGN",
    "SUNSHADE DESIGN",
    "SHEAR WALL DESIGN",
    "LINTEL DESIGN",
    "PLINTH BEAM DESIGN",
    "COLUMN BIAXIAL CHECK",
    "DETAILED FOOTING DESIGN",   # generated HTML copy
}


def move_rajat_villa(dry: bool = False) -> None:
    print("\n-- Step 1: move RAJAT VILLA --")
    if not SRC_VILLA.exists():
        print("  RAJAT VILLA not found – already moved?")
        return
    for child in list(SRC_VILLA.iterdir()):
        if child.name in OUTPUT_SUBDIRS:
            move(child, RV_OUT / child.name, dry=dry)
        else:
            move(child, RV_IN / child.name, dry=dry)
    # remove now-empty source folder from git index
    if not dry and not any(SRC_VILLA.iterdir()):
        subprocess.run(["git", "rm", "-r", "--cached", "--ignore-unmatch",
                        str(SRC_VILLA)], cwd=ROOT, capture_output=True)
        SRC_VILLA.rmdir()
        print(f"  removed empty {SRC_VILLA.relative_to(ROOT)}/")


# ─────────────────────────────────────────────────────────────────────────────
# Step 2 – move Jinalaya
# ─────────────────────────────────────────────────────────────────────────────

def move_jinalaya(dry: bool = False) -> None:
    print("\n-- Step 2: move Jinalaya --")
    if not SRC_JINLY.exists():
        print("  Jinalaya not found – already moved?")
        return
    move_tree(SRC_JINLY, RV_JINLY, dry=dry)
    if not dry and not any(SRC_JINLY.iterdir()):
        subprocess.run(["git", "rm", "-r", "--cached", "--ignore-unmatch",
                        str(SRC_JINLY)], cwd=ROOT, capture_output=True)
        SRC_JINLY.rmdir()
        print(f"  removed empty {SRC_JINLY.relative_to(ROOT)}/")
    elif not dry:
        # git rm remaining untracked children from index
        subprocess.run(["git", "rm", "-r", "--cached", "--ignore-unmatch",
                        str(SRC_JINLY)], cwd=ROOT, capture_output=True)


# ─────────────────────────────────────────────────────────────────────────────
# Step 3 – patch path references in source files
# ─────────────────────────────────────────────────────────────────────────────

# Order matters: more-specific first
PATH_REPLACEMENTS: list[tuple[str, str]] = [
    # output sub-folders
    ("RAJAT VILLA/FOOTING DESIGN",        "design-projects/rajat-villa/output/FOOTING DESIGN"),
    ("RAJAT VILLA/LIFT DESIGN",           "design-projects/rajat-villa/output/LIFT DESIGN"),
    ("RAJAT VILLA/STAIRCASE DESIGN",      "design-projects/rajat-villa/output/STAIRCASE DESIGN"),
    ("RAJAT VILLA/SUNSHADE DESIGN",       "design-projects/rajat-villa/output/SUNSHADE DESIGN"),
    ("RAJAT VILLA/SHEAR WALL DESIGN",     "design-projects/rajat-villa/output/SHEAR WALL DESIGN"),
    ("RAJAT VILLA/LINTEL DESIGN",         "design-projects/rajat-villa/output/LINTEL DESIGN"),
    ("RAJAT VILLA/PLINTH BEAM DESIGN",    "design-projects/rajat-villa/output/PLINTH BEAM DESIGN"),
    ("RAJAT VILLA/COLUMN BIAXIAL CHECK",
     "design-projects/rajat-villa/output/COLUMN BIAXIAL CHECK"),
    # specific input files
    ("RAJAT VILLA/project_basis.json",    "design-projects/rajat-villa/input/project_basis.json"),
    ("RAJAT VILLA/RAJAT_FIXED.std",       "design-projects/rajat-villa/input/RAJAT_FIXED.std"),
    ("RAJAT VILLA/RAJAT.std",             "design-projects/rajat-villa/input/RAJAT.std"),
    ("RAJAT VILLA/RAJATFDR.html",         "design-projects/rajat-villa/input/RAJATFDR.html"),
    ("RAJAT VILLA/DETAILED FOOTING DESIGN.html",
     "design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html"),
    # generic folder reference (must come after specific files above)
    ('"RAJAT VILLA"',                     '"design-projects/rajat-villa/input"'),
    ("'RAJAT VILLA'",                     "'design-projects/rajat-villa/input'"),
    # Jinalaya folder
    ('"Jinalaya"',                        '"design-projects/rajat-villa/jinalaya"'),
    ("'Jinalaya'",                        "'design-projects/rajat-villa/jinalaya'"),
    ("Jinalaya/",                         "design-projects/rajat-villa/jinalaya/"),
    ("/ \"Jinalaya\"",                    "/ \"design-projects/rajat-villa/jinalaya\""),
    ("Path(\"Jinalaya\")",                "Path(\"design-projects/rajat-villa/jinalaya\")"),
    ("Path('Jinalaya')",                  "Path('design-projects/rajat-villa/jinalaya')"),
]

# project_paths.py needs a targeted update (default path only)
PROJECT_PATHS_OLD = '_DEFAULT_PROJECT = _REPO_ROOT / "RAJAT VILLA"'
PROJECT_PATHS_NEW = '_DEFAULT_PROJECT = _REPO_ROOT / "design-projects" / "rajat-villa" / "input"'

# AGENTS.md layout section
AGENTS_OLD = ('- Root: `E:\\Rajkumar\\eccentric-footing` '
              '(git: `github.com/CRAJKUMARSINGH/eccentric-footing`, '
              'single branch `main` — `master` retired 2026-12-14)\n'
              '- **Skeleton (restructured 2026-12-13):**')
AGENTS_NEW = ('- Root: `E:\\Rajkumar\\eccentric-footing` '
              '(git: `github.com/CRAJKUMARSINGH/eccentric-footing`, '
              'single branch `main` — `master` retired 2026-12-14)\n'
              '- **Project data:** `design-projects/rajat-villa/input/` (source files), '
              '`design-projects/rajat-villa/output/` (generated deliverables), '
              '`design-projects/rajat-villa/jinalaya/` (design-review engine + data). '
              'Set `STRUDS_PROJECT=design-projects/rajat-villa/input` or pass '
              '`--project` to override.\n'
              '- **Skeleton (restructured 2026-12-13, project-data split 2026-12-21):**')

AGENTS_VILLA_OLD = "- Building data: `RAJAT VILLA"  # partial match, safe
AGENTS_VILLA_NEW = "- Building data: `design-projects/rajat-villa/input/"


def patch_sources(dry: bool = False) -> None:
    print("\n-- Step 3: patch path references --")

    skip = {".venv", "node_modules", "__pycache__", ".git",
            ".hypothesis", ".ruff_cache", "dist", "build",
            "migrate_to_design_projects.py", "RAJAT VILLA"}
    # NOTE: We also skip patching files inside Jinalaya/ at collection time —
    # those files are moving wholesale and self-references need no change.
    skip_dirs_containing = {"Jinalaya"}  # checked separately in the loop below
    JINALAYA_REPLACEMENTS = [r for r in PATH_REPLACEMENTS if "Jinalaya" in r[0]]
    GENERAL_REPLACEMENTS  = [r for r in PATH_REPLACEMENTS if "Jinalaya" not in r[0]]

    # Collect target files
    targets: list[Path] = []
    for ext in ("*.py", "*.md", "*.toml", "*.json", "*.bat", "*.ps1", "Makefile"):
        for f in ROOT.rglob(ext):
            if any(p in f.parts for p in skip):
                continue
            if any(p in f.parts for p in skip_dirs_containing):
                continue
            if f.name in skip:
                continue
            targets.append(f)

    changed = 0
    for path in sorted(targets):
        if dry:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for old, _ in (GENERAL_REPLACEMENTS + JINALAYA_REPLACEMENTS):
                if old in text:
                    print(f"  [dry] would patch {path.relative_to(ROOT).as_posix()}: {old!r}")
                    break
        else:
            if patch_file(path, GENERAL_REPLACEMENTS + JINALAYA_REPLACEMENTS):
                changed += 1

    # project_paths.py targeted patch
    pp = ROOT / "tools" / "project_paths.py"
    if not dry:
        if patch_file(pp, [(PROJECT_PATHS_OLD, PROJECT_PATHS_NEW)]):
            changed += 1
    else:
        text = pp.read_text(encoding="utf-8")
        if PROJECT_PATHS_OLD in text:
            print("  [dry] would patch tools/project_paths.py: default project path")

    # AGENTS.md targeted patches
    agents = ROOT / "AGENTS.md"
    if not dry:
        if patch_file(agents, [
            (AGENTS_OLD, AGENTS_NEW),
            ("- Building data: `RAJAT VILLA\\`",
             "- Building data: `design-projects/rajat-villa/input/`"),
            ("`RAJAT VILLA/`",
             "`design-projects/rajat-villa/input/`"),
        ]):
            changed += 1
    if not dry:
        print(f"  total files patched: {changed}")


# ─────────────────────────────────────────────────────────────────────────────
# Step 4 – move output/runs into design-projects/rajat-villa (optional)
# Per confirmed decision: output/ runs stay at root (pipeline-agnostic).
# ─────────────────────────────────────────────────────────────────────────────
# (No action — output/runs/ stays at root.)


# ─────────────────────────────────────────────────────────────────────────────
# main
# ─────────────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    dry = "--dry-run" in (argv or sys.argv[1:])
    if dry:
        print("=== DRY RUN — no files will be moved or changed ===")
    else:
        print("=== EXECUTING migration ===")

    create_skeleton()
    move_rajat_villa(dry=dry)
    move_jinalaya(dry=dry)
    patch_sources(dry=dry)

    if not dry:
        print("\n-- Step 4: git status summary --")
        r = subprocess.run(["git", "status", "--short"],
                           capture_output=True, text=True, cwd=ROOT)
        lines = r.stdout.splitlines()
        print(f"  {len(lines)} changed paths in git status")
        # show first 20
        for line in lines[:20]:
            print(f"  {line}")
        if len(lines) > 20:
            print(f"  … and {len(lines)-20} more")

        print("\n-- Verify project_paths.py default --")
        pp = ROOT / "tools" / "project_paths.py"
        for line in pp.read_text(encoding="utf-8").splitlines():
            if "_DEFAULT_PROJECT" in line:
                print(f"  {line.strip()}")

        print("\nDone. Review git status, then: git commit -m "
              "'refactor: move project data to design-projects/rajat-villa'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
