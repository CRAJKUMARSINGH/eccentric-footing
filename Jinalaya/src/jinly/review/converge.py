"""Resize-and-rerun convergence loop — ven.txt Step 3 §3.

Max 6 cycles; halts and reports rather than thrashing. Guards:
- never resize the same member more than 3 times in one job
- section floor 225 mm on each dimension
- hard-stop if total concrete volume grows > 40 % from rev 0
  (indicates a modelling fault, not a sizing problem)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

MAX_CYCLES = 6
_FLOOR_MM  = 0.225   # m — absolute minimum section dimension
_VOL_LIMIT = 1.40    # 40 % volume growth ceiling vs baseline

# Resize rules: (predicate, action, scale_factor)
# predicate(util, drift_ratio, steel_pct) -> bool
RULES: list[tuple[Callable, str, float]] = [
    (lambda u, d, p: u > 1.00,                    "resize_depth", 1.30),
    (lambda u, d, p: 0.95 < u <= 1.00,            "resize_depth", 1.12),
    (lambda u, d, p: p > 4.0,                     "resize_both",  1.15),
    (lambda u, d, p: d > 0.004 and u < 0.70,      "resize_depth", 1.20),
]


@dataclass
class Cycle:
    rev:         int
    verdict:     str
    worst_util:  float
    worst_drift: float
    changes:     int


@dataclass
class ConvergeState:
    baseline_volume: float = 0.0
    resize_counts:   dict  = field(default_factory=dict)


def _volume(members: list[dict]) -> float:
    """Rough concrete volume (m³) from YD×ZD×length."""
    total = 0.0
    for m in members:
        total += m.get("yd", 0.0) * m.get("zd", 0.0) * m.get("length", 1.0)
    return total


def _snap(val: float) -> float:
    """Round to nearest 25 mm grid, enforce floor."""
    snapped = round(round(val / 0.025) * 0.025, 3)
    return max(_FLOOR_MM, snapped)


def step(ir: dict, run_out: dict, _cfg: dict,
         state: ConvergeState | None = None) -> tuple[dict, list[dict]]:
    """One correction pass.

    Returns ``(new_ir, change_log)``.  ``state`` accumulates cross-cycle
    guards; pass the same instance on every call within a job.
    """
    if state is None:
        state = ConvergeState()

    if state.baseline_volume == 0.0:
        state.baseline_volume = _volume(ir.get("members", []))

    changes: list[dict] = []
    drift_by_storey: list[dict] = run_out.get("drift", [])

    for m in ir.get("members", []):
        mid = m.get("id")
        u   = run_out.get("util",      {}).get(mid, 0.0)
        p   = run_out.get("steel_pct", {}).get(mid, 0.0)
        # worst drift at this member's storey
        y   = m.get("y_bot", 0.0)
        d   = max(
            (s["ratio"] for s in drift_by_storey
             if s["lo"] <= y <= s["hi"]),
            default=0.0,
        )

        if state.resize_counts.get(mid, 0) >= 3:
            continue

        for pred, action, scale in RULES:
            if pred(u, d, p):
                before = (m["yd"], m["zd"])
                if action == "resize_both":
                    m["yd"] = _snap(m["yd"] * scale)
                    m["zd"] = _snap(m["zd"] * scale)
                else:
                    m["yd"] = _snap(m["yd"] * scale)

                # Enforce aspect ≤ 2.5 — widen if depth blew past it
                if m["yd"] > 2.5 * m["zd"]:
                    m["zd"] = _snap(m["yd"] / 2.5)

                state.resize_counts[mid] = state.resize_counts.get(mid, 0) + 1
                changes.append({
                    "member": mid,
                    "rule": action,
                    "before": before,
                    "after": (m["yd"], m["zd"]),
                    "cause": f"util={u:.2f} drift={d:.5f} steel={p:.2f}%",
                })
                break

    # Volume guard — halt if 40 % exceeded
    new_vol = _volume(ir.get("members", []))
    if state.baseline_volume > 0 and new_vol > state.baseline_volume * _VOL_LIMIT:
        changes.append({
            "member": "ALL",
            "rule": "HALT_VOLUME",
            "before": state.baseline_volume,
            "after": new_vol,
            "cause": f"volume grew {new_vol / state.baseline_volume:.2%} — "
                     "likely a modelling fault; halting",
        })
        # mark all subsequent changes as stopped
        return ir, changes

    return ir, changes


def run(rev: int,
        analyse_fn: Callable,   # analyse_fn(rev) -> run_out dict
        review_fn:  Callable,   # review_fn(rev, run_out) -> verdict dict
        emit_next_fn: Callable, # emit_next_fn(rev, changes) -> new_rev int
        cfg: dict | None = None,
        max_cycles: int = MAX_CYCLES) -> list[Cycle]:
    """Drive the full resize-and-rerun loop.

    Halts when:
    - verdict reaches OK or OK-WITH-NOTES
    - no member was resized in a cycle (stuck)
    - ``max_cycles`` is exhausted
    - volume guard trips
    """
    log: list[Cycle] = []
    state = ConvergeState()

    for _ in range(max_cycles):
        run_out = analyse_fn(rev)
        verdict = review_fn(rev, run_out)
        log.append(Cycle(
            rev=rev,
            verdict=verdict["verdict"],
            worst_util=run_out.get("worst_util", 0.0),
            worst_drift=run_out.get("worst_drift", 0.0),
            changes=len(run_out.get("changes", [])),
        ))

        if verdict["verdict"] in ("OK", "OK-WITH-NOTES"):
            return log

        changes = run_out.get("changes", [])
        if not changes:
            log.append(Cycle(rev, "HALT_NO_CHANGES", 0.0, 0.0, 0))
            return log

        # Check volume guard signal
        if any(c.get("rule") == "HALT_VOLUME" for c in changes):
            log.append(Cycle(rev, "HALT_VOLUME", 0.0, 0.0, 0))
            return log

        rev = emit_next_fn(rev, changes)

    log.append(Cycle(rev, "HALT_CYCLE_LIMIT", 0.0, 0.0, 0))
    return log
