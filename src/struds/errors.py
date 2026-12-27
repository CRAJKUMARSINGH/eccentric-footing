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


# ``StrudsError`` is an alias for ``BdError``.  The packaged engine uses this
# name so both import paths satisfy the same interface.
StrudsError = BdError


class InputError(BdError, ValueError):
    """A value that cannot be designed with."""


class GeometryError(InputError):
    """Dimensions that do not close."""


class CodeViolation(BdError):
    """IS 456 rejects the result, or the search ran out of room.

    Carries the last ``_check`` result in ``.result`` so the caller can report
    what was tried rather than only that it failed.  ``.clause`` and ``.detail``
    mirror the packaged-engine convention ``CodeViolation(clause, detail)`` so
    both call styles stay interchangeable and catchable as ``StrudsError``.
    """

    def __init__(self, why: str, field: str | None = None, result: dict | None = None) -> None:
        self.clause = why
        self.detail = field or ""
        self.result = result
        super().__init__(why, field)


class InteropError(BdError):
    """STAAD, DXF or workbook read/write failure."""
