# React migration parity checklist

**Owner of this file:** the migration (patch-010) workstream.
**Source of truth for routes/APIs:** `CODE-JUNCTION/patch-010-full-react.md` §C1.
**Rule (patch-010 C5.1):** a React route is "done" only when **every** input,
**every** endpoint call and **every** link of the legacy HTML it replaces is
checked off below. Until then the legacy Flask page stays the live surface —
the two run side by side (strangler pattern), and nothing is deleted.

This file is the parity record referenced by `src/pages/Components.jsx` and by
patch-010 C5.1. It is a *record of what is verified*, not an aspiration: a box
is ticked only after the ported code was read and the behaviour confirmed.

## Status key

| Status | Meaning |
|---|---|
| `PORTED` | A React route exists and is a real port of the legacy page. |
| `PORTED (partial)` | A React route exists but covers only part of the legacy page. |
| `NOT YET PORTED` | No React route, or the route is a "NOT YET PORTED" placeholder; the legacy page is still live. |
| `legacy-live` | The legacy HTML is the only surface; no React route exists yet. |

## Context: what React routes exist today

`src/main.jsx` mounts the SPA under `/app` (Vite dev uses `/`); see patch-010's
application record. The routes actually registered are:

* `/` → `Home.jsx` — partial port (see §1)
* `/calculator` → `FootingResultant.jsx` — the existing React calculator
  (`src/main.jsx` / `src/calculate.js`). This is row 2 of the C1 table
  (`index.html` + `src/main.jsx`); it is **already React** and is therefore not
  one of the ten legacy pages listed below.
* `/components` → `Components.jsx` — real port (see §5)
* `/automation` → `Automation.jsx` — real port (see §8)
* `/intake` → `Intake.jsx` — real port of the `/workflow` register (see §3, §4)
* `/console` → `Console.jsx` — real port (see §7)

The three pages that were "NOT YET PORTED" placeholders — **components**,
**intake** and **console** — are now real React ports that fetch the server's
answers (they were closed as due-item S3). None computes a design value in the
JSX. Coverage is not yet 1:1 with the legacy page for each, so each is recorded
as `PORTED (partial)` below with the specific gaps.

> The C1 target paths (`/projects/new`, `/projects/:id/building`,
> `/components/footing`, `/peb/drawings`, `/drafting/pdf`, `/deploy`) are **not**
> scaffolded. React route paths therefore do not match the C1 table yet (ADAPT);
> the difference is recorded per page below.

## Summary

Status is the state of the *React* route. The legacy HTML is still live for
every `PORTED (partial)` / `legacy-live` row — those rows keep serving the page
until the remaining inputs/endpoints listed in their section are ported.

| # | Legacy HTML | C1 target route | APIs consumed | Status |
|---|---|---|---|---|
| 1 | `structcalc_landing.html` | `/` | `/api/peb/examples`, `/parse`, `/staad/slab-sheet`, `/drafting`, `/api/struds/preflight`, `/sample-instructions`, `/collections/<name>`, `/download/<name>` | `PORTED (partial)` |
| 2 | `index.html` + `src/main.jsx` | `/calculator` | *(none — pure client)* | `PORTED` |
| 3 | `new_project.html` | `/projects/new` | `/new-project` (POST) | `PORTED (partial)` |
| 4 | `new_building.html` | `/projects/:id/building` | `/new-building` (POST) | `PORTED (partial)` |
| 5 | `components.html` | `/components` | `/components`, `/project/components`, `/project/components/<id>/binder`, `/component/<name>`, `/download/<name>` | `PORTED (partial)` |
| 6 | `footing_calculator.html` | `/components/footing` | `/calculator/dxf` | `legacy-live` |
| 7 | `ecc_console.html` | `/console` | `/api/automation/state`, `/api/runs`, `/api/pipeline/run`, `/api/review`, `/components`, `/component/<name>`, `/drafting/sample` | `PORTED (partial)` |
| 8 | `automation.html` | `/automation` | `/api/automation/state`, `/api/automation/diagnostics`, `/api/pipeline/run` | `PORTED` |
| 9 | `peb_drawings.html` | `/peb/drawings` | `/api/peb/examples`, `/api/peb/drawings/<name>[.<ext>]` | `legacy-live` |
| 10 | `pdf_drafting.html` | `/drafting/pdf` | `/drafting` (POST), `/drafting/sample` | `legacy-live` |
| 11 | `deploy_pack.html` | `/deploy` | `/api/deploy-pack` | `legacy-live` |

Note: the summary lists 11 rows for completeness; **row 2 is already React**
(`/calculator`), so the "ten legacy HTML files" that patch-010 C5.2 gates behind
the route-coverage check are rows 1, 3–11. The legacy page for every row below
still exists on disk — none has been deleted.

---

## 1. `structcalc_landing.html` → `/` (Home)

* **React route:** `/` (`src/pages/Home.jsx`)
* **APIs consumed by the legacy page:** `GET /api/peb/examples`,
  `POST /parse`, `POST /staad/slab-sheet`, `POST /drafting`,
  `POST /api/struds/preflight`, `GET /sample-instructions`,
  `GET /collections/<name>`, `GET /download/<name>`
* **Legacy inputs:** `#peb-project`, `#zone-a-text`, `#zone-b-nodes`,
  `#zone-b-slabs`, `#zone-c-file`, `#zone-c-instructions`, `#input`
* **Parity**

  - [ ] every input (`peb-project`, `zone-a-text`, `zone-b-nodes`,
    `zone-b-slabs`, `zone-c-file`, `zone-c-instructions`, `input`)
  - [ ] every endpoint call (see list above)
  - [ ] every link (three `/collections/*` PDF/DXF links, `/download/*`,
    `/parse`, `/drafting`)

* **Status:** `PORTED (partial)` — `Home.jsx` echoes the landing headline and
  the four tool links (`/calculator`, `/components`, `/automation`,
  `/intake`), but the Zone A/B/C intake forms, the PEB example panel, the
  `/collections/*` and `/download/*` links, and the `/parse` flows are **not**
  present. The interactive landing remains the live page.

## 2. `index.html` + `src/main.jsx` → `/calculator`

* **React route:** `/calculator` (`src/pages/FootingResultant.jsx`)
* **APIs consumed:** none — pure client (`src/calculate.js`).
* **Parity**

  - [x] every input (footing geometry + per-load fields)
  - [x] every endpoint call (n/a — client-side)
  - [x] every link (n/a — single-purpose calculator)

* **Status:** `PORTED` — the calculator was moved verbatim into the router
  (patch-009 R5 "move, don't rewrite"): the canvas, `calculate()` and the
  presets are unchanged. This is why it is not in the deletion set.

## 3. `new_project.html` → `/projects/new`

* **React route:** the nearest route is `/intake` (`src/pages/Intake.jsx`) — a
  **real port, but not a 1:1 port of this page.** It presents the A–Z design
  register (`workflow.py`) and consumes `GET /api/basis` and
  `GET`/`POST /api/workflow` (`action=create|open|list`). It does **not**
  consume the legacy multipart workbook endpoint `POST /new-project`.
* **APIs consumed by the legacy page:** `POST /new-project` (multipart:
  `name`, `brief`, `sbc`, `sbc_unit`, `workbook` file, `workbook_unit`,
  `floors`, `floor-count`, `spacing`, `plan-floor`)
* **APIs consumed by the React route:** `GET /api/basis`, `GET`/`POST
  /api/workflow`
* **Parity**

  - [ ] every input — the workbook upload, unit and floor-count fields of the
    legacy page are **not** reproduced (the register takes identity, task mode
    and an optional baseline instead)
  - [ ] every endpoint call — `POST /new-project` is **not** called by the
    React route; only `/api/basis` + `/api/workflow` are
  - [ ] every link

* **Status:** `PORTED (partial)` — the register-based intake is a real route;
  the legacy workbook form stays live at `/new-project`, and the register does
  not yet replace its upload path.

## 4. `new_building.html` → `/projects/:id/building`

* **React route:** the nearest route is `/intake` (`src/pages/Intake.jsx`) — a
  **real port, but not a 1:1 port of this page.** It covers the register
  workflow, not the building-brief form; it does **not** consume the legacy
  `POST /new-building` endpoint.
* **APIs consumed by the legacy page:** `POST /new-building` (form: `name`,
  `grid_x`, `grid_z`, `storeys`, `storey_height`, `plinth_height`,
  `column_yd`, `column_zd`, `beam_yd`, `beam_zd`, `floor_ll`, `floor_finish`,
  `partition`, `sbc_net`, `founding_depth`, `seismic_zone`, `seismic_r`,
  `seismic_i`)
* **APIs consumed by the React route:** `GET /api/basis`, `GET`/`POST
  /api/workflow`
* **Parity**

  - [ ] every input — the grid, storey, section and seismic fields are **not**
    reproduced
  - [ ] every endpoint call — `POST /new-building` is **not** called by the
    React route
  - [ ] every link

* **Status:** `PORTED (partial)` — legacy-live at `/new-building`; the building
  brief form is not yet ported.

## 5. `components.html` → `/components`

* **React route:** `/components` (`src/pages/Components.jsx`) — **real port.**
  It lists the server's REGISTRY modules and dispatches one design per run,
  consuming `GET /components` and `POST /component/<name>`. No design formula or
  code-clause constant lives in the JSX (patch-010 C8).
* **APIs consumed by the legacy page:** `GET /components`,
  `POST /component/<name>`, `POST /project/components`,
  `POST /project/components/<id>/binder`, `GET /download/<name>`
* **Legacy inputs:** `#component` (module picker) plus the dynamic per-module
  field set.
* **Parity**

  - [x] every input — the `#component` module picker is reproduced as the module
    table; the legacy per-module field widgets are replaced by a single JSON
    input body posted to the server (behaviour covered, control not 1:1)
  - [ ] every endpoint call — only `GET /components` + `POST /component/<name>`
    are consumed; `/project/components`, `/project/components/<id>/binder` and
    `/download/<name>` are **not** yet ported
  - [ ] every link — the `/download/*` binder links are not yet reproduced

* **Status:** `PORTED (partial)` — real port of the module index + dispatch; the
  project-component and binder endpoints remain legacy-live at `/components`
  and `/design/`.

## 6. `footing_calculator.html` → `/components/footing`

* **React route:** **not scaffolded.** The legacy page is served live at
  `GET /calculator/` (Flask), which is *not* the same as the React
  `/calculator` route (that is `FootingResultant`, row 2).
* **APIs consumed by the legacy page:** `POST /calculator/dxf`
* **Legacy inputs:** `#preset`, `#brief-file`, `#brief-text`, `#saved-name`,
  `#saved-list`, `#cad-file`, `#cad-unit`, `#cad-foot`, `#cad-col`,
  `#cad-load`, `#g-length`, `#g-width`, `#g-weight`
* **Parity**

  - [ ] every input
  - [ ] every endpoint call (`POST /calculator/dxf`)
  - [ ] every link

* **Status:** `legacy-live` — no React route yet.

## 7. `ecc_console.html` → `/console`

* **React route:** `/console` (`src/pages/Console.jsx`) — **real port.** The
  receiver-side view consumes `GET /api/automation/state` (polled every 5 s),
  `GET /api/runs`, `GET /api/review`, `POST /api/pipeline/run`, and renders the
  `GET /api/automation/diagnostics` zip as an `<a>` (anchors, not fetch —
  patch-010 C3).
* **APIs consumed by the legacy page:** `GET /api/automation/state`,
  `GET /api/runs`, `POST /api/pipeline/run`, `GET /api/review`,
  `GET /components`, `POST /component/<name>`, `GET /drafting/sample`
* **Legacy inputs:** `#g-length`, `#g-width`, `#g-depth`, `#g-sbc`,
  `#g-weight`, `#run-name`, `#saved-list`, plus dynamic numeric rows.
* **Parity**

  - [ ] every input — the legacy quick-run numeric rows are not reproduced; the
    route renders the server state, run and review lists instead
  - [ ] every endpoint call — `/api/automation/state`, `/api/runs`,
    `/api/review`, `/api/pipeline/run` plus the diagnostics anchor are consumed;
    `/components`, `/component/<name>` and `/drafting/sample` are **not**
    consumed here
  - [x] every link — the diagnostics `.zip` anchor is reproduced

* **Status:** `PORTED (partial)` — real receiver-side port; the legacy
  quick-run and drafting-sample panel are not yet ported and stay live at
  `/console`.

## 8. `automation.html` → `/automation`

* **React route:** `/automation` (`src/pages/Automation.jsx`) — real port.
* **APIs consumed by the legacy page:** `GET /api/automation/state`,
  `GET /api/automation/diagnostics`, `POST /api/pipeline/run`
* **Legacy inputs:** `#autoref` (auto-refresh toggle)
* **Parity**

  - [x] every input — auto-refresh is reproduced as fixed-interval polling
    (3 s); the manual toggle is replaced by an always-on poll plus a lane
    trigger button (behaviour covered, control not 1:1).
  - [x] every endpoint call — `api.automationState()`, `api.automationDiag()`,
    `api.pipelineRun()` in `src/api.js`, all consumed.
  - [x] every link — the diagnostics `.zip` is an `<a>` to
    `api.automationDiag()` (patch-010 C3: anchors, not fetch).

* **Status:** `PORTED`.

## 9. `peb_drawings.html` → `/peb/drawings`

* **React route:** **not scaffolded** in the SPA. Flask serves the legacy page
  at `GET /peb/drawings` (and `/peb-drawings`, `/peb_drawings.html`).
* **APIs consumed by the legacy page:** `GET /api/peb/examples`,
  `GET /api/peb/drawings/<name>` (JSON sheets),
  `GET /api/peb/drawings/<name>.<pdf|dxf>`
* **Legacy inputs:** `#project-sel`
* **Parity**

  - [ ] every input (`project-sel`)
  - [ ] every endpoint call
  - [ ] every link (PDF / DXF export anchors)

* **Status:** `legacy-live`. The intended React viewer will render server-side
  via `/preview/<artifact>` (patch-010 C2 — added to `app_server.py` this run);
  the React viewer itself is not yet built.

## 10. `pdf_drafting.html` → `/drafting/pdf`

* **React route:** **not scaffolded.** Flask serves the legacy page at
  `GET /drafting`.
* **APIs consumed by the legacy page:** `POST /drafting`, `GET /drafting/sample`
* **Legacy inputs:** `#pdf` (file, name `drawing`), `#page`, `#instructions`,
  `#node-table`, `#node-unit`, `#node-origin`, `#slab-table`, `#tool`,
  `#trace-value`
* **Parity**

  - [ ] every input
  - [ ] every endpoint call (`POST /drafting`, `GET /drafting/sample`)
  - [ ] every link

* **Status:** `legacy-live`.

## 11. `deploy_pack.html` → `/deploy`

* **React route:** **not scaffolded.** Flask serves the legacy page at
  `GET /deploy-pack`.
* **APIs consumed by the legacy page:** `GET /api/deploy-pack`
* **Legacy inputs:** none (the page copies file text out of the JSON).
* **Parity**

  - [ ] every input (n/a — no inputs)
  - [ ] every endpoint call (`GET /api/deploy-pack`)
  - [ ] every link

* **Status:** `legacy-live`. Resolved 2027-01-01 (ADR 0009): the C4
  offline-distribution decision is **Flask-served** (`app_server` serves `dist/`
  and the API on one origin). `/deploy` may proceed on that basis.

---

## Route-coverage gate and deletion (patch-010 C5.2 / C5.3)

The gate `test_no_legacy_html_served` (C5.2) asserts the SPA answers for every
one of the ten legacy filenames. It must **only** be added in the same commit
that deletes the ten legacy HTML files (C5.3) — adding it earlier would fail
while the pages are still intentionally served. As of this record none of the
ten files has been deleted, so the gate is correctly **not** in the suite.

## Verification performed for this record (2027-01-01)

* `app_server.py` `url_map` confirms every endpoint listed above is routed
  (`/parse`, `/staad/slab-sheet`, `/drafting`, `/new-project`, `/new-building`,
  `/components`, `/component/<name>`, `/project/components[/<id>/binder]`,
  `/calculator/dxf`, `/api/automation/state`, `/api/automation/diagnostics`,
  `/api/pipeline/run`, `/api/runs`, `/api/review`, `/api/peb/*`,
  `/api/deploy-pack`).
* `src/main.jsx` registers exactly `/`, `/calculator`, `/components`,
  `/automation`, `/intake`, `/console` under `/app`.
* `src/pages/{Components,Intake,Console,Home,Automation}.jsx` were each read in
  full. `Components.jsx` consumes `GET /components` + `POST /component/<name>`;
  `Intake.jsx` consumes `GET /api/basis` + `GET`/`POST /api/workflow`;
  `Console.jsx` consumes `GET /api/automation/state`, `GET /api/runs`,
  `GET /api/review`, `POST /api/pipeline/run` and the diagnostics anchor. Each
  is a real port, not a placeholder.
* The three pages that were placeholders when this record was started
  (components / intake / console) are now real ports and are marked
  `PORTED (partial)` above — full 1:1 parity is **not** claimed, and each
  section lists the specific endpoint/input gaps that remain.

## Integrated patch (2027-01-02)

The legacy pages remain served; no deletion or final cutover is attempted (ADR 0010).
The existing A-Z register stays at `/app/intake`; the workbook form is added at
`/app/projects/new`. The current live console is preserved in the Live monitor tab.
PEB optimization and purlins from current main remain alongside the drawing viewer.
Drafting and deploy pages are included without removing their legacy counterparts.
The nav/router coverage tests verify reachability, not complete legacy parity.
