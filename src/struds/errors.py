#!/usr/bin/env python3
"""Error tree. Everything raised on purpose derives from ``BdError``.

``InputError`` means the caller gave something impossible. ``CodeViolation``
means the input was fine and IS 456 rejected the result — the caller may retry
with a different geometry. ``InteropError`` is file or bridge trouble.
"""
from __future__ import annotations


class BdError(Exception):
    """Base for every deliberate raise in the package."""

    def __init__(self, why: str, field: str | None = None) -> None:
        self.why = why
        self.field = field
        super().__init__(f"{field}: {why}" if field else why)


class InputError(BdError, ValueError):
    """A value that cannot be designed with."""


class GeometryError(InputError):
    """Dimensions that do not close."""


class CodeViolation(BdError):
    """IS 456 rejects the result. Retryable with new geometry."""


class InteropError(BdError):
    """STAAD, DXF or workbook read/write failure."""
