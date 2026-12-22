"""WS-2 stage 1 — brief.py: read the programme (grid, storeys, occupancy,
zone, soil, SBC, materials). Missing required value -> refuse, never default."""
from __future__ import annotations
import pathlib

try:
    import yaml
except ImportError:  # minimal fallback for flat yaml
    yaml = None

REQUIRED = ["job", "jurisdiction", "codes", "seismic", "materials"]
REQUIRED_SEISMIC = ["z", "r", "i"]
REQUIRED_MATERIALS = ["fck", "fy_main"]


class BriefError(ValueError):
    pass


def load_brief(path) -> dict:
    """Load a JINLY*.BASIS.yaml basis file (.BLD reserved for Strudwin binaries) and validate required fields."""
    path = pathlib.Path(path)
    if yaml is not None:
        b = yaml.safe_load(path.read_text(encoding="utf-8"))
    else:
        b = _mini_yaml(path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if k not in b]
    if missing:
        raise BriefError(f"brief missing required keys: {missing}")
    for k in REQUIRED_SEISMIC:
        if b["seismic"].get(k) is None:
            raise BriefError(f"brief.seismic.{k} missing")
    for k in REQUIRED_MATERIALS:
        if b["materials"].get(k) is None:
            raise BriefError(f"brief.materials.{k} missing")
    b["_source"] = path.name
    b["flags"] = b.get("flags", [])
    return b


def _mini_yaml(text):
    """Tiny parser for the flat JINLY*.BLD shape (nested inline maps only)."""
    import re, json
    out = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, _, v = line.partition(":")
        k, v = k.strip(), v.strip()
        if v.startswith("{") and v.endswith("}"):
            inner = {}
            for part in v[1:-1].split(","):
                if ":" in part:
                    a, _, c = part.partition(":")
                    inner[a.strip()] = _scalar(c.strip())
            out[k] = inner
        elif v.startswith("[") and v.endswith("]"):
            out[k] = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        else:
            out[k] = _scalar(v)
    return out


def _scalar(v):
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    if v.upper() in ("TBD", "NONE", "NULL"):
        return None
    return v


if __name__ == "__main__":
    import sys, json
    b = load_brief(sys.argv[1])
    print(json.dumps(b, indent=2, default=str))
