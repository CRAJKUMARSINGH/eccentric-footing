"""The pack must be a copy of the tree, never a second source of truth.

Commit 1 guard: skips when the pack is absent (offline clone).
Commit 2 guard: flip pytest.skip to pytest.fail once make pack always runs in CI.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "CODE-JUNCTION" / "auto-struct-deploy-pack"


def _pairs():
    for path in (ROOT / "src" / "struds").rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        yield path, PACK / "code" / "src" / "struds" / path.relative_to(
            ROOT / "src" / "struds")
    for path in (ROOT / "docs").glob("*.md"):
        yield path, PACK / path.name


@pytest.mark.parametrize("source,mirror", list(_pairs()))
def test_pack_copy_matches_source(source, mirror):
    if not PACK.exists():
        pytest.skip("pack not built — run scripts/_embed_pack.py then make pack")
    assert mirror.exists(), f"missing from pack: {mirror.relative_to(ROOT)}"
    assert mirror.read_bytes() == source.read_bytes(), (
        f"stale pack copy: {mirror.relative_to(ROOT)}"
        f" — run scripts/_embed_pack.py"
    )


def test_pack_carries_the_released_is456():
    target = PACK / "code" / "src" / "struds" / "components" / "is456.py"
    if not target.exists():
        pytest.skip("pack not built — run scripts/_embed_pack.py then make pack")
    assert "tau_c_max" in target.read_text(encoding="utf-8"), (
        "pack ships a pre-W3 is456.py that lacks grade-aware tau_c_max"
    )
