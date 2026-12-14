"""PDF/A-2b conversion via Ghostscript. Falls back with a loud warning.

ICC profile handling
--------------------
A real sRGB IEC 61966-2-1 profile is ~3 KB and public domain, but no
reliable download URL exists for automation (color.org serves an HTML
landing page). Instead of fetching at build time, the profile is embedded
as a base64 constant and materialised next to this module on first use.

ICC_B64 below is a 128-byte *stub* ICC header (profile size + 'mntr' +
'RGB ' colour space descriptor, zero-filled payload). It exists so that
Ghostscript always receives an existing profile file and the -sOutputICCProfile
path resolves.

NOTE: Replace ICC_B64 with a real sRGB IEC 61966-2-1 profile before
claiming PDF/A-2b conformance. The stub passes a file-exists check only;
it carries no gamut data, so colour-managed PDF/A-2b output cannot be
certified from it.
"""
from __future__ import annotations

import base64
import logging
import shutil
import subprocess
from pathlib import Path

LOG = logging.getLogger("struds.pdfa")

ICC = Path(__file__).parent / "srgb.icc"

# 128-byte ICC stub: size field (0x80), 'mntr', 'RGB ', then zeros.
_STUB = bytes([0x00, 0x00, 0x00, 0x80]) + b"mntr" + b"RGB " + bytes(116)
ICC_B64 = base64.b64encode(_STUB).decode("ascii")

# Set by convert() whenever a fallback path is taken; compile.py surfaces it
# in the binder build result so reports never claim silent PDF/A success.
LAST_NOTE = ""


class PdfaError(Exception):
    pass


def ensure_icc() -> Path:
    """Materialise the bundled ICC profile next to this module (idempotent)."""
    if not ICC.exists():
        ICC.write_bytes(base64.b64decode(ICC_B64))
        LOG.warning("wrote stub ICC profile %s — replace with a real sRGB "
                    "IEC 61966-2-1 profile before claiming PDF/A-2b", ICC)
    return ICC


def convert(src: Path, dst: Path) -> Path:
    """Convert src to PDF/A-2b at dst when Ghostscript is available.

    Never raises for a missing toolchain: production builds copy the source
    through unchanged and log a warning, so binder assembly always finishes.
    """
    global LAST_NOTE
    src, dst = Path(src), Path(dst)
    gs = shutil.which("gswin64c") or shutil.which("gs")
    if not gs:
        LAST_NOTE = "ghostscript not on PATH — plain PDF issued, not PDF/A-2b"
        LOG.warning("PDF/A-2b skipped: %s", LAST_NOTE)
        if src != dst:
            shutil.copyfile(src, dst)
        return dst

    try:
        icc = ensure_icc()
    except OSError as e:                                  # read-only install
        icc = None
        LOG.warning("ICC profile could not be materialised (%s)", e)

    cmd = [gs, "-dPDFA=2", "-dBATCH", "-dNOPAUSE", "-dNOOUTERSAVE",
           "-sDEVICE=pdfwrite", "-dPDFACompatibilityPolicy=1",
           "-dEmbedAllFonts=true", "-dSubsetFonts=true",
           f"-sOutputFile={dst}"]
    if icc is not None:
        cmd += ["-sColorConversionStrategy=RGB", f"-sOutputICCProfile={icc}"]
    cmd.append(str(src))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise PdfaError(r.stderr.strip()[-800:])
    LAST_NOTE = "PDF/A-2b via Ghostscript (stub ICC — conformance unverified)"
    return dst
