"""Find files still referencing the old ``JINLY/`` root path."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', '.venv', 'node_modules', '__pycache__', 'design-projects', '.ruff_cache'}


def main():
    hits = []
    for f in ROOT.rglob('*'):
        if f.is_dir():
            continue
        if any(p in f.parts for p in SKIP):
            continue
        try:
            t = f.read_text(encoding='utf-8', errors='replace')
        except Exception:
            continue
        if '"JINLY"' in t or "'JINLY'" in t:
            hits.append((f.relative_to(ROOT).as_posix(), 'JINLY string'))
        elif 'JINLY/' in t and 'design-projects' not in t:
            hits.append((f.relative_to(ROOT).as_posix(), 'JINLY/ path'))

    for path, reason in sorted(hits):
        print(f"{reason:20s}  {path}")
    print(f"--- {len(hits)} files ---")


if __name__ == "__main__":
    main()
