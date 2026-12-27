"""Every RECOVERY row has a fixture that replays, and the fixtures are complete."""
from __future__ import annotations

from pathlib import Path

import pytest

from struds.struds.session import RECOVERY, State
from tools import struds_replay as r

TRACE = Path(__file__).parent / "fixtures" / "struds" / "trace"
SLUG = {s: s.value.replace("_", "") for s in RECOVERY}


@pytest.mark.parametrize("state", sorted(RECOVERY, key=lambda s: s.value),
                         ids=lambda s: s.value)
def test_every_recovery_row_has_a_fixture(state):
    path = next(TRACE.glob(f"*{state.value}*.jsonl"), None)
    assert path is not None, f"no fixture for {state.value}"
    assert r.replay(path) == []
    events = [__import__("json").loads(ln)["event"]
              for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert "recover" in events, f"{path.name} never exercises recovery"