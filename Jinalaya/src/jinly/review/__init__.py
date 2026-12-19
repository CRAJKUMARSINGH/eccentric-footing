"""Review subpackage: ingest → check → verdict (IS 456:2000 footing review).

Public API
----------
  ingest.ingest(source_dir, project_dir)   -> IngestResult
  checker.check(result: IngestResult)      -> CheckResult
  verdict.decide(result: CheckResult)      -> VerdictResult
"""

from importlib import import_module as _imp

__all__ = ["ingest", "checker", "verdict", "converge", "diff"]


def __getattr__(name: str):
    if name in __all__:
        return _imp(f"jinly.review.{name}")
    raise AttributeError(f"module 'jinly.review' has no attribute {name!r}")
