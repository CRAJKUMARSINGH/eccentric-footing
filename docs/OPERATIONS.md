# Running the app

## Port

`make serve` binds 127.0.0.1:5000 with the reloader off. If the port answers,
the app refuses to start and prints the two things that matter: how to find the
holder and how to move. A stale server serving old code has caused two
incidents; starting alongside it is worse than not starting.

`--port N` moves. `--force` binds beside a holder. `--no-browser` skips the
automatic tab.

## Reloader

`--reload` imports the app twice, so the job dicts behind `/generate/*` exist
twice and half the progress writes land in the discarded copy. Use it while
editing a template, not while running a design. `make serve-debug` enables it.

## Construction hold

`project_basis.json` `"issue_hold"` holds construction output; a string is the
reason, echoed by `/generate/*` as a 423. Absent or `false` releases.
`STRUDS_ISSUE_HOLD` overrides the file: empty releases, any text holds.
`FOOTING_HOLD` in `app_server.py` remains a test hook with the same effect.

## Health

`/healthz` reports missing optional dependencies (`reportlab`, `fitz`,
`pymupdf`, `ezdxf`, `openpyxl`, `lark`) and whether `output/` is writable.

## Uploads

Upload routes enforce their own size caps (20 MiB workbook/drawing) and
extension checks. A shared magic-byte layer and per-job temp dirs are still
open work — see the audit list in `CODE-JUNCTION` history.

# Recovery matrix

One row per non-terminal state. `R26` fails when this table and
`session.RECOVERY` disagree, so an edit to either without the other is caught.

Recovery counts are per state, one attempt (`MAX_RECOVERIES`). The second
failure of the same state aborts. The abort column is what
`Session.abort_reason()` returns and what lands in the run receipt.

| State | Detect | Recover | Abort | Fixture |
|---|---|---|---|---|
| LAUNCHING | process missing after 30 s | relaunch once | two launch failures | `launching_retry` |
| OPEN | assertion dialog present | dismiss and retry open | dialog repeats | `open_assertion` |
| REPAIR | repair dialog absent | continue to open | repair fails twice | `repair_absent` |
| ANALYSE | no settle in 120 s | wait, then re-trigger | settle missed twice | `analyse_stall` |
| DESIGN | dialog pid differs from launched pid | re-correlate by title | no title match after two tries | `design_pid` |
| FOOTING | dialog is not a completed design | re-run footing | second incomplete design | `footing_incomplete` |
| SAVE | file absent after save | re-save | file absent twice | `save_absent` |
| EXPORT | geometry digest mismatch | re-export | digest mismatch twice | `export_digest` |

## Escalation

An abort leaves the session `FAILED`, writes a receipt with `verdict: fail`,
and keeps every artefact produced so far. It does not delete the run directory:
the partial output is the evidence.
