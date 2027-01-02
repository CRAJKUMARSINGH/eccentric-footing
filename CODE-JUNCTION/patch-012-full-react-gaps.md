# Patch 012 — fill the patch-010 gaps, React parity

Successor to patch 010 (whose record ends with "Gaps carried to the next
patch"). This patch closes those five carried gaps without attempting the
§C5.3 legacy-deletion commit, which stays gated as 010 required.

## What landed, gap by gap

| Carried gap (010) | Status | Where |
|---|---|---|
| 1. Port `/components`, `/intake`, `/console` | **DONE** | `src/pages/Components.jsx`, `Intake.jsx`, `Console.jsx` |
| 2. `/preview/<artifact>` DXF→SVG endpoint + React viewers | **DONE** | `app_server.py` (`preview_artifact`), `PebDrawings.jsx`, `PdfDrafting.jsx`, `Console.jsx` artifacts tab |
| 3. `docs/migration-parity.md` + the C5.2 route gate | **DONE (safe half)** | `docs/migration-parity.md`, `tests/test_spa_route_coverage.py` |
| 4. Resolve the C4 offline-distribution decision | **DONE** | Flask-served (recorded in `docs/migration-parity.md`) |
| 5. Vitest smoke for the stateful pages | **DONE** | `vitest.config.js`, `src/test/setup.js`, four `*.test.jsx` |

## Requirement-by-requirement grade (patch 010 §C1–C8)

| Req | Status | Note |
|---|---|---|
| C1 full route map | **DONE (ADAPT paths)** | All remaining routes scaffolded and real: `/components`, `/intake`, `/console`, `/peb/drawings`, `/drafting/pdf`, `/deploy`. `/new-building` stays legacy by the §C5.1 escape clause (its POST answers HTML). |
| C2 `/preview` endpoint | **DONE** | `GET /preview/<path:artifact>`; serves stored SVG, renders DXF via `ezdxf.addons.drawing` with an mtime cache, and degrades to a typed **503 `EZ_DXF_UNAVAILABLE`** when `ezdxf` is absent (it is optional, as `/healthz` already reports). Path-traversal guarded. |
| C3 downloads as anchors | **DONE** | Unchanged from 010; new exports keep the anchor pattern (`api.pebExport`, `api.download`, `api.automationDiag`). |
| C4 deploy-pack route + offline decision | **DONE** | `/deploy` route over `GET /api/deploy-pack`; decision recorded: offline distribution is Flask-served. |
| C5 cutover protocol | **PARTIAL (by design)** | §C5.1 parity checklist landed (`docs/migration-parity.md`). The **safe** half of §C5.2 landed (SPA nav ↔ React route ↔ Flask rule coverage). §C5.2's `test_no_legacy_html_served` and §C5.3 deletion are **not** in this patch — they must land together, exactly as 010 requires, so no legacy surface is deleted while other layers still use it. |
| C6 testing posture | **DONE** | Vitest 5 added; **4** smoke files (< the ~10 cap) over Automation, Intake, Console and the calculator. `pnpm test` runs them. |
| C7 effort/sequencing | n/a | Informational. |
| C8 "client renders; server computes" | **HONOURED** | No IS-code constant or design formula in any `.jsx`. The Components page's client `SCHEMA` holds **labels/defaults only**. The Console's Calculator tab links to `/calculator` rather than re-hosting a client solver. |

## Verification run

- `python tools/design_lint.py --check` → rc0.
- `CI=true pnpm build` → rc0 (`✓ built`; the `[MODULE_LEVEL_DIRECTIVE] "use client"`
  lines are pre-existing react-router bundling noise, unchanged by this patch).
- `CI=true pnpm test` (Vitest) → **12 passed** (4 files).
- `python -m pytest tests/test_spa_route_coverage.py tests/test_nav_contract.py
  tests/test_api_contract.py tests/test_deploy_pack.py
  tests/test_patch011_solver_state.py tests/test_automation_dashboard.py
  tests/test_intake_endpoints.py tests/test_component_modules.py
  tests/test_no_legacy_callers.py tests/test_docs.py` → rc0 (202 passed).
- `python -m pytest tests/test_doc_contract.py tests/test_site.py
  tests/test_design_lint.py tests/test_verify.py tests/test_deprecation.py
  tests/test_api_parity.py` → rc0 (125 passed).

`tests/test_pending_items.py` could not be collected in this sandbox: it imports
`lark`, which is not installed here. That is an environment gap, not a code
change — the module does not touch this patch. Install `lark` (or run on the
project machine) for the full suite.

## Still carried (honest)

1. `/new-building` — needs its POST split into JSON + template before it can be a
   React route.
2. `pdf_drafting.html` interactive trace editor — the read/preview/export core is
   ported; click-to-trace remains on the legacy page.
3. §C5.2 gate + §C5.3 legacy deletion — the point-of-no-return commit.
