"""IS 800 rolled sections. Mill dimensions, not design values.

GENERATED from sections_is800.csv — do not edit. Regenerate with
`python -m tools.gen_peb_sections`; `gate_peb` P02 fails while this file is stale.

source-sha256: 1edf8a057857abfb2310f583ff63ae0a523a8d1887b08da62e0752d395b8bd77
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Section:
    designation: str
    b_mm: float
    d_mm: float
    tf_mm: float
    tw_mm: float
    area_mm2: float
    ixx_mm4: float
    zxx_mm3: float
    zyy_mm3: float
    ryy_mm: float
    fy_mpa: float
    source: str
    page: str
    verified: bool


SECTIONS: dict[str, Section] = {
    'ISMB 200': Section(designation='ISMB 200', b_mm=100.0, d_mm=200.0, tf_mm=10.8, tw_mm=5.7, area_mm2=3230.0, ixx_mm4=21000000.0, zxx_mm3=210000.0, zyy_mm3=111000.0, ryy_mm=22.3, fy_mpa=250.0,
        source='SP 6(1) 2003', page='12',
        verified=False),
    'ISMB 250': Section(designation='ISMB 250', b_mm=125.0, d_mm=250.0, tf_mm=12.5, tw_mm=6.9, area_mm2=4755.0, ixx_mm4=51300000.0, zxx_mm3=410000.0, zyy_mm3=185000.0, ryy_mm=28.0, fy_mpa=250.0,
        source='SP 6(1) 2003', page='14',
        verified=False),
    'ISMC 200': Section(designation='ISMC 200', b_mm=75.0, d_mm=200.0, tf_mm=11.4, tw_mm=6.1, area_mm2=3210.0, ixx_mm4=18100000.0, zxx_mm3=181000.0, zyy_mm3=64000.0, ryy_mm=21.3, fy_mpa=250.0,
        source='SP 6(1) 2003', page='31',
        verified=False),}


def get(designation: str) -> Section:
    try:
        return SECTIONS[designation]
    except KeyError:
        raise KeyError(
            f"{designation!r} not in the library — see peb/sections_is800.csv"
        ) from None


def unverified() -> frozenset[str]:
    return frozenset(k for k, v in SECTIONS.items() if not v.verified)
