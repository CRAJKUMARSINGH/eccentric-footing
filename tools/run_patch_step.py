#!/usr/bin/env python3
"""Run only Step 3 (patch) and project_paths.py default update."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    # Import the migration module's patch function
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "migrate", ROOT / "tools" / "migrate_to_design_projects.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # Run the patch step
    mod.patch_sources(dry=False)

    # Update project_paths.py default separately (the migrate script already has logic for it)
    pp = ROOT / "tools" / "project_paths.py"
    old = '_DEFAULT_PROJECT = _REPO_ROOT / "design-projects/rajat-villa/input"'
    new = '_DEFAULT_PROJECT = _REPO_ROOT / "design-projects" / "rajat-villa" / "input"'
    text = pp.read_text(encoding="utf-8")
    if old in text:
        pp.write_text(text.replace(old, new), encoding="utf-8")
        print("  project_paths.py default updated")
    elif "design-projects" in text:
        print("  project_paths.py already updated")
    else:
        print("  WARNING: expected string not found in project_paths.py")

    print("\nDone.")


if __name__ == "__main__":
    main()
