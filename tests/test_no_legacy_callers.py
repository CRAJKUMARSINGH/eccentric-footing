"""No production caller digs into the engine's private surface.

The public entry point is ``struds.api``; ``struds.components.*`` is
implementation.  A caller that reaches for ``_design_impl`` or imports the
engine module directly re-couples itself to internals, so this test pins the
allowlist of files allowed to touch the engine at all.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ENGINE = "struds.components.eccentric_footing"

#: Files allowed to import the engine module: the API facade itself, the
#: parity/deprecation tests that exist to compare the two surfaces, and the
#: golden footing tests that build requests through the public API only.
ALLOW = {
    "src/struds/api/types.py",
    "src/struds/api/solver.py",
    "src/struds/api/pressure.py",
    # engine-internal consumers that predate the facade: the component
    # registry, the strap designer, the IS 456 rules and the footing gate.
    "src/struds/components/__init__.py",
    "src/struds/components/strap.py",
    "src/struds/rules/is456.py",
    "tools/gate_footing.py",
    "scripts/generate_edge_footing_designs.py",
    "scripts/_gate_probe.py",
    "scripts/_w1_verify.py",
    # tests that exist to compare the two surfaces
    "tests/test_api_contract.py",
    "tests/test_api_parity.py",
    "tests/test_deprecation.py",
    "tests/test_qty_boundary.py",
    "tools/gen_api_doc.py",
    "tools/gate_api.py",
}


def _scan(scope: Path, patterns: tuple[str, ...]):
    bad = []
    for path in sorted(scope.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if rel in ALLOW or "/__pycache__/" in rel:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(p in text for p in patterns):
            bad.append(rel)
    return bad


def test_no_private_engine_import_outside_the_api():
    patterns = (
        "from struds.components.eccentric_footing import",
        "from struds.components import eccentric_footing",
        "import struds.components.eccentric_footing",
        "eccentric_footing._design_impl",
        "eccentric_footing._check_impl",
        "ef._design_impl",
        "ef._check_impl",
    )
    bad = _scan(ROOT / "src", patterns) + _scan(ROOT / "scripts", patterns) \
        + _scan(ROOT / "tools", patterns)
    assert bad == [], f"engine reached around struds.api by: {bad}"


def test_root_design_scripts_use_the_public_surface():
    # Root design scripts may re-implement reporting, but the solver entry
    # they use must be the API, not the engine module.
    bad = []
    for name in ("generate_design.py", "foundation.py"):
        path = ROOT / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "_design_impl" in text or ENGINE in text:
            bad.append(name)
    assert bad == [], f"root design scripts bypass the API: {bad}"
