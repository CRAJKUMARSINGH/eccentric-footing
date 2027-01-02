"""Pin the solver binary hash into solver_pins.json.

Usage:
  python tools/pin_solver.py strudwin.exe            # pin by name/path
  python tools/pin_solver.py --all                   # pin every resolved exe
  python tools/pin_solver.py --verify                # check pins match
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import struds_preflight as pf

REPO_ROOT = Path(os.environ.get("ECC_REPO_ROOT") or Path(__file__).resolve().parents[1]).resolve()
PINS = Path(os.environ.get("STRUDS_PIN_FILE") or REPO_ROOT / "solver_pins.json")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pin(exe: Path, name: str | None = None) -> dict:
    return {"name": name or exe.name, "path": str(exe), "sha256": _sha256(exe),
            "size": exe.stat().st_size, "pinned_at": __import__("time")
            .strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("exe", nargs="?", type=Path)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--file", type=Path, default=PINS)
    args = ap.parse_args(argv)

    pins = {}
    if args.file.exists():
        pins = json.loads(args.file.read_text(encoding="utf-8"))

    if args.verify:
        bad = []
        for name, meta in pins.items():
            p = Path(meta.get("path", name))
            if not p.is_file() or _sha256(p) != meta.get("sha256"):
                bad.append(name)
        for name in bad:
            print(f"PIN MISMATCH: {name}")
        return 1 if bad else 0

    if args.all:
        exe, _ = pf.resolve_exe(None)
        if exe is None:
            print("no solver exe resolved", file=sys.stderr)
            return 1
        pins[exe.name] = pin(exe)
    elif args.exe:
        pins[args.exe.name] = pin(args.exe)
    else:
        ap.error("give an exe path or --all/--verify")

    args.file.write_text(json.dumps(pins, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    print(f"wrote {args.file}: {sorted(pins)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
