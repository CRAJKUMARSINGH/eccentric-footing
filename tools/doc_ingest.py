"""Self-sufficient document ingestion for this repository.

This module lets any agent read drawings, scanned plans, PDFs and images
without depending on a specific external service. It is intentionally
dependency-light: at import time it only touches the Python standard library
plus libraries already present in this environment (Pillow, PyMuPDF). Optional
OCR engines are imported lazily inside functions, so a missing engine never
breaks ``import tools.doc_ingest``.

OCR engine cascade (``ocr_image``)
----------------------------------
1. ``pytesseract``  -- used first when both the Python package and a Tesseract
   binary are installed. Optional::

       pip install pytesseract        # plus a Tesseract binary on PATH

2. ``easyocr``      -- used next when installed (pure pip, downloads models on
   first use::

       pip install easyocr

3. ``windows_ocr``  -- always-available fallback on Windows 10/11. Uses the
   built-in ``Windows.Media.Ocr`` WinRT engine via a generated PowerShell
   script. No extra installation; requires an installed OCR language pack.

If *every* engine is unavailable, ``ocr_image`` raises ``RuntimeError`` with an
actionable message rather than returning an empty string.

Public API
----------
``pdf_text(path)`` / ``pdf_pages(path)``
    Extract embedded text from a PDF (no OCR).
``render_pdf_page(path, page=0, zoom=2.0)``
    Render a PDF page to a Pillow image (for OCR of scanned PDFs).
``ocr_image(img_or_path)``
    OCR a Pillow image or image path through the cascade above.
``windows_ocr(path)``
    OCR through the built-in Windows OCR engine.
``image_text(path)``
    OCR an image file, upscaling small images first.
``read_any(path)``
    Dispatch by suffix: PDF / image / text.
``ingest_dir(directory, globs=None)``
    Walk a directory and return ``{relative_filename: text}``.

CLI
---
::

    python tools/doc_ingest.py <path> [<path> ...]
    python tools/doc_ingest.py --dir <folder> [--glob '*.pdf' ...]
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
from collections.abc import Iterable
from pathlib import Path

with warnings.catch_warnings():
    # PyMuPDF emits a FutureWarning on ``import fitz``; keep the CLI quiet.
    warnings.simplefilter("ignore", FutureWarning)
    import fitz  # PyMuPDF

from PIL import Image

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

IMAGE_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
}

# Default globs used by ``ingest_dir`` when none are supplied.
DEFAULT_GLOBS: tuple[str, ...] = (
    "*.pdf",
    "*.png",
    "*.jpg",
    "*.jpeg",
    "*.gif",
    "*.webp",
    "*.bmp",
    "*.tif",
    "*.tiff",
    "*.txt",
)

# A PDF page with fewer than this many non-space characters is treated as
# scanned/image-only and routed to OCR.
_MIN_PDF_TEXT_CHARS = 16

# Zoom used when rendering PDF pages purely for OCR.
_OCR_PDF_ZOOM = 3.0

# Image upscaling targets for OCR (min side raised, overall size capped).
_OCR_MIN_SIDE = 1200
_OCR_MAX_SIDE = 4500

# Control characters to strip from OCR output (keep TAB/LF/CR). \x0c is the
# form-feed that produced the earlier empty 1-byte plan.txt.
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

# Cached easyocr reader (heavy to build).
_EASYOCR_READER = None


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _clean(text: str) -> str:
    """Strip control characters and surrounding whitespace."""
    if not text:
        return ""
    return _CTRL_RE.sub("", text).strip()


def _non_space_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text or ""))


def _load_image(src: Image.Image | str | Path) -> Image.Image:
    """Return a Pillow ``Image`` from a PIL image or a file path."""
    if isinstance(src, Image.Image):
        return src
    return Image.open(str(src))


def _prepare_image(img: Image.Image) -> Image.Image:
    """Upscale small images (and lightly cap huge ones) to help OCR.

    Small footprint plans are the common failure case -- text is only a few
    pixels tall. LANCZOS upscaling to a minimum side length gives the OCR
    engine enough resolution.
    """
    w, h = img.size
    if w <= 0 or h <= 0:
        return img
    scale = 1.0
    shorter = min(w, h)
    if shorter < _OCR_MIN_SIDE:
        scale = _OCR_MIN_SIDE / shorter
    if max(w, h) * scale > _OCR_MAX_SIDE:
        scale = _OCR_MAX_SIDE / max(w, h)
    if abs(scale - 1.0) < 1e-6:
        return img
    new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    return img.resize(new_size, Image.LANCZOS)


# --------------------------------------------------------------------------- #
# PDF
# --------------------------------------------------------------------------- #


def pdf_pages(path: str | Path) -> list[str]:
    """Return the embedded text of each PDF page as a list of strings."""
    with fitz.open(str(path)) as doc:
        return [page.get_text() for page in doc]


def pdf_text(path: str | Path) -> str:
    """Return all embedded PDF text joined by newlines (no OCR)."""
    return "\n".join(pdf_pages(path))


def render_pdf_page(path: str | Path, page: int = 0, zoom: float = 2.0) -> Image.Image:
    """Render a single PDF page to a Pillow RGB image.

    ``zoom`` is the PyMuPDF scale factor relative to the default 72 dpi.
    """
    with fitz.open(str(path)) as doc:
        pdf_page = doc.load_page(page)
        pix = pdf_page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _pdf_page_sizes(path: str | Path) -> list[tuple[float, float]]:
    with fitz.open(str(path)) as doc:
        return [(page.rect.width, page.rect.height) for page in doc]


def _ocr_render_zoom(page_size: tuple[float, float]) -> float:
    """Pick an OCR render zoom so the rendered page reaches OCR resolution.

    Small pages (a low-res plan) get magnified so text is legible; large pages
    (e.g. A0) are not blown past the Windows OCR image-size limit.
    """
    w, h = page_size
    if w <= 0 or h <= 0:
        return _OCR_PDF_ZOOM
    shorter, longer = min(w, h), max(w, h)
    zoom = _OCR_MIN_SIDE / shorter
    if longer * zoom > _OCR_MAX_SIDE:
        zoom = _OCR_MAX_SIDE / longer
    return max(1.0, zoom)


# --------------------------------------------------------------------------- #
# Windows OCR (WinRT via PowerShell 5)
# --------------------------------------------------------------------------- #

_WINDOWS_OCR_PS = (
    r"""param([string]$Path)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Foundation, ContentType=WindowsRuntime]
function Await($op, $type) {
  $m = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { """
    r"""$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and """
    r"""$_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } """
    r"""| Select-Object -First 1
  $g = $m.MakeGenericMethod($type)
  $task = $g.Invoke($null, @($op))
  $task.Wait()
  return $task.Result
}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) """
    r"""([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) """
    r"""([Windows.Storage.Streams.IRandomAccessStream])
$dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) """
    r"""([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage("""
    r"""(New-Object Windows.Globalization.Language 'en')) }
if ($null -eq $engine) { throw 'No Windows OCR engine available for the user profile languages.' }
$res = Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
Write-Output $res.Text
"""
)


def _find_powershell() -> str:
    """Locate ``powershell.exe`` (Windows PowerShell 5)."""
    for name in ("powershell.exe", "powershell"):
        found = shutil.which(name)
        if found:
            return found
    default = Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")
    if default.is_file():
        return str(default)
    raise FileNotFoundError(
        "powershell.exe not found; the Windows OCR fallback needs Windows PowerShell 5."
    )


def windows_ocr(path: str | Path | Image.Image, timeout: int = 180) -> str:
    """OCR an image using the built-in Windows (WinRT) OCR engine.

    ``path`` may be a file path or a Pillow image. The image is upscaled first
    to help the engine, written to a temporary PNG and passed to a generated
    PowerShell script. Returns cleaned text (control characters removed).
    """
    exe = _find_powershell()

    # Normalise the input to a temporary, OCR-ready PNG on disk.
    tmp_png: Path | None = None
    src = _load_image(path)
    prepared = _prepare_image(src.convert("RGB"))
    fd, name = tempfile.mkstemp(suffix=".png", prefix="doc_ingest_")
    tmp_png = Path(name)
    try:
        with open(fd, "wb") as fh:
            prepared.save(fh, format="PNG")
        text = _run_windows_ocr(exe, tmp_png, timeout=timeout)
    finally:
        if tmp_png is not None:
            try:
                tmp_png.unlink()
            except OSError:
                pass
    return text


def _run_windows_ocr(exe: str, image_path: Path, timeout: int = 180) -> str:
    """Run the generated PowerShell OCR script against ``image_path``."""
    fd, script_name = tempfile.mkstemp(suffix=".ps1", prefix="doc_ingest_ocr_")
    script_path = Path(script_name)
    try:
        with open(fd, "w", encoding="utf-8-sig") as fh:
            fh.write(_WINDOWS_OCR_PS)
        cmd = [
            exe,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
            "-Path",
            str(image_path),
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    finally:
        try:
            script_path.unlink()
        except OSError:
            pass

    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode != 0:
        raise RuntimeError(
            f"Windows OCR failed (exit {proc.returncode}): {stderr.strip()}"
        )
    return _clean(stdout)


# --------------------------------------------------------------------------- #
# OCR cascade
# --------------------------------------------------------------------------- #


def ocr_image(img_or_path: str | Path | Image.Image) -> str:
    """OCR a Pillow image or image path through the engine cascade.

    Order: pytesseract -> easyocr -> Windows OCR. Raises ``RuntimeError`` only
    when every engine is unavailable/failed.
    """
    img = _load_image(img_or_path)
    reasons: list[str] = []

    # 1. pytesseract (optional).
    try:
        import pytesseract  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on environment
        reasons.append(f"pytesseract unavailable ({exc})")
    else:
        try:
            text = _clean(pytesseract.image_to_string(img))
            if text:
                return text
            reasons.append("pytesseract returned no text")
        except Exception as exc:  # pragma: no cover - depends on environment
            reasons.append(f"pytesseract failed ({exc})")

    # 2. easyocr (optional).
    try:
        import easyocr  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on environment
        reasons.append(f"easyocr unavailable ({exc})")
    else:
        try:
            global _EASYOCR_READER
            if _EASYOCR_READER is None:
                _EASYOCR_READER = easyocr.Reader(["en"], gpu=False, verbose=False)
            import numpy as _np

            arr = _np.array(img.convert("RGB"))
            result = _EASYOCR_READER.readtext(arr, detail=0, paragraph=True)
            text = _clean("\n".join(result))
            if text:
                return text
            reasons.append("easyocr returned no text")
        except Exception as exc:  # pragma: no cover - depends on environment
            reasons.append(f"easyocr failed ({exc})")

    # 3. Windows OCR (built in on Windows 10/11).
    try:
        return windows_ocr(img)
    except Exception as exc:
        reasons.append(f"windows_ocr failed ({exc})")

    raise RuntimeError(
        "No OCR engine produced text. Details: "
        + "; ".join(reasons)
        + ". Install a fallback engine: 'pip install pytesseract' (plus a "
        "Tesseract binary on PATH) or 'pip install easyocr'; otherwise ensure "
        "the Windows OCR language pack is installed."
    )


def image_text(path: str | Path) -> str:
    """OCR an image file, upscaling small images first."""
    img = _load_image(path)
    return ocr_image(_prepare_image(img))


# --------------------------------------------------------------------------- #
# Text files
# --------------------------------------------------------------------------- #


def _read_text_file(path: str | Path) -> str:
    """Decode a text file, trying several encodings and reporting its size."""
    p = Path(path)
    data = p.read_bytes()
    print(f"[doc_ingest] {p.name}: {len(data)} bytes", file=sys.stderr)
    for enc in ("utf-8", "utf-16", "cp1252", "windows-1252"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return data.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- #
# Dispatch
# --------------------------------------------------------------------------- #


def read_any(path: str | Path) -> str:
    """Read any supported file, dispatching on the filename suffix.

    ``.pdf`` -> embedded text when non-trivial, else rendered-page OCR.
    images  -> :func:`image_text`.
    ``.txt`` -> decoded text (utf-8/utf-16/cp1252/windows-1252).
    other   -> try as image, then as text.
    """
    p = Path(path)
    suffix = p.suffix.lower()

    if suffix == ".pdf":
        text = pdf_text(p)
        if _non_space_len(text) >= _MIN_PDF_TEXT_CHARS:
            return text
        # Scanned / image-only PDF: OCR each rendered page at a zoom chosen so
        # the raster is large enough to read but within OCR image limits.
        chunks: list[str] = []
        for index, size in enumerate(_pdf_page_sizes(p)):
            zoom = _ocr_render_zoom(size)
            img = render_pdf_page(p, page=index, zoom=zoom)
            chunks.append(ocr_image(img))
        return "\n".join(chunks)

    if suffix in IMAGE_SUFFIXES:
        return image_text(p)

    if suffix in {".txt", ".text"}:
        return _read_text_file(p)

    # Unknown suffix: try image first, fall back to text.
    try:
        return image_text(p)
    except Exception:
        return _read_text_file(p)


def ingest_dir(
    directory: str | Path,
    globs: Iterable[str] | None = None,
) -> dict[str, str]:
    """Walk ``directory`` and return ``{relative_filename: extracted text}``.

    ``globs`` limits the walk (defaults to :data:`DEFAULT_GLOBS`). Files that
    fail are recorded with an ``"<error: ...>"`` value rather than aborting.
    """
    root = Path(directory)
    patterns = list(globs) if globs else list(DEFAULT_GLOBS)
    result: dict[str, str] = {}
    seen: set[Path] = set()
    for pattern in patterns:
        for p in sorted(root.rglob(pattern)):
            if p in seen or not p.is_file():
                continue
            seen.add(p)
            key = p.relative_to(root).as_posix()
            try:
                result[key] = read_any(p)
            except Exception as exc:
                result[key] = f"<error: {exc}>"
    return result


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _print_file(name: str, text: str) -> None:
    print(f"\n===== {name} =====")
    print(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="doc_ingest",
        description="Read drawings/PDFs/images/text into plain text.",
    )
    parser.add_argument("paths", nargs="*", help="files to read")
    parser.add_argument(
        "--dir",
        dest="directory",
        default=None,
        help="walk this directory and read every matching file",
    )
    parser.add_argument(
        "--glob",
        dest="globs",
        action="append",
        default=None,
        help="glob for --dir (repeatable); default: common doc/image types",
    )
    args = parser.parse_args(argv)

    if not args.paths and not args.directory:
        parser.error("provide at least one path or --dir <folder>")

    if args.directory:
        for name, text in ingest_dir(args.directory, args.globs).items():
            _print_file(name, text)

    for path in args.paths:
        try:
            text = read_any(path)
        except Exception as exc:
            print(f"##### {path}  [ERROR: {exc}]", file=sys.stderr)
            continue
        _print_file(path, text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
