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

    Accepts two calling conventions:

    * ``CodeViolation(clause, detail)``  — packaged-engine style; sets
      ``self.clause`` and ``self.detail``.
    * ``CodeViolation(why, field=None, result=None)``  — original canonical
      style; ``self.result`` carries the last ``_check`` dict.

    Both are ``BdError`` subclasses and therefore catchable as ``StrudsError``.
    """

    def __init__(
        self,
        clause_or_why: str,
        detail_or_field: str | None = None,
        result: dict | None = None,
    ) -> None:
        # Distinguish the two conventions: if ``result`` is supplied or
        # ``detail_or_field`` is None / looks like a field name (not a full
        # human sentence), use canonical style; otherwise treat as
        # CodeViolation(clause, detail).
        if result is not None:
            # canonical style: (why, field, result)
            self.clause: str | None = None
            self.detail: str | None = None
            self.result = result
            super().__init__(clause_or_why, detail_or_field)
        else:
            # packaged style: (clause, detail)
            self.clause = clause_or_why
            self.detail = detail_or_field or ""
            self.result = None
            msg = f"[{self.clause}] {self.detail}" if self.detail else clause_or_why
            # call BdError.__init__ directly to avoid field-prefixed format
            self.why = msg
            self.field = None
            Exception.__init__(self, msg)


class InteropError(BdError):
    """STAAD, DXF or workbook read/write failure."""
