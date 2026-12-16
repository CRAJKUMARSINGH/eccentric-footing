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
