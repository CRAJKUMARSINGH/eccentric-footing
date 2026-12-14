#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal STAAD ``.STD`` writer for a plate-slab model (starter).

Emits an SI-unit (``UNIT METER KN``) STAAD.Pro command file from a node table
plus quadrilateral elements — the bridge into STAAD.Pro / STRUDS (DXF is output
only; see ``docs/STRUDS-INPUT-BRIDGE.md``). Self-weight + finish form the DL
case, the live load is the LL case, and an IS 875 combination is appended.

Usage::

    python scripts/struds_std.py          # demo: 4x3 m slab → model.std
    python scripts/struds_std.py --out output/my_slab.std
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

# repo-root path shim
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

CONCRETE_DENSITY = 25.0  # kN/m³


@dataclass
class SlabNode:
    id: int
    x: float
    y: float
    z: float = 0.0


def concrete_e(fck: float) -> float:
    """IS 456 short-term modulus E = 5000·√fck (MPa) → kN/m²."""
    return 5000.0 * math.sqrt(fck) * 1000.0


def range_of(ids: list[int]) -> str:
    """Compress ids into STAAD ranges: ``[1,2,3,5]`` → ``"1 TO 3 5"``."""
    ids = sorted({int(i) for i in ids})
    if not ids:
        return ""
    runs: list[tuple[int, int]] = []
    start = prev = ids[0]
    for value in ids[1:]:
        if value == prev + 1:
            prev = value
            continue
        runs.append((start, prev))
        start = prev = value
    runs.append((start, prev))
    return " ".join(f"{a} TO {b}" if a != b else f"{a}" for a, b in runs)


class MeshBuilder:
    """Deduplicating joint/element collector (1-based ids)."""

    def __init__(self) -> None:
        self._index: dict[str, int] = {}
        self.joints: list[tuple[int, float, float, float]] = []
        self.quads: list[tuple[int, int, int, int]] = []

    def node(self, x: float, y: float, z: float = 0.0) -> int:
        key = f"{x:.4f}|{y:.4f}|{z:.4f}"
        if key not in self._index:
            self._index[key] = len(self.joints) + 1
            self.joints.append((self._index[key], x, y, z))
        return self._index[key]

    def quad(self, a: int, b: int, c: int, d: int) -> None:
        self.quads.append((a, b, c, d))


def emit_slab(nodes: list[SlabNode], quads: list[tuple[int, int, int, int]],
              thickness_mm: float, fck: float = 25.0, finish: float = 0.0,
              live: float = 0.0, support: str = "FIXED",
              job_name: str = "SLAB") -> str:
    """Return a STAAD ``.STD`` command file for the given plate model."""
    if len(quads) == 0:
        raise ValueError("at least one quadrilateral element is required")
    valid = {n.id for n in nodes}
    for q in quads:
        missing = [jid for jid in q if jid not in valid]
        if missing:
            raise ValueError(f"element references undefined node(s) {missing}")

    thickness_m = thickness_mm / 1000.0
    dl = finish + thickness_m * CONCRETE_DENSITY
    element_ids = list(range(1, len(quads) + 1))
    joint_ids = [n.id for n in nodes]

    lines = [
        "STAAD SPACE",
        "START JOB INFORMATION",
        f"JOB NAME {job_name}",
        "END JOB INFORMATION",
        "UNIT METER KN",
        "JOINT COORDINATES",
    ]
    lines += [f"{n.id} {n.x:.4f} {n.y:.4f} {n.z:.4f}" for n in nodes]
    lines += ["ELEMENT INCIDENCES SHELL"]
    lines += [f"{i} {a} {b} {c} {d}" for i, (a, b, c, d) in enumerate(quads, 1)]
    lines += [
        "DEFINE MATERIAL START",
        "ISOTROPIC CONCRETE",
        f"E {concrete_e(fck):.3f}",
        "POISSON 0.17",
        f"DENSITY {CONCRETE_DENSITY:.3f}",
        "ALPHA 1e-05",
        "DAMP 0.05",
        "TYPE CONCRETE",
        f"STRENGTH FCU {fck * 1000.0:.3f}",
        "END DEFINE MATERIAL",
        "CONSTANTS",
        "MATERIAL CONCRETE ALL",
        "SUPPORTS",
        f"{range_of(joint_ids)} {support}",
        "ELEMENT PROPERTY",
        f"{range_of(element_ids)} THICKNESS {thickness_m:.4f}",
    ]
    case = 0
    if dl > 0:
        case += 1
        lines += [f"LOAD {case} DEAD LOAD", "ELEMENT LOAD",
                  f"{range_of(element_ids)} PR -{dl:.3f}"]
    if live > 0:
        case += 1
        lines += [f"LOAD {case} LIVE LOAD", "ELEMENT LOAD",
                  f"{range_of(element_ids)} PR -{live:.3f}"]
    if dl > 0 and live > 0:
        lines += ["LOAD COMB 101 1.5(DL+LL)", "1 1.5 2 1.5"]
    lines += ["PERFORM ANALYSIS", "FINISH"]
    return "\n".join(lines) + "\n"


def _demo_slab(out: Path) -> None:
    """Write a simple 4 × 3 m simply-supported slab as a demo."""
    mesh = MeshBuilder()
    a, b, c, d = (mesh.node(x, y) for x, y in [(0, 0), (4, 0), (4, 3), (0, 3)])
    mesh.quad(a, b, c, d)
    text = emit_slab([SlabNode(*j) for j in mesh.joints], mesh.quads, 125,
                     finish=1.5, live=2.0, job_name="DEMO SLAB")
    out.write_text(text, encoding="utf-8")
    print(f"Written: {out}")
    print(text[:300] + " ...")


if __name__ == "__main__":  # pragma: no cover
    parser = argparse.ArgumentParser(description="Minimal STAAD .STD slab writer")
    parser.add_argument("--out", type=Path, default=Path("output/demo_slab.std"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    _demo_slab(args.out)
