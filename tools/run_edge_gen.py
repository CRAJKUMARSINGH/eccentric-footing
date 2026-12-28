#!/usr/bin/env python3
"""Run the edge-footing generator as a subprocess; tee output to a file."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    r = subprocess.run(
        [sys.executable, "scripts/generate_edge_footing_designs.py"],
        capture_output=True, text=True, cwd=str(ROOT),
        encoding="utf-8", errors="replace"
    )
    Path(ROOT / "tools" / "gen_edge_out.txt").write_text(
        (r.stdout or "") + "\n--- stderr ---\n" + (r.stderr or ""), encoding="utf-8")
    print("exit", r.returncode)
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
