# Run receipt

`manifest.json` in each `output/runs/<utc>/` makes "the run succeeded" checkable
afterwards. A partial run is self-evidently incomplete rather than quietly short.

```json
{
  "mode": "run",
  "written_utc": "2026-04-05T09:12:44+00:00",
  "tool": "run_struds_pipeline",
  "argv": ["--all"],
  "trace": {"name": "good.jsonl", "sha256": "…"},
  "phases_declared": ["LAUNCH", "OPEN", "…"],
  "phases_reached": ["LAUNCH", "OPEN"],
  "missing_phases": ["ANALYSE", "…"],
  "artefacts": [{"path": "design.rvt", "sha256": "…", "size": 812344}],
  "verdict": "fail"
}
```

`mode` is `run` or `dry_run`. A `dry_run` receipt has `phases_reached` empty and
`planned` populated instead of `artefacts`.

Rules:
- `manifest.json` is never listed in `artefacts`.
- Every other file under the run directory is listed, including logs.
- `verdict` is `pass` only when `mode == "run"`, `missing_phases` is empty, and
  every artefact verifies.
- A receipt is written even when the run fails.
