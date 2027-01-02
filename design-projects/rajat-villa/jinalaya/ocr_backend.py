#!/usr/bin/env python3
"""OCR backend abstraction — PyWinRT (preferred) or Tesseract.

Windows OCR uses the PyWinRT projections listed in the ``desktop`` optional
extra; no separate OCR binary is needed. Tesseract needs the system binary and
``pytesseract``; both live in the ``plan`` extra.

``Windows.Media.Ocr`` exposes no per-word confidence; do not fake one.
Confidence comes from the dual-pass cross-check in ``plan_intake``.
"""
from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Word:
    text: str
    box: tuple[int, int, int, int]  # x0, y0, x1, y1 in pixels
    line: int                       # grouping key, engine-assigned


class NoBackend(RuntimeError):
    """Neither WinRT nor Tesseract is available.

    Install one of:
      Windows (preferred): ``python -m pip install -e ".[desktop]"``
      Any platform:        ``pip install pytesseract`` + Tesseract binary
    """


_WINRT_MODULES = (
    "winrt.windows.media.ocr",
    "winrt.windows.globalization",
    "winrt.windows.storage.streams",
    "winrt.windows.graphics.imaging",
)


def winrt_available() -> bool:
    """True when every PyWinRT namespace used by the OCR path is importable."""
    if sys.platform != "win32":
        return False
    try:
        for module_name in _WINRT_MODULES:
            importlib.import_module(module_name)
        return True
    except (ImportError, OSError):
        return False


def tesseract_available() -> bool:
    """True if pytesseract and the Tesseract binary are present."""
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:  # noqa: BLE001
        return False


def pick() -> str:
    """Return ``'winrt'`` or ``'tesseract'``, else raise ``NoBackend``."""
    if winrt_available():
        return "winrt"
    if tesseract_available():
        return "tesseract"
    raise NoBackend(
        "No OCR backend available. "
        "Windows: install the project desktop extra (PyWinRT). "
        "Any platform: pip install pytesseract + install Tesseract binary."
    )


def _ocr_winrt(png: Path, lang: str = "en") -> list[Word]:
    """OCR via Windows.Media.Ocr (PyWinRT). No per-word confidence."""
    import asyncio

    ocr = importlib.import_module("winrt.windows.media.ocr")
    glob = importlib.import_module("winrt.windows.globalization")
    streams = importlib.import_module("winrt.windows.storage.streams")
    imaging = importlib.import_module("winrt.windows.graphics.imaging")

    async def _run():
        language = glob.Language(lang)
        engine = ocr.OcrEngine.try_create_from_language(language)
        if engine is None:
            engine = ocr.OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            raise NoBackend(f"WinRT: no OCR engine for language '{lang}'")

        with open(png, "rb") as fh:
            data = fh.read()
        buf = streams.InMemoryRandomAccessStream()
        writer = streams.DataWriter(buf)
        writer.write_bytes(list(data))
        await writer.store_async()
        buf.seek(0)
        decoder = await imaging.BitmapDecoder.create_async(buf)
        bitmap = await decoder.get_software_bitmap_async()
        result = await engine.recognize_async(bitmap)

        words = []
        line_idx = 0
        for line in result.lines:
            for word in line.words:
                r = word.bounding_rect
                words.append(Word(
                    text=word.text,
                    box=(int(r.x), int(r.y), int(r.x + r.width), int(r.y + r.height)),
                    line=line_idx,
                ))
            line_idx += 1
        return words

    return asyncio.run(_run())


def _ocr_tesseract(png: Path, lang: str = "en") -> list[Word]:
    """OCR via Tesseract + pytesseract."""
    import pytesseract
    from PIL import Image

    img = Image.open(png)
    tess_lang = "eng" if lang == "en" else lang
    config = "--psm 6 -c tessedit_char_whitelist=0123456789.xX-/+KLMNSØ"
    data = pytesseract.image_to_data(img, lang=tess_lang, config=config,
                                     output_type=pytesseract.Output.DICT)
    words = []
    for i, text in enumerate(data["text"]):
        text = text.strip()
        if not text:
            continue
        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        words.append(Word(text=text, box=(x, y, x + w, y + h), line=data["line_num"][i]))
    return words


def ocr(png: Path, lang: str = "en") -> list[Word]:
    """OCR ``png`` and return words. Picks the best available backend."""
    backend = pick()
    if backend == "winrt":
        return _ocr_winrt(png, lang)
    return _ocr_tesseract(png, lang)
