"""PDF/A-2b conversion via Ghostscript. Falls back with a loud warning."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ICC = Path(__file__).parent / "srgb.icc"


class PdfaError(Exception):
    pass


def convert(src: Path, dst: Path) -> Path:
    gs = shutil.which("gswin64c") or shutil.which("gs")
    if not gs:
        raise PdfaError("ghostscript not on PATH — install or run with pdfa=off")
    cmd = [gs, "-dPDFA=2", "-dBATCH", "-dNOPAUSE", "-dNOOUTERSAVE", "-sDEVICE=pdfwrite",
           "-dPDFACompatibilityPolicy=1", "-dEmbedAllFonts=true", "-dSubsetFonts=true",
           f"-sOutputFile={dst}"]
    if ICC.exists():
        cmd += ["-sColorConversionStrategy=RGB", f"-sOutputICCProfile={ICC}"]
    cmd.append(str(src))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise PdfaError(r.stderr.strip()[-800:])
    return dst