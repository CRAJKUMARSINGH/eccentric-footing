"""Cast-in anchors. Plate-edge capacity only (see AUDIT-PACK).

GENERATED from anchors.csv — do not edit. Regenerate with
`python -m tools.gen_peb_sections`; `gate_peb` P02 fails while this file is stale.

source-sha256: 080d9e9f6c8ad4a39ed88e76c1866d7e4fad78c7f249c2dc7574d118fbf55d79
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Anchor:
    designation: str
    d_mm: float
    hef_mm: float
    capacity_shear_kn: float
    capacity_tension_kn: float
    source: str
    page: str
    verified: bool


ANCHORS: dict[str, Anchor] = {
    'M16': Anchor(designation='M16', d_mm=16.0, hef_mm=80.0, capacity_shear_kn=41.0, capacity_tension_kn=49.0,
        source='IS800 Table 5', page='131',
        verified=False),
    'M20': Anchor(designation='M20', d_mm=20.0, hef_mm=100.0, capacity_shear_kn=64.0, capacity_tension_kn=76.0,
        source='IS800 Table 5', page='131',
        verified=False),
    'M24': Anchor(designation='M24', d_mm=24.0, hef_mm=120.0, capacity_shear_kn=92.0, capacity_tension_kn=110.0,
        source='IS800 Table 5', page='131',
        verified=False),}


def get(designation: str) -> Anchor:
    try:
        return ANCHORS[designation]
    except KeyError:
        raise KeyError(
            f"{designation!r} not in the library — see peb/anchors.csv"
        ) from None


def unverified() -> frozenset[str]:
    return frozenset(k for k, v in ANCHORS.items() if not v.verified)
