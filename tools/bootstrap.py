"""Create .venv and install the dev toolchain. Idempotent unless --force."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"


class BootstrapError(Exception):
    pass


def venv_python(venv=VENV):
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def activate_hint(venv=VENV):
    if os.name == "nt":
        return ".venv\\Scripts\\Activate.ps1"
    return "source .venv/bin/activate"


def build(venv=None, force=False):
    venv = Path(venv) if venv is not None else VENV
    if venv.exists() and not force:
        raise BootstrapError(f"{venv.name}/ already exists — --force to rebuild")
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    py = venv_python(venv)
    if not py.exists():
        raise BootstrapError(f"venv built but {py} is missing")
    subprocess.run([str(py), "-m", "pip", "install", "-q", "--upgrade", "pip"], check=True)
    extras = ["dev", "docs", "collections"]
    if os.name == "nt":
        # Single-user Windows drives the STRUDS desktop app, so the venv needs
        # pywin32/pyautogui/pywinauto/pytesseract — not just the test toolchain.
        extras.append("desktop")
    target = ".[" + ",".join(extras) + "]"
    subprocess.run([str(py), "-m", "pip", "install", "-q", "-e", target], check=True)
    return py


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        build(force="--force" in args)
    except BootstrapError as exc:
        print(f"bootstrap: {exc}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(f"bootstrap: install failed ({exc.returncode})", file=sys.stderr)
        return 1
    print(f"bootstrap: ready\n  {activate_hint()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
