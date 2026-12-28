# Patch 009 — React + Vite transformation: yes, presentation layer only

## Verdict

**Yes — and the repo already proves it.** `package.json` is React 19 + Vite 8; `index.html` → `src/main.jsx` is a working React page (footing resultant, canvas contact-pressure drawing, pure client-side). The question is not "can we" but "finish the pattern the repo started, without touching the parts that must not move."

**The hard boundary — what must NOT become React:**
- Every design engine (`foundation.py`, `seismic.py`, `loads.py`, `column_biaxial_check.py`, `lift_design.py`, `staircase_design.py`, `lintel_design.py`, `sunshade_design.py`, `plinth_beam_design.py`, `shear_wall_design.py`, `peb/`, `py_RC_Design_pkg/`) — IS-456/IS-875 correctness has one source of truth and it is Python. A JS re-implementation is a two-engines divergence risk on a **structural safety** product. Non-negotiable.
- STRUDS/STAAD automation (`struds_*.py`, `run_struds_pipeline.py`, `pipeline*.py`) — Windows desktop automation cannot run in a browser, full stop.
- Drafting (`drawings.py`, `footing_dxf.py`, `footing_drafting.py`, `lift_drafting.py`, `pdf_drafting.py`, `peb/drawings.py`) — DXF/PDF generation stays server-side.

**The good news making this cheap:** `app_server.py` is *already* the API boundary. Every page's data need is a Flask route that exists today (`/api/basis`, `/api/struds/sections`, `/parse`, `/design/`, `/components`, `/component/<name>`, `/api/workflow`, `/project/beam-groups`, `/api/automation/state`, `/api/automation/diagnostics`, `/api/pipeline/run`, `/download/<filename>`). React replaces the HTML presentation; Flask keeps serving the same endpoints. No backend redesign required.

## Architecture

```
[React 19 + Vite SPA]  --same-origin fetch-->  [app_server.py (Flask)]
        dist/ served by Flask with SPA fallback        |
                                                [Python: design engines,
                                                 automation, drafting]
```

- One SPA at repo root (the existing Vite root grows from one page to the whole UI). No second app, no micro-frontend split — single user, one machine.
- Stay in **JSX, not TS, for this migration** — `src/main.jsx` is JSX; one migration per commit. TypeScript is a later, separate pass if wanted.
- Dev: Vite dev server proxies API routes to Flask `:5000`. Prod: `vite build --base=./` (already configured) → Flask serves `dist/` with an SPA fallback, and **falls back to the legacy HTML pages when `dist/` is absent** (strangler pattern: every deploy is zero-risk and reversible).

## R1 — SPA shell + router (replace the single-page root)

```diff
  package.json
-   "dependencies": { "react": "^19.1.0", "react-dom": "^19.1.0" },
+   "dependencies": { "react": "^19.1.0", "react-dom": "^19.1.0",
+                     "react-router-dom": "^7" },
```

`index.html` keeps `<div id="root">` + `/src/main.jsx`; `main.jsx` becomes the router host:

```jsx
// src/main.jsx — router host; calculator becomes a route, not the app
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Shell from './pages/Shell.jsx'
import Home from './pages/Home.jsx'
import FootingResultant from './pages/FootingResultant.jsx'   // existing main.jsx body, moved
import Automation from './pages/Automation.jsx'
import Calculator from './pages/Calculator.jsx'
import Components from './pages/Components.jsx'
import Intake from './pages/Intake.jsx'
import Console from './pages/Console.jsx'

createRoot(document.getElementById('root')).render(
  <BrowserRouter>
    <Routes>
      <Route element={<Shell />}>
        <Route path="/" element={<Home />} />                 // structcalc_landing.html
        <Route path="/calculator" element={<FootingResultant />} />
        <Route path="/components" element={<Components />} /> // components.html
        <Route path="/intake" element={<Intake />} />         // new_project/new_building.html
        <Route path="/console" element={<Console />} />       // ecc_console.html
        <Route path="/automation" element={<Automation />} /> // automation.html
      </Route>
    </Routes>
  </BrowserRouter>)
```

`Shell.jsx` is the nav bar mapping the current HTML pages' links, one nav item per migrated route, with legacy pages still linked until their route lands.

## R2 — one API client, enumerated

```js
// src/api.js — every Flask endpoint the SPA may call, in one place.
// Same-origin only (enterprise/offline); no CDNs, everything bundled.
const j = (r) => { if (!r.ok) throw new Error(`${r.status} ${r.statusText}`); return r.json() }

export const api = {
  basis:            () => fetch('/api/basis').then(j),
  strudsSections:   () => fetch('/api/struds/sections').then(j),
  parse:            (payload) => fetch('/parse', { method: 'POST', body: payload }).then(j),
  workflow:         (body) => fetch('/api/workflow', {
                      method: body ? 'POST' : 'GET',
                      headers: body ? { 'Content-Type': 'application/json' } : undefined,
                      body: body ? JSON.stringify(body) : undefined }).then(j),
  beamGroups:       (body) => fetch('/project/beam-groups', {
                      method: body ? 'POST' : 'GET',
                      headers: body ? { 'Content-Type': 'application/json' } : undefined,
                      body: body ? JSON.stringify(body) : undefined }).then(j),
  component:        (name, payload) => fetch(`/component/${name}`, {
                      method: 'POST', headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify(payload) }).then(j),
  automationState:  () => fetch('/api/automation/state').then(j),
  automationDiag:   () => fetch('/api/automation/diagnostics').then(j),
  pipelineRun:      (chain) => fetch('/api/pipeline/run', {
                      method: 'POST', headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ chain }) }).then(j),
  download:         (name) => `/download/${encodeURIComponent(name)}`,  // <a href>, not fetch
}
```

Error contract note for the backend: `app_server.py:573` already returns 503 with an install message for missing `pymupdf`/`ezdxf` — the client surfaces `error` strings verbatim; no new error mapping invention.

## R3 — Vite dev proxy + Flask SPA fallback

`vite.config.js` (new — the repo has none; only the CLI default):

```js
import { defineConfig } from 'vite'
export default defineConfig({
  base: './',
  server: { proxy: {
    '/api': 'http://127.0.0.1:5000',
    '/parse': 'http://127.0.0.1:5000',
    '/design': 'http://127.0.0.1:5000',
    '/components': 'http://127.0.0.1:5000',
    '/component': 'http://127.0.0.1:5000',
    '/project': 'http://127.0.0.1:5000',
    '/download': 'http://127.0.0.1:5000',
  } },
})
```

`app_server.py` — after all existing routes, before the launch block:

```python
# ── SPA (React/Vite build) with legacy fallback ─────────────────────────────
_DIST = Path(__file__).resolve().parent / "dist"

@app.route("/", defaults={"subpath": ""})
@app.route("/<path:subpath>")
def spa(subpath: str):
    """Serve the Vite build; fall back to the legacy HTML page when the
    build is absent, so every deploy is reversible."""
    candidate = _DIST / subpath
    if subpath and candidate.is_file():
        return send_from_directory(_DIST, subpath)
    index = _DIST / "index.html"
    if index.is_file():
        return send_from_directory(_DIST, "index.html")
    return send_from_directory(Path(__file__).resolve().parent, "structcalc_landing.html")
```

Register this **last** (Flask matches specific routes first, so `/api/*` etc. are untouched). `build --base=./` + this fallback means the same Flask server runs both worlds during migration.

## R4 — Automation dashboard first (highest value, real API)

`automation.html` → `pages/Automation.jsx`, consuming the three endpoints that already exist — including patch 008's `lane` field once B1.2 lands:

```jsx
export default function Automation() {
  const [state, setState] = useState(null)
  const [diag, setDiag] = useState(null)
  const [lane, setLane] = useState('dry')
  useEffect(() => {
    let alive = true
    const tick = () => Promise.all([api.automationState(), api.automationDiag()])
      .then(([s, d]) => { if (alive) { setState(s); setDiag(d) } }).catch(() => {})
    tick()
    const id = setInterval(tick, 2000)          // same cadence automation_state implies
    return () => { alive = false; clearInterval(id) }
  }, [])
  // render: status badge from STATUSES (RUNNING/WAITING/.../IDLE), stage
  // progress along STAGES, receipts, and the lane trigger:
  const trigger = (chain) => api.pipelineRun(chain).then((r) => setLane(r.lane ?? chain))
  // ...
}
```

`automation_state.py`'s docstring promises "never raises: a missing artefact yields an empty field" — the client can therefore render empty states directly without defensive gymnastics. Status badges map `STATUSES`/`STAGES` from the snapshot itself, so the SPA and the dashboard stay vocabulary-identical by construction.

## R5 — Calculators second (cheap: already client-side JS)

The footing resultant page *is* the template: `calculate.js`/`examples.js` are pure functions — move them verbatim under `src/lib/`, keep the canvas plan drawing. Each other calculator page follows if its HTML is likewise self-contained. **Rule:** if a page computes anything governed by IS codes, its compute stays in Python and the page calls `/component/<name>` instead — the client renders results, never derives them.

## R6 — Migration order + effort (honest)

| Order | Page(s) | Why this order | Effort |
|---|---|---|---|
| 1 | Automation dashboard | API complete; live operational value; lane visibility (A1.3 from 008) | ~1–2 days |
| 2 | Footing resultant | Already React — literally a move into the router | ~2 h |
| 3 | Calculators / component pages | `/component/<name>` endpoints exist | ~1 day each |
| 4 | Intake wizard (`new_project`/`new_building`) | Multi-step state; `/api/workflow` exists; largest surface | ~3–5 days |
| 5 | Console, PEB drawings, PDF drafting, deploy pack | Read-mostly over generated artifacts | ~2 days |
| — | TypeScript pass | Optional, after migration settles | separate |

Each step lands as its own commit in the 008 series style, with the application record.

## R7 — Honest limits of this patch

1. I verified the routes, `package.json`, and `main.jsx`; I did **not** read the ten legacy HTML pages' internals — whether they're jQuery, vanilla fetch, or form-POST based is unknown to me, so per-page porting is ADAPT against the endpoint contracts above, not transcriptions of my guesses.
2. `main.jsx`'s canvas drawing code is good as-is; do not "modernize" it in the migration commit — move, don't rewrite (same discipline as the delegation phase-by-phase rule).
3. Serving `dist/` through Flask means cache headers matter (`/assets/*` hashed → immutable; `index.html` → no-cache). One `send_from_directory` call can't express that; add a tiny `after_request` or explicit asset route when you land R3.
4. If the app is ever opened from `file://` (deploy_pack offline distribution), same-origin fetch breaks — confirm the distribution story is "Flask serves everything" before R1, otherwise `base=./` alone won't save you.

## What A-grade looks like after 009

The UI becomes reviewable like the solver lane now is: routed pages, one enumerated API client, computed values arriving only from Flask receipts/endpoints, and legacy HTML remaining as the instant rollback. The Python engines, automation, and drafting are untouched — which is precisely the enterprise property you want: the presentation can be rebuilt at will; the numbers cannot.

---

## Application record — patch-009 (applied with patch-010, 2026-12-28)

Round scope: R1 shell + router, R2 API client, R3 Vite config, R4 automation
dashboard, R5 calculator move. **Patch 010's "100% React" and legacy deletion
are NOT part of this round.** Graded honestly, requirement by requirement.

| Req | Status | Note |
|---|---|---|
| R1 SPA shell + router | **DONE (ADAPT)** | `main.jsx` is now the router host; `Shell.jsx` + `pages/*`. ADAPT: the SPA is hosted under the **existing `/app/` route**, not root. `app_server.py` already owns root plus ~11 legacy routes; a root SPA (patch text lines 127–138) would shadow them before patch 010's deletion lands. Router `basename` = `/app` in prod, `/` in dev. |
| R2 one API client | **DONE (ADAPT)** | `src/api.js` enumerates the same endpoints. ADAPT: `automationDiag` was `fetch(...).then(json)` in the patch text (line 91) but `/api/automation/diagnostics` returns a **zip file**, so a `.then(j)` would throw on JSON parse — corrected to return a URL string used as an `<a href>` (same as `download`). |
| R3 Vite proxy + Flask SPA fallback | **PARTIAL** | `vite.config.js` created verbatim (proxy to :5000). The **root-level** Flask SPA fallback was NOT added: it collides with the ~11 legacy routes until 010's deletion commit. The pre-existing `/app/` route already does file-then-index fallback, so the SPA serves correctly today. Cache headers (R7.3) not added. |
| R4 automation dashboard | **DONE** | `pages/Automation.jsx` ports `automation.html`'s structure: status badge, stage table, lane trigger, live log, error/recovery panel, deliverables, revisions — over the three existing endpoints. Reads only; never drives STRUDS. Needs `STATUS_CLASS` badge CSS (added to `style.css`). |
| R5 calculator move | **DONE** | `pages/FootingResultant.jsx` is the old `main.jsx` body moved **verbatim** (`calculate.js`/`examples.js` untouched; canvas `Plan` unchanged) — R7.2 "move, don't rewrite" honoured. |
| R6 migration order | n/a | Informational table; not an action item. |
| R7 honest limits | **HONOURED** | R7.1 (did not read legacy HTML internals → ADAPT, verified by grep) held: the port is against endpoint contracts, not guessed markup. R7.2 held. R7.4 (`file://` breaks same-origin fetch) re-flagged open below. |

### Evidence (all green unless stated)

- `pnpm build` → `dist/` rc0: `index.html` 0.35 kB, `assets/index-*.css` 6.99 kB, `assets/index-*.js` 281.17 kB. (Benign `use client` directive warnings from react-router.)
- Flask smoke (`app_server.app.test_client()`): `/app/` → 200 with `id="root"`; `/app/calculator` → 200 (SPA fallback); `/app/assets/index-*.js` → 200; `/api/automation/state` → 200; `/calculator` → 302 `Location: /app/`.
- `python tools/run_tests.py` → **38 passed** rc0.
- `python tools/gate_repo.py` → **22/22** rc0.
- `python tools/verify.py --phase lint / nav / design / prose` → rc0 each.
- `python tools/verify.py --phase test / test-slow` → **rc0** (`test` 735.9 s, `test-slow` 16.1 s).

### Bug found and fixed during application

`api.automationDiag()` (patch text line 91) parsed the diagnostics response as
JSON, but the endpoint streams a zip. Fixed to a URL string; this is a real
defect the patch text would have shipped.

### What is proven vs not (patch-009)

- **Proven:** the SPA builds and is served through Flask; the router resolves
  all six routes; the calculator still renders; the automation dashboard
  compiles and calls the same three endpoints.
- **Not proven:** feature parity of any ported page against its legacy HTML
  (no parity checklist was produced, and most legacy internals were not read —
  as R7.1 warned). Visual parity with `automation.html` was not pixel-checked;
  the `design` phase passes because the new CSS is tokens-only, not because the
  pages were scrutineered.
