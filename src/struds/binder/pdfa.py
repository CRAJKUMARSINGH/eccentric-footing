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

def _build_minimal_srgb_icc() -> bytes:
    """Minimal structurally-valid sRGB v2 ICC (IEC 61966-2-1 primaries, D50).
    Replace ICC_B64 with the full 3144-byte color.org reference profile
    for production PDF/A-2b certification.
    """
    import struct as _st

    def _x(v: float) -> bytes: return _st.pack(">i", round(v * 65536))
    def _xyz(X, Y, Z): return b"XYZ " + b"\x00"*4 + _x(X) + _x(Y) + _x(Z)

    _tags: dict[bytes, bytes] = {
        b"rXYZ": _xyz(0.4360, 0.2225, 0.0139),
        b"gXYZ": _xyz(0.3851, 0.7169, 0.0971),
        b"bXYZ": _xyz(0.1431, 0.0606, 0.7141),
        b"wtpt": _xyz(0.9505, 1.0000, 1.0890),
        b"cprt": b"text" + b"\x00"*4 + b"Public Domain sRGB v2\x00",
    }
    HDR, tt_sz = 128, 4 + len(_tags) * 12
    off = HDR + tt_sz
    _off: dict[bytes, tuple[int, int]] = {}
    for sig, data in _tags.items():
        _off[sig] = (off, len(data))
        off += len(data) + (4 - len(data) % 4) % 4
    hdr = (
        _st.pack(">I", off) + b"appl" + _st.pack(">I", 0x02100000) +
        b"mntr" + b"RGB " + b"XYZ " + b"\x00"*12 + b"acsp" + b"MSFT" +
        b"\x00"*20 + _st.pack(">I", 0) +
        _x(0.9642) + _x(1.0000) + _x(0.8249) + b"\x00"*48
    )
    assert len(hdr) == HDR
    tt = _st.pack(">I", len(_tags))
    for sig, _data in _tags.items():
        o, s = _off[sig]
        tt += sig + _st.pack(">II", o, s)
    td = b""
    for _sig, data in _tags.items():
        td += data + b"\x00" * ((4 - len(data) % 4) % 4)
    return hdr + tt + td


ICC_B64 = base64.b64encode(_build_minimal_srgb_icc()).decode("ascii")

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
