"""G2 / G3 gates: nothing may be lost when the packaged engine copy is retired.

Automates the parity checks defined in docs/programming/DELETE-COPIES.md.
Skips the entire module once struds-design-automation/src/struds is gone
(commit 3 of DELETE-COPIES.md).

G2 (``test_module_exists_in_canonical``) is now strictly enforced — all
packaged modules exist in canonical ``src/struds/``.
G3 (``test_test_ids_are_not_lost``) inspects both test trees directly via AST
(rather than ``request.session.items``, which only sees the root tree); every
packaged-suite test name has a canonical twin as of 2026-12-22.
"""
import ast
import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / "struds-design-automation" / "src" / "struds"
OLD_TESTS = ROOT / "struds-design-automation" / "tests"
CANONICAL_TESTS = ROOT / "tests"

pytestmark = [
    pytest.mark.skipif(
        not OLD.exists(),
        reason="packaged engine copy already retired — these gates are no longer needed",
    ),
]


def _packaged_modules():
    """Yield dotted module names from the packaged tree."""
    for path in OLD.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(OLD).with_suffix("")
        parts = [p for p in rel.parts if p != "__init__"]
        yield ".".join(["struds", *parts]) if parts else "struds"


def _collect_test_names(root: Path) -> set[str]:
    """Return all ``test_*`` function names defined under ``root``."""
    names: set[str] = set()
    if not root.is_dir():
        return names
    for path in root.rglob("test_*.py"):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                names.add(node.name)
    return names


@pytest.mark.parametrize("name", sorted(set(_packaged_modules())))
def test_module_exists_in_canonical(name):
    """G2: every module in the packaged tree must be importable from canonical src/."""
    try:
        importlib.import_module(name)
    except ImportError as exc:
        pytest.fail(
            f"{name} is in the packaged tree but cannot be imported from canonical: {exc}"
        )


def test_test_ids_are_not_lost():
    """G3: every test name from the packaged suite must exist in the canonical suite."""
    packaged_names = _collect_test_names(OLD_TESTS)
    canonical_names = _collect_test_names(CANONICAL_TESTS)
    missing = packaged_names - canonical_names
    assert not missing, (
        "packaged-suite test ids with no canonical twin — these will be lost on "
        "commit 3:\n  " + "\n  ".join(sorted(missing))
    )
