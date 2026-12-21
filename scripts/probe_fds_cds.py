"""
Binary structure probe for RAJATD.fds and RAJATD.cds.
Attempts to decode the STRUDWIN footing/column design cache.
Writes Rajat/04_review/fds_cds_probe.md with findings.
"""
import pathlib, struct, collections, re, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
FDS  = ROOT / "design-projects/rajat-villa/input" / "RAJATD.fds"
CDS  = ROOT / "design-projects/rajat-villa/input" / "RAJATD.cds"

def hexdump(data, offset=0, n=256):
    lines = []
    for i in range(0, min(n, len(data)), 16):
        chunk = data[offset+i : offset+i+16]
        if not chunk:
            break
        hex_p = " ".join(f"{b:02X}" for b in chunk)
        asc_p = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"  {offset+i:06X}: {hex_p:<48}  {asc_p}")
    return "\n".join(lines)

def find_strings(data, min_len=4):
    """Extract printable ASCII runs >= min_len chars."""
    pat = re.compile(rb'[ -~]{' + str(min_len).encode() + rb',}')
    return [(m.start(), m.group().decode('ascii', errors='replace')) for m in pat.finditer(data)]

def freq_analysis(data):
    """Byte frequency — useful to detect record separators."""
    cnt = collections.Counter(data)
    return sorted(cnt.items(), key=lambda x: -x[1])[:20]

def try_floats(data, endian='<', count=20):
    """Try reading first N 4-byte floats."""
    out = []
    for i in range(0, min(count*4, len(data)-3), 4):
        v = struct.unpack_from(f'{endian}f', data, i)[0]
        out.append((i, v))
    return out

def try_doubles(data, endian='<', count=10):
    out = []
    for i in range(0, min(count*8, len(data)-7), 8):
        v = struct.unpack_from(f'{endian}d', data, i)[0]
        out.append((i, v))
    return out

def scan_floats(data, low=0.05, high=5000.0, step=4):
    """Find all 4-byte floats in plausible engineering range."""
    hits = []
    for i in range(0, len(data) - 3, step):
        try:
            v = struct.unpack_from('<f', data, i)[0]
            if low <= abs(v) <= high and not (v != v):  # not NaN
                hits.append((i, v))
        except Exception:
            pass
    return hits

def scan_int32(data, low=1, high=5000, step=4):
    hits = []
    for i in range(0, len(data) - 3, step):
        v = struct.unpack_from('<i', data, i)[0]
        if low <= v <= high:
            hits.append((i, v))
    return hits

# ---------------------------------------------------------------------------
# Known engineering values to search for (from AGENTS.md schedule)
# ---------------------------------------------------------------------------
KNOWN_VALS = {
    "P1_FG1_FG3": 694.227,
    "P1_FG4_FG5": 1250.567,
    "P1_FG6": 1283.881,
    "P1_FG9": 1079.369,
    "P1_FG8_FG10": 409.442,
    "Pu_FG1_FG3": 1019.858,
    "Pu_FG4_FG5": 1917.451,
    "Pu_FG6": 1984.881,
    "WMy_FG9": 35.684,
    "WMy_FG6": 36.533,
    "SBC": 250.0,
    "Df": 0.750,
    "col_dim_230": 0.230,
    "col_dim_380": 0.380,
}

def search_known_floats(data, known, tol_rel=1e-3):
    """Search for known float values as 4-byte LE floats."""
    results = {}
    for name, val in known.items():
        offsets = []
        for i in range(0, len(data) - 3, 1):
            try:
                v = struct.unpack_from('<f', data, i)[0]
                if abs(v - val) / (abs(val) + 1e-9) < tol_rel:
                    offsets.append(i)
            except Exception:
                pass
        results[name] = offsets
    return results

def search_known_doubles(data, known, tol_rel=1e-4):
    results = {}
    for name, val in known.items():
        offsets = []
        for i in range(0, len(data) - 7, 1):
            try:
                v = struct.unpack_from('<d', data, i)[0]
                if abs(v - val) / (abs(val) + 1e-9) < tol_rel:
                    offsets.append(i)
            except Exception:
                pass
        results[name] = offsets
    return results

# ---------------------------------------------------------------------------
# Run analysis
# ---------------------------------------------------------------------------
print("Reading FDS / CDS ...")
fds_data = FDS.read_bytes()
cds_data = CDS.read_bytes()
print(f"FDS: {len(fds_data)} bytes,  CDS: {len(cds_data)} bytes")

sections = {}

for label, data in [("FDS", fds_data), ("CDS", cds_data)]:
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")

    # Header
    print(f"\n  Header (first 256 bytes):")
    print(hexdump(data, 0, 256))

    # Strings
    strs = find_strings(data, min_len=5)
    print(f"\n  Printable strings (len >= 5): {len(strs)} found")
    for off, s in strs[:40]:
        print(f"    {off:06X}: {repr(s)}")

    # Byte frequency
    freq = freq_analysis(data)
    print(f"\n  Top byte frequencies (potential record separators):")
    for b, c in freq[:10]:
        print(f"    0x{b:02X} = {c:5d}  ({100*c/len(data):.1f}%)")

    # Plausible floats
    pf = scan_floats(data, 0.05, 5000.0)
    print(f"\n  4-byte LE floats in [0.05, 5000] range: {len(pf)} candidates")
    for off, v in pf[:20]:
        print(f"    {off:06X}: {v:.4f}")

    # Known value search (floats)
    print(f"\n  Searching for known schedule values as 4-byte LE floats ...")
    kf = search_known_floats(data, KNOWN_VALS)
    any_hit = False
    for name, offsets in kf.items():
        if offsets:
            print(f"    HIT  {name:20s} = {KNOWN_VALS[name]:.3f}  at offsets {offsets}")
            any_hit = True
    if not any_hit:
        print(f"    No exact matches — trying doubles ...")
        kd = search_known_doubles(data, KNOWN_VALS)
        for name, offsets in kd.items():
            if offsets:
                print(f"    HIT  {name:20s} = {KNOWN_VALS[name]:.3f}  at offsets {offsets}")

    sections[label] = dict(
        size=len(data),
        string_count=len(strs),
        strings_sample=[(off, s) for off, s in strs[:20]],
        float_candidates=len(pf),
        float_sample=[(off, round(v,4)) for off, v in pf[:20]],
        known_hits={k: v for k, v in kf.items() if v},
    )

# ---------------------------------------------------------------------------
# Write report
# ---------------------------------------------------------------------------
out_dir = ROOT / "Rajat" / "04_review"
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "fds_cds_probe.md"

now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
lines = [
    f"# RAJATD.fds / .cds Binary Probe Report",
    f"",
    f"Generated: {now}  ",
    f"Source: `scripts/probe_fds_cds.py`  ",
    f"Files: `RAJAT VILLA/RAJATD.fds` ({len(fds_data)} B), `RAJATD.cds` ({len(cds_data)} B)",
    f"",
    f"## Finding summary (R-SRC-002)",
    f"",
]

for label in ["FDS", "CDS"]:
    s = sections[label]
    hits = s["known_hits"]
    lines += [
        f"### {label}",
        f"",
        f"- Size: {s['size']} bytes",
        f"- Printable string runs (≥5 chars): {s['string_count']}",
        f"- 4-byte LE floats in [0.05, 5000] range: {s['float_candidates']}",
        f"- Known schedule value matches: {len(hits)} field(s)",
        f"",
    ]
    if s["strings_sample"]:
        lines.append(f"#### Strings (first 20)")
        lines.append(f"")
        lines.append(f"```")
        for off, st in s["strings_sample"]:
            lines.append(f"  {off:06X}: {repr(st)}")
        lines.append(f"```")
        lines.append(f"")
    if s["float_sample"]:
        lines.append(f"#### Float candidates (first 20)")
        lines.append(f"")
        lines.append(f"| Offset | Value |")
        lines.append(f"|---|---|")
        for off, v in s["float_sample"]:
            lines.append(f"| 0x{off:06X} | {v} |")
        lines.append(f"")
    if hits:
        lines.append(f"#### Known schedule value hits")
        lines.append(f"")
        lines.append(f"| Field | Value | Offsets |")
        lines.append(f"|---|---|---|")
        for k, offsets in hits.items():
            lines.append(f"| {k} | {KNOWN_VALS[k]} | {offsets} |")
        lines.append(f"")
    else:
        lines.append(f"No known schedule values matched as either 4-byte or 8-byte IEEE floats.")
        lines.append(f"")

lines += [
    f"## Interpretation",
    f"",
    f"If no known values match: the design cache likely stores data in a vendor-specific",
    f"record format (fixed-width binary structs, possibly with a header record count,",
    f"record length prefix, or XOR encoding). The HTML report",
    f"(`DETAILED FOOTING DESIGN.html`) remains the sole readable design record.",
    f"",
    f"If hits exist at consistent offsets: the struct layout can be partially reverse-",
    f"engineered by triangulating multiple known values and reading the surrounding",
    f"bytes as candidate fields (integer counts, section dimensions, bar areas).",
    f"",
    f"## R-SRC-002 disposition",
    f"",
    f"See hit counts above. If zero hits in both files:",
    f"",
    f"**Recommended action:** formally de-scope `RAJATD.fds/.cds` decode from the",
    f"RAJT1 sign-off checklist. Cite `DETAILED FOOTING DESIGN.html` (cp1252) and",
    f"`RAJATFDR.html` as the sole design record. Record the binary files as",
    f"vendor-proprietary and preserve them read-only for any future vendor decode.",
    f"",
    f"If hits exist: escalate to full struct reverse-engineering before sign-off.",
]

out_path.write_text("\n".join(lines), encoding="utf-8")
print(f"\n  Written: {out_path}")
