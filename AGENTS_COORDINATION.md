# AGENTS_COORDINATION.md — multi-agent file coordination

Last updated: 2026-12-19

## Active agents and file claims

| File / Module | Agent | Intent | Status |
|---|---|---|---|
| `run_struds_pipeline.py` | kiro-main | Add PipelineStage wrapper + per-stage timeouts | **DONE** — ID-5 fallback removed; label-only via struds_dialogs; RunLog wired; Phase 4 Excel ODBC startup-cycle guard added |
| `design-projects/rajat-villa/jinalaya/jinly_runner.py` | kiro-main | Dual-track A/B runner + step checkpoints | DONE |
| `design-projects/rajat-villa/jinalaya/versions.json` | kiro-main | Version manifest (atomic writes via lock) | DONE |
| `design-projects/rajat-villa/jinalaya/STALL_GUIDE.md` | kiro-main | One-phase-at-a-time debugging guide | DONE |
| `struds_dialogs.py` | other-agent | Central dialog watcher (label-based) | IN PROGRESS |
| `struds_session.py` | other-agent | Single-writer session lock + atomic writes | IN PROGRESS |
| `design-projects/rajat-villa/jinalaya/src/jinly/review/ingest.py` | kiro-main | PDF/STAAD input ingestion + pydantic schema | DONE |
| `design-projects/rajat-villa/jinalaya/src/jinly/review/checker.py` | kiro-main | IS 456 independent re-check | DONE |
| `design-projects/rajat-villa/jinalaya/src/jinly/review/verdict.py` | kiro-main | OK/OK WITH COMMENTS/NOT OK verdict engine | DONE |
| `design-projects/rajat-villa/jinalaya/src/jinly/review/converge.py` | other-agent | Resize-and-rerun convergence loop | DONE |
| `design-projects/rajat-villa/jinalaya/src/jinly/review/diff.py` | other-agent | Section diff rev-A vs rev-B | DONE |
| `design-projects/rajat-villa/jinalaya/src/jinly/analyse/fingerprint.py` | other-agent | Record grammar derivation | DONE |
| `design-projects/rajat-villa/jinalaya/src/jinly/io/parse_output.py` | other-agent | STAAD .anl/.out ingestion | DONE |
| `scripts/repro_hang.py` | kiro-main | Hang reproduction + faulthandler instrumentation | DONE |
| `docs/HANG_REPORT.md` | kiro-main | Documented hang locations + stack traces | DONE |
| `docs/FINDINGS.md` | kiro-main | Formula/engineering findings (separate from fixes) | DONE |
| `docs/STD_BLD_FORMAT.md` | kiro-main | STRUDS .std/.bld grammar derived from samples | DONE |
| `tests/test_pipeline_hangs.py` | kiro-main | Hang regression tests with pytest-timeout | DONE |
| `AUTOMATION_FAILURE_REGISTER.md` | other-agent | Persistent failure register (Ec chat.txt Stage 1 / §3) | DONE |
| `tests/test_struds_ui_hardening.py` | other-agent | struds_ui hardening regression tests | DONE |
| `automation_state.py` | other-agent | Read-only execution snapshot for the §J dashboard | DONE |
| `automation.html` | other-agent | §J execution dashboard page (DESIGN.md tokens) | DONE |
| `tests/test_automation_dashboard.py` | other-agent | Dashboard snapshot + route regression tests | DONE |

## Interface contracts

### `struds_dialogs.py` (owned by other-agent) — public API consumed by `run_struds_pipeline.py`
- `choose_button(button_texts: list[str], preferred: list[str], forbidden: list[str] | None = None) -> int | None`
- `classify(title: str) -> dict | None`
- `handle_dialogs(pid: int, log) -> list[dict]`
- `StallError` — raised when no state change for N seconds
- `dump_diagnostics(phase: str, pid: int) -> Path`

### `struds_session.py` (owned by other-agent) — public API consumed by `import_jinly.py`
- `SessionLock(path, owner, stale_after=1800)`
- `SessionLock.acquire() -> dict`
- `SessionLock.release()`
- `atomic_write_bytes(path: Path, data: bytes) -> None`

### `design-projects/rajat-villa/jinalaya/src/jinly/review/` (owned by kiro-main)
- `ingest.ingest(source_dir, project_dir) -> IngestResult`
- `checker.check(ingest_result) -> CheckResult`
- `verdict.decide(check_result) -> VerdictResult`

## Rules
1. Never edit a file claimed by another agent unless their status is DONE.
2. If you need an interface a file provides, write what you need in this table and in HANDOFF.md.
3. All manifest writes use atomic temp-file rename.
4. Never push to main directly. Branch: `agent/<task>-<date>`.
