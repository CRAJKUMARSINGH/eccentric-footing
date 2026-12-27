"""List jin* files outside the project/archive folders."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', '.venv', 'node_modules', '__pycache__', '.ruff_cache',
        'design-projects', 'JINLY', 'design-projects/rajat-villa/jinalaya',
        'CODE-JUNCTION', '.hypothesis'}


def main():
    hits = []
    for f in ROOT.rglob('*'):
        if any(p in f.parts for p in SKIP):
            continue
        if f.name.lower().startswith('jin') and not f.is_dir():
            hits.append(f.relative_to(ROOT).as_posix())
    hits.sort()
    for h in hits:
        print(h)
    print(f'--- {len(hits)} jin* files outside project/archive folders ---')


if __name__ == "__main__":
    main()
