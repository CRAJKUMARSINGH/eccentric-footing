"""pipeline_state.py — durable run state and resume validation."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA_VERSION = 1
MAX_ATTEMPTS = 2

PHASES = ("PREFLIGHT", "INTAKE", "MODEL_BUILD", "SOLVE",
          "POSTPROCESS", "DRAWINGS", "PEB_DESIGN", "EXPORT")
TERMINAL = ("DONE", "FAILED", "ABORTED")

# ---- single source of truth for phase wall-clock budgets -------------------
# Keyed two ways so the contract stack (pipeline.PHASES, by name) and the
# desktop stack (run_struds_pipeline.PHASE_NAMES, by index) import ONE table
# and cannot drift.  Values are seconds; a phase past its budget is stalled.
PHASE_BUDGETS: dict[str, float] = {
    "PREFLIGHT": 30, "INTAKE": 30, "MODEL_BUILD": 120, "SOLVE": 900,
    "POSTPROCESS": 120, "DRAWINGS": 300, "PEB_DESIGN": 300, "EXPORT": 60,
}
DESKTOP_PHASE_BUDGETS: dict[int, float] = {
    0: 120.0,   # recover (filesystem only)
    1: 120.0,   # launch + open
    2: 120.0,   # attach section
    3: 600.0,   # analyse
    4: 900.0,   # RCC design
    5: 600.0,   # footings
    6: 180.0,   # save / export
}
DESKTOP_PHASE_DEFAULT = 120.0


@dataclass
class State:
    run_id: str
    input_hash: str
    solver: dict
    phase_index: int = 0
    phase_state: str = "entered"        # entered | done
    attempts: dict = field(default_factory=dict)
    artifacts: dict = field(default_factory=dict)   # relpath -> sha256
    checkpoint_seq: int = 0
    terminal: str | None = None
    last_receipt: str | None = None
    updated_at: str = ""

    @property
    def phase(self) -> str:
        return PHASES[self.phase_index]

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["schema_version"] = SCHEMA_VERSION
        d["phase"] = self.phase
        return d


def _atomic_write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".state.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def save(run_dir: Path, state: State) -> None:
    state.checkpoint_seq += 1
    state.updated_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _atomic_write(run_dir / "pipeline_state.json", state.to_dict())


def load(run_dir: Path) -> State:
    raw = json.loads((run_dir / "pipeline_state.json").read_text(encoding="utf-8"))
    raw.pop("phase", None)
    if raw.pop("schema_version", None) != SCHEMA_VERSION:
        raise ValueError("schema_version mismatch")
    return State(**raw)


def enter_phase(run_dir: Path, state: State, index: int) -> None:
    """I1/I3/I5: guard, then two-phase-commit entry."""
    if index < state.phase_index:
        raise ValueError(f"backwards {index} < {state.phase_index}")
    n = state.attempts.get(PHASES[index], 0) + 1
    if n > MAX_ATTEMPTS:
        raise RuntimeError(f"{PHASES[index]} exhausted {MAX_ATTEMPTS} attempts")
    state.attempts[PHASES[index]] = n
    state.phase_index, state.phase_state = index, "entered"
    save(run_dir, state)


def complete_phase(run_dir: Path, state: State, outputs: dict) -> None:
    """``outputs`` maps artifact relpath -> Path; content is hashed."""
    for rel, path in outputs.items():
        state.artifacts[rel] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    state.phase_state = "done"
    save(run_dir, state)


def terminate(run_dir: Path, state: State, outcome: str) -> None:
    """I2: terminal state, then freeze the run dir."""
    state.terminal = outcome
    save(run_dir, state)
    for path in [run_dir / "pipeline_state.json", run_dir / "receipt.json"]:
        if path.exists():
            os.chmod(path, 0o444)


def validate_resume(run_dir: Path, state: State, input_hash: str,
                    solver_sha256: str) -> list[str]:
    """R1..R6. Returns violated rules; empty means resumable."""
    bad: list[str] = []
    if state.input_hash != input_hash:
        bad.append("R2 input_hash")
    if state.solver.get("sha256") != solver_sha256:
        bad.append("R3 solver identity")
    for rel, digest in state.artifacts.items():
        p = run_dir / rel
        if not p.is_file():
            bad.append(f"R4 missing {rel}")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            bad.append(f"R4 mutated {rel}")
    if state.terminal:
        bad.append("R5 run already terminal")
    if state.phase_state == "entered" and state.attempts.get(state.phase, 0) >= MAX_ATTEMPTS:
        bad.append("R6 attempts exhausted mid-phase")
    return bad
