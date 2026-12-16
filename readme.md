# Eccentric Footing — STRUDS Design Automation

RCC eccentric / edge / corner footing design + STRUDS 2009 automation for the
RAJAT VILLA case study.

**Repo:** https://github.com/CRAJKUMARSINGH/eccentric-footing · **Branch:** `main`

> `readme.md` (lowercase) is the live session chat log, mirrored with `creat.md`.
> This `README.md` is the project front-door — do not put the session log back here.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python app_server.py            # http://127.0.0.1:5000  (landing + API)
# optional: python -m struds.web.app   (FastAPI console on :8000)
```

- Landing page: `/`
- Pressure calculator: `/calculator/` (alias: `/app/`)
- Component designer: `/design/`
- Canonical basis API: `/api/basis`
- Section inventory: `/api/struds/sections`
- Static Netlify publish: `site/` + `netlify.toml` (live API features need local Flask)

## Canonical design basis

Single source of truth: `RAJAT VILLA/project_basis.json`, wrapped by `project_basis.py`.
Generators, binders, and landing cards must import from it — do not hard-code SBC / Df /
setback / FG roles elsewhere.

| Item | Value |
|---|---|
| SBC (net) | 250 kN/m² |
| Founding depth | 750 mm (`project_basis.json` → `founding_depth_mm`) |
| Boundary setback | 300 mm · cover 50 mm |
| Concrete / steel | M25 / Fe415 |
| FG1, FG3, FG8, FG10 | corner |
| FG4–FG7 | edge-X (left/right boundary) |
| FG2, FG9 | interior (concentric flat pad) |

Do not re-introduce the legacy 300 kN/m² gross / 1 800 mm depth basis in new output;
the reconciled values and reasoning live in `project_basis.json`.

## Key commands

```
make help
make verify                              # lint + docs + tests + gates
python scripts/generate_edge_footing_designs.py
python run_struds_pipeline.py            # desktop STRUDS automation (Windows + strudwin)
python run_struds_pipeline.py --phase 2 --execute   # live attach with Range-first gate
```

## Status (high level)

- Edge/corner pad sizing + strap decision: working (construction hold released 2026-12-11).
- Strap ULS / stirrup / anchorage gates: largely green (see CHANGELOG 0.1.1 / 0.1.2 / Unreleased).
- STRUDS GUI pipeline: phases 0–1 OK; phase-2 uses Range-first + snapshot gate (`sections_already_ok`);
  Column-below-Node fallback added; PID re-checked after every Debug Assertion Ignore.
- Landing + Netlify paths aligned; live API features require local Flask.

## Docs

- `CHANGELOG.md` — release notes
- `AGENTS.md` — agent workflow + standing orders
- `DUE-TASKS.md` — acceptance checklist
- `docs/` — codes, style, tutorial notes
- Session narrative: `creat.md` / `readme.md`

## Licence / identity

Private engineering workspace for CRAJKUMARSINGH. Not a public library.

- 2026-12-16 (STRUDWIN — Attach Section dialog hardened)

## STRUDWIN afxwin2.inl hardening + /lift route collision fix — 2026-12-16

- Root cause of the recurring MFC `Debug Assertion Failed` (`afxwin2.inl`, `ASSERT(::IsWindow(m_hWnd))`): a generic `dismiss()` could still click the WORKING 'Attach Section ' dialog's Close (id 2388) while STRUDS was mid-attach. The `exclude={dlg}` guard only protected the first hwnd; STRUDS re-shows the dialog under a NEW hwnd, which matched the KNOWN_DIALOGS 'attach section' entry and was Closed mid-attach — touching a torn-down CWnd and firing the assert. The 09:56 run surfaced it as `UnknownDialog("unrecognised dialog 'Attach Section '")`.
- Fix: `run_struds_pipeline.py` — removed the `('attach section', (2388,), 'custom')` KNOWN_DIALOGS entry; `dismiss()` now skips any dialog whose title contains 'attach section' (title-keyed, so a re-shown dialog on a new hwnd is protected too). Only `attach_section()` closes it, after the post-attach settle + assertion check.
- Separate pre-existing failure: uncommitted WIP in `app_server.py` added a second `/lift` route (`lift_page`) registered first, shadowing the committed generated-sketch route; `tests/test_components.py::test_lift_route_serves_generated_sketch` failed (200 != 404). No `lift.html` exists, so `lift_page` could only re-serve the landing page — removed it, restoring `/lift` → generated sketch (404 when absent).
- Verified: `python run_struds_pipeline.py --phase 2` preflight exit 10; `python -m pytest tests/ -q -p no:warnings` → exit 0 (green; `test_layer_parity` still parked as non-strict xfail).

- 2026-12-16 (phase-4 dialog tests aligned to contract)

## test_workflow phase-4 mocks updated to the current dialog contract — 2026-12-16

- `tests/test_workflow.py::test_struds_only_acknowledges_the_known_excel_driver_warning`: the mock `win32gui` had no `IsWindow`, but `acknowledge_excel_driver_warning()` calls it first and again to confirm the dialog closed → `AttributeError`. Added a stateful `IsWindow`/`PostMessage` pair so clicking the OK button actually closes the dialog, and replaced the `126`→`127` mutation (which never altered the matched phrases) with a genuinely different DB error so the phrase gate is exercised.
- `tests/test_workflow.py::test_footing_dialog_is_not_a_completed_native_design`: `find_rcc_window()` reads every dialog's PID, but the mock's `GetWindowThreadProcessId` map omitted handle 8 → `KeyError`; the test also leaned on real `design_exe_pids()` (WMI) and an unmocked `EnumWindows`. Re-seamed it onto `phase5_footing`'s own dependency (`rcc_window`) with a complete PID map so it drives the Footing-dialog logic directly.
- Both were already red at HEAD (test file + the relevant production code are byte-identical to HEAD), so the uncommitted phase-4 `answer_design_dialog` WIP was not the cause.
- Verified: `python -m pytest tests/test_workflow.py -q` → 18 passed; `python -m pytest tests/ -q -p no:warnings` → exit 0.
