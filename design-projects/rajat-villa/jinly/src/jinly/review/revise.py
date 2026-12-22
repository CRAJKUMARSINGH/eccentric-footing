"""Revision generation (VEN.txt D.4): consume findings, patch the parent .STD
surgically so unchanged content stays byte-identical, emit JINLY<N+1> + .JNL."""
from __future__ import annotations
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
from src.jinly.io.writer_std import compress


def vertical_members(ir):
    return sorted(m["id"] for m in ir["geometry"]["members"]
                  if abs(m.get("dz", 0)) > 0.9 * m.get("length", 1))


def revise(parent_std: str, parent_ir: dict, out_std: str, jnl_path: str,
           rev: int = 2) -> list[str]:
    """Apply corrections implied by open findings. Returns JNL lines."""
    text = pathlib.Path(parent_std).read_text(encoding="latin-1")
    changes = []

    # R-COL-001: extend DESIGN COLUMN to cover every vertical member
    designed = set(ir_design_cols(parent_ir))
    vert = set(vertical_members(parent_ir))
    missing = sorted(vert - designed)
    if missing:
        new_list = compress(sorted(designed | vert))
        pat = re.compile(r"DESIGN COLUMN [^\r\n]+")
        m = pat.search(text)
        if m:
            old = m.group(0)
            text = text[:m.start()] + f"DESIGN COLUMN {new_list}" + text[m.end():]
            changes.append(
                f"R-COL-001 DESIGN COLUMN +{len(missing)} plinth/stub verticals "
                f"(e.g. {missing[:6]}) -> full vertical set")

    pathlib.Path(out_std).write_text(text, encoding="latin-1", newline="")

    open_items = [
        "F-19 SBC missing - footings cannot be designed (R-FND-001)",
        "F-13/F-14 torsional + vertical irregularity - manual check (R-EQ-003)",
        "F-17 Sigma-Mc >= 1.4 Sigma-Mb at joints - manual (IS 13920)",
        "R-DTL-001/R-GEO-003 MINORs - section deepen review, serviceability",
    ]
    jnl = [f"# rev {rev} - generated against review of rev {rev-1}"] + changes
    jnl += [f"OPEN {o}" for o in open_items]
    pathlib.Path(jnl_path).write_text("\n".join(jnl) + "\n", encoding="utf-8")
    return changes


def ir_design_cols(ir):
    return ir.get("design", {}).get("columns", [])


if __name__ == "__main__":
    ir = json.loads(pathlib.Path(sys.argv[2]).read_text())
    ch = revise(sys.argv[1], ir, sys.argv[3], sys.argv[4],
                rev=int(sys.argv[5]) if len(sys.argv) > 5 else 2)
    print("\n".join(ch) or "no changes")
