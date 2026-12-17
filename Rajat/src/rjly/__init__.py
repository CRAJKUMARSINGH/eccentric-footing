"""rjly — RAJAT VILLA footing review / revision package.

Jinalaya's ``jinly`` scaffold (``CODE-JUNCTION/ven.txt``) applied to the RAJAT
VILLA eccentric-footing job: frozen sources, an IR built from the parsed
STRUDS schedule, a footing-domain rule battery and a fail-closed verdict.

Revision stems follow STRUDS 8.3 short-name norms: ``RAJT0`` = the existing
(submitted) footing package, ``RAJT1``, ``RAJT2`` … = strictly monotonic
revisions.  Hand renaming is a defect; use ``rjly.version``.
"""
from . import version  # noqa: F401

__all__ = ["version"]
