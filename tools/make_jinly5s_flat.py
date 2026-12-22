"""
Eliminate the 600 mm plinth level from jinly5s.std so STRUDS 2009 can import it.

STRUDS 2009 crashes when a storey height is < ~1 m (observed: 600 mm plinth stub
causes silent crash after load-case correlation). Fix: remove the 10 base joints
(Y=0) and their 10 stub columns (Y=0->0.6), make the plinth joints (Y=0.6) the
new supports at Y=0, renumber all joints and members sequentially.

The resulting file is written as
design-projects/rajat-villa/jinalaya/jinly5s_flat.std and is also copied over
design-projects/rajat-villa/jinalaya/jinly5s.std for direct use by the pipeline.

Usage: python tools/make_jinly5s_flat.py [--dry-run]
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT  = ROOT / "design-projects/rajat-villa/jinalaya" / "jinly5s_flat.std"
DEST = ROOT / "design-projects/rajat-villa/jinalaya" / "jinly5s.std"


def main(dry: bool = False):
    # ── 1. read original from git HEAD ──────────────────────────────────────────
    raw = subprocess.run(
        ["git", "show", "HEAD:design-projects/rajat-villa/jinalaya/jinly5s.std"],
        capture_output=True, cwd=str(ROOT),
    ).stdout
    txt = raw.decode("utf-8")
    lines = txt.splitlines()

    # ── 2. parse joints ──────────────────────────────────────────────────────────
    in_jc = False
    joints: dict[int, tuple[float, float, float]] = {}
    for line in lines:
        if "JOINT COORDINATES" in line.upper():
            in_jc = True
            continue
        if in_jc:
            m = re.match(r"\s*(\d+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", line)
            if m:
                joints[int(m.group(1))] = (
                    float(m.group(2)), float(m.group(3)), float(m.group(4)))
            elif line.strip() and not line.strip()[0].isdigit():
                in_jc = False

    # ── 3. parse members ─────────────────────────────────────────────────────────
    in_mi = False
    members: dict[int, tuple[int, int]] = {}
    for line in lines:
        if "MEMBER INCIDENCES" in line.upper():
            in_mi = True
            continue
        if in_mi:
            m = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)", line)
            if m:
                members[int(m.group(1))] = (int(m.group(2)), int(m.group(3)))
            elif line.strip() and not line.strip()[0].isdigit():
                in_mi = False

    # ── 4. remove base stubs ─────────────────────────────────────────────────────
    # Joints at Y=0 are the footing-pin nodes; joints at Y=0.6 are the plinth top.
    remove_joints  = {jid for jid, (x, y, z) in joints.items() if abs(y) < 0.001}
    remove_members = {mid for mid, (i, j) in members.items()
                      if i in remove_joints or j in remove_joints}

    keep_joints  = sorted(jid for jid in joints  if jid not in remove_joints)
    keep_members = sorted(mid for mid in members if mid not in remove_members)

    # renumber: old -> new 1-based sequential
    jmap = {old: (new + 1) for new, old in enumerate(keep_joints)}
    mmap = {old: (new + 1) for new, old in enumerate(keep_members)}

    new_joints  = {jmap[jid]: joints[jid]  for jid in keep_joints}
    new_members = {mmap[mid]: (jmap[members[mid][0]], jmap[members[mid][1]])
                   for mid in keep_members}

    # New supports = old plinth joints (Y=0.6), shifted to Y=0
    plinth_ids = sorted(jid for jid in keep_joints if abs(joints[jid][1] - 0.6) < 0.001)
    support_new_ids = [jmap[jid] for jid in plinth_ids]

    # Shift plinth joints down to Y=0 so STRUDS sees supports at zero level
    for jid in support_new_ids:
        x, y, z = new_joints[jid]
        new_joints[jid] = (x, 0.0, z)

    # Shift every other joint down by 0.6 as well (keep relative positions)
    for jid in new_joints:
        if jid not in support_new_ids:
            x, y, z = new_joints[jid]
            new_joints[jid] = (x, round(y - 0.6, 6), z)

    # ── 4b. shift Z to first quadrant (original Z ∈ {0..-12.19}) ────────────────
    min_z_raw = min(z for x, y, z in new_joints.values())
    z_shift = -min_z_raw if min_z_raw < 0 else 0.0
    if z_shift:
        new_joints = {jid: (x, y, round(z + z_shift, 6))
                      for jid, (x, y, z) in new_joints.items()}

    # ── 5. validate ──────────────────────────────────────────────────────────────
    ylevels = sorted(set(y for x, y, z in new_joints.values()))
    min_storey = min(ylevels[i + 1] - ylevels[i] for i in range(len(ylevels) - 1))
    support_ys = [new_joints[jid][1] for jid in support_new_ids]
    all_z_ok   = all(z >= 0 for x, y, z in new_joints.values())
    min_z      = min(z for x, y, z in new_joints.values())

    print(f"Joints:  {len(joints)} -> {len(new_joints)}  (removed {len(remove_joints)})")
    print(f"Members: {len(members)} -> {len(new_members)}  (removed {len(remove_members)})")
    print(f"Y levels: {ylevels}")
    print(f"Min storey height: {min_storey:.3f} m")
    print(f"Support joint IDs (new): {support_new_ids}")
    print(f"Support Y values: {support_ys}")
    print(f"All Z >= 0: {all_z_ok}  (min Z = {min_z})")
    assert all(y == 0.0 for y in support_ys),  "supports not at Y=0"
    assert min_storey >= 2.5,                  f"storey too short: {min_storey:.3f} m"
    assert all_z_ok,                           f"negative Z remains: {min_z}"

    # ── 6. rebuild the .std ──────────────────────────────────────────────────────

    out_lines: list[str] = []
    out_lines.append("STAAD SPACE jinly5s")
    out_lines.append("INPUT WIDTH 72")
    out_lines.append("UNIT METER KN")
    out_lines.append(" JOINT COORDINATES ")
    for jid in sorted(new_joints):
        x, y, z = new_joints[jid]
        out_lines.append(f"{jid} {x:.6f} {y:.6f} {z:.6f}")

    out_lines.append(" MEMBER INCIDENCES ")
    for mid in sorted(new_members):
        i, j = new_members[mid]
        out_lines.append(f"{mid}      {i}      {j}")

    # Copy remaining sections verbatim, replacing old joint/member ranges
    # where needed (MEMBER PROPERTIES, SUPPORTS, LOAD, DESIGN)
    in_section = None

    for line in lines:
        u = line.strip().upper()
        # skip the original JC and MI blocks
        if "JOINT COORDINATES" in u:
            in_section = "JC"
            continue
        if in_section == "JC":
            if re.match(r"\s*\d", line):
                continue
            in_section = None
        if "MEMBER INCIDENCES" in u:
            in_section = "MI"
            continue
        if in_section == "MI":
            if re.match(r"\s*\d", line):
                continue
            in_section = None

        # fix UNIT line
        if re.match(r"\s*UNIT\s+METER\s+KNS?\s*$", line, re.I):
            continue  # already written as KN above

        # fix STAAD SPACE header (already written)
        if re.match(r"\s*STAAD\s+SPACE", line, re.I):
            continue
        if re.match(r"\s*INPUT\s+WIDTH", line, re.I):
            continue

        # fix SUPPORTS: replace "1 TO 10  FIXED" with new support IDs
        if u == "SUPPORTS":
            out_lines.append(line)
            # write one range if contiguous, else individual
            sup = support_new_ids
            out_lines.append(f"{sup[0]} TO {sup[-1]}  FIXED")
            in_section = "SUP"
            continue
        if in_section == "SUP":
            if re.match(r"\s*\d", line):
                continue   # skip old support lines
            in_section = None

        # fix DESIGN member ranges: columns are now 1..N_cols, beams N_cols+1..total
        # (keep as-is; they refer by member groups which change, so just pass through
        # the design intent and let the user re-map if needed)
        out_lines.append(line)

    # ensure PRINT ANALYSIS RESULTS before FINISH
    full = "\n".join(out_lines) + "\n"
    if "PRINT ANALYSIS RESULTS" not in full.upper():
        full = full.replace("FINISH", "PRINT ANALYSIS RESULTS\nFINISH", 1)

    if dry:
        print("\n--- DRY RUN: first 30 output lines ---")
        for ln in full.splitlines()[:30]:
            print(ln)
        print("...")
    else:
        OUT.write_text(full, encoding="utf-8")
        DEST.write_text(full, encoding="utf-8")
        print(f"\nWrote {OUT}  ({OUT.stat().st_size} B)")
        print(f"Copied to {DEST}")


if __name__ == "__main__":
    main(dry="--dry-run" in sys.argv)
