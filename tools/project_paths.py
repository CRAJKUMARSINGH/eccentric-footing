"""Resolve the active project root. Never hard-code a project name.

Precedence: ``STRUDS_PROJECT`` env → the ``RAJAT VILLA`` example folder.
Callers that take ``--project`` set the env var (or call ``project_root``
with the value) before resolving paths.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def project_root(cli_value=None):
    """CLI value → STRUDS_PROJECT env → default example project."""
    if cli_value:
        return Path(cli_value).expanduser().resolve()
    env = os.environ.get("STRUDS_PROJECT")
    if env:
        return Path(env).expanduser().resolve()
    return ROOT / "RAJAT VILLA"
