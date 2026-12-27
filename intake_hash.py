"""Canonical intake identity.

Hashes normalized design content only. Volatile provenance is excluded but
recorded in the manifest so a mismatch is diagnosable.

Bump NORMALIZER_VERSION on any change here: it must invalidate old resumes.
"""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

NORMALIZER_VERSION = 1
INTAKE_SCHEMA_VERSION = 1

# Provenance that must not affect identity.
EXCLUDED = frozenset({
    "created_at", "updated_at", "operator", "author", "machine",
    "source_path", "notes", "run_id", "comment", "timestamp",
})

# unit -> (canonical unit, factor to canonical)
UNITS = {
    "mm": ("m", Decimal("0.001")), "cm": ("m", Decimal("0.01")),
    "m": ("m", Decimal("1")), "km": ("m", Decimal("1000")),
    "kn": ("kn", Decimal("1")), "n": ("kn", Decimal("0.001")),
    "kg": ("kn", Decimal("0.00980665")),
    "knm": ("knm", Decimal("1")), "kn/m2": ("kn/m2", Decimal("1")),
    "kpa": ("kn/m2", Decimal("1")), "mpa": ("n/mm2", Decimal("1")),
    "n/mm2": ("n/mm2", Decimal("1")), "deg": ("deg", Decimal("1")),
}

# Quantization per canonical unit — 6 dp on design quantities.
PLACES = Decimal("0.000001")


class IntakeError(ValueError):
    pass


def _num(value, unit: str | None):
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise IntakeError(f"non-numeric {value!r}") from None
    if not d.is_finite():
        raise IntakeError(f"non-finite {value!r}")
    if unit:
        key = str(unit).strip().lower()
        if key not in UNITS:
            raise IntakeError(f"unknown unit {unit!r}")
        canon, factor = UNITS[key]
        return canon, str((d * factor).quantize(PLACES).normalize())
    return None, str(d.quantize(PLACES).normalize())


def normalize(node, units: dict | None = None, path: str = ""):
    """Recursive canonical form. Raises IntakeError on ambiguity."""
    units = units or {}
    if isinstance(node, dict):
        out = {}
        for key in sorted(node):
            if key in EXCLUDED:
                continue
            child = f"{path}.{key}" if path else key
            if key == "units":
                continue
            unit = units.get(child)
            if isinstance(node[key], bool):
                out[key] = node[key]
            elif isinstance(node[key], (int, float, Decimal)) or (
                isinstance(node[key], str) and _looks_numeric(node[key])
            ):
                canon_unit, val = _num(node[key], unit)
                out[key] = {"v": val, "u": canon_unit} if canon_unit else val
            else:
                out[key] = normalize(node[key], units, child)
        return out
    if isinstance(node, list):
        return [normalize(v, units, path) for v in node]
    if isinstance(node, bool):
        return node
    if isinstance(node, (int, float, Decimal)):
        return _num(node, units.get(path))[1]
    if node is None:
        return None
    return " ".join(str(node).split())  # collapse whitespace


def _looks_numeric(value: str) -> bool:
    try:
        Decimal(value)
        return True
    except (InvalidOperation, ValueError):
        return False


def canonical_bytes(payload: dict, units: dict | None = None) -> bytes:
    envelope = {
        "schema": INTAKE_SCHEMA_VERSION,
        "normalizer": NORMALIZER_VERSION,
        "content": normalize(payload, units),
    }
    return json.dumps(envelope, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def input_hash(payload: dict, units: dict | None = None) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(payload, units)).hexdigest()


def write_manifest(run_dir: Path, payload: dict, units: dict | None = None) -> tuple[Path, str]:
    """Persist the canonical payload for audit and diffing."""
    digest = input_hash(payload, units)
    manifest = {
        "input_hash": digest,
        "schema": INTAKE_SCHEMA_VERSION,
        "normalizer": NORMALIZER_VERSION,
        "canonical": json.loads(canonical_bytes(payload, units).decode()),
        "excluded_keys": sorted(k for k in _walk_keys(payload) if k in EXCLUDED),
    }
    path = run_dir / "input_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return path, digest


def load_manifest(run_dir: Path) -> dict:
    return json.loads((run_dir / "input_manifest.json").read_text(encoding="utf-8"))


def diff_manifests(old: dict, new: dict, limit: int = 20) -> list[str]:
    """Human-readable R2 explanation. Never raises."""
    changes: list[str] = []
    for key in ("schema", "normalizer"):
        if old.get(key) != new.get(key):
            changes.append(f"{key}: {old.get(key)} -> {new.get(key)}")
    a, b = old.get("canonical") or {}, new.get("canonical") or {}
    _walk_diff(a, b, "", changes, limit)
    return changes[:limit]


def _walk_diff(a, b, path, out, limit):
    if len(out) >= limit:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            if len(out) >= limit:
                return
            _walk_diff(a.get(key), b.get(key), f"{path}.{key}".strip("."), out, limit)
    elif a != b:
        out.append(f"{path}: {a!r} -> {b!r}")


def _walk_keys(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from _walk_keys(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_keys(v, path)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="hash an intake JSON")
    ap.add_argument("intake")
    ap.add_argument("--units", help="JSON file of path->unit")
    args = ap.parse_args(argv)
    payload = json.loads(Path(args.intake).read_text(encoding="utf-8"))
    units = json.loads(Path(args.units).read_text()) if args.units else None
    print(input_hash(payload, units))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
