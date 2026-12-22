"""Use the same console for repository imports and standalone installs."""
from pathlib import Path

_console = (Path(__file__).resolve().parents[3]
            / "struds-design-automation" / "src" / "struds" / "web")
if (_console / "workflow.py").is_file():
    __path__.insert(0, str(_console))
