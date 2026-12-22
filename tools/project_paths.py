"""Resolve the active project root.

Never hard-code a project name in library code. Use this module instead.

Precedence (highest to lowest):
  1. The ``cli_value`` argument passed directly by the caller.
  2. The ``STRUDS_PROJECT`` environment variable.
  3. The default example project: ``RAJAT VILLA`` inside the repo root.

Usage::

    from tools.project_paths import project_root

    PROJECT = project_root()                # uses env or default
    PROJECT = project_root("/path/to/job")  # explicit override

CLI scripts should accept ``--project`` and pass it here::

    import argparse
    from tools.project_paths import project_root

    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=None,
                    help="project root (default: STRUDS_PROJECT env or RAJAT VILLA)")
    args = ap.parse_args()
    PROJECT = project_root(args.project)
"""

from __future__ import annotations

import os
from pathlib import Path

# Repository root — two levels up from this file (tools/project_paths.py).
_REPO_ROOT = Path(__file__).resolve().parents[1]

# Default example project kept as the fallback so existing scripts continue to
# work without any change.
_DEFAULT_PROJECT = _REPO_ROOT / "design-projects" / "rajat-villa" / "input"


def project_root(cli_value: str | None = None) -> Path:
    """Return the active project root as an absolute ``Path``.

    Parameters
    ----------
    cli_value:
        A path string supplied by the caller (e.g. from ``--project``).
        When given it takes priority over everything else.

    Returns
    -------
    Path
        Resolved absolute path to the project directory.
    """
    if cli_value is not None:
        return Path(cli_value).expanduser().resolve()

    env = os.environ.get("STRUDS_PROJECT")
    if env:
        return Path(env).expanduser().resolve()

    return _DEFAULT_PROJECT


def project_output_dir(cli_value: str | None = None) -> Path:
    """Return the project's ``output/`` directory for generated deliverables.

    ``project_root()`` resolves to the project's ``input/`` folder in the
    ``design-projects/<project>/`` layout, so deliverables belong in the
    sibling ``output/`` directory.  For a custom project root that is not an
    ``input`` folder, ``<project>/output`` is used.
    """
    root = project_root(cli_value)
    if root.name == "input":
        return root.parent / "output"
    return root / "output"


def report_path(cli_value: str | None = None) -> Path:
    """Return the path to the STRUDS detailed footing-design HTML report.

    Convenience helper used by ``parse_footings.py`` and similar scripts.
    Callers may pass ``--report`` directly instead.
    """
    return project_root(cli_value) / "DETAILED FOOTING DESIGN.html"


if __name__ == "__main__":
    # Runnable so ``python -m tools.project_paths`` reports the active roots.
    print(f"project_root      = {project_root()}")
    print(f"project_output_dir= {project_output_dir()}")
    print(f"report_path       = {report_path()}")
