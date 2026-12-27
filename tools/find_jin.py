#!/usr/bin/env python3
"""Find every jin* file/folder in the repo and classify it."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', '.venv', 'node_modules', '__pycache__', '.ruff_cache', '.hypothesis'}


def main():
    hits = []
    for item in ROOT.rglob('*'):
        if any(p in item.parts for p in SKIP):
            continue
        if item.name.lower().startswith('jin'):
            rel = item.relative_to(ROOT).as_posix()
            kind = 'DIR' if item.is_dir() else 'FILE'
            # Classify location
            parts = item.relative_to(ROOT).parts
            location = parts[0] if len(parts) > 1 else '<root>'
            hits.append((location, kind, rel))

    hits.sort()
    print(f"{'LOCATION':<30} {'KIND':<5} PATH")
    print('-' * 80)
    for loc, kind, path in hits:
        print(f"{loc:<30} {kind:<5} {path}")
    print(f"\n--- {len(hits)} jin* items total ---")

    # Separate: which are at ROOT level (not inside design-projects or Jinalaya)?
    root_level = [(loc, kind, path) for loc, kind, path in hits
                  if loc not in ('design-projects',
                                 'design-projects/rajat-villa/jinalaya', '.kiro')
                  and not path.startswith('design-projects/')
                  and not path.startswith('design-projects/rajat-villa/jinalaya/')]
    if root_level:
        print("\nROOT-LEVEL jin* (not inside design-projects/"
              " or design-projects/rajat-villa/jinalaya/):")
        for _loc, kind, path in root_level:
            print(f"  {kind:<5} {path}")


if __name__ == "__main__":
    main()
