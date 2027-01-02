# Patch 010 — 100% React: full UI cutover, legacy HTML deleted

## What "100%" honestly means — stated once, firmly

**Yes to 100% of every user-facing surface.** After this patch, the browser renders *everything*: no legacy HTML page remains served, no jQuery/vanilla fallback exists, `dist/` is the entire UI.

**No to one thing:** the design engines, STRUDS/STAAD automation, and drafting do not become JavaScript. Not "for now" — **ever**, and not for tooling reasons:

1. *Correctness fork:* the same eccentric footing designed by two engines (Python + a JS port) will eventually disagree on an edge case, and nobody will know which answer is right. On a structural-safety product that failure mode is unacceptable.
2. *Physical impossibility:* `strudwin.exe` GUI automation runs on Windows desktops. A browser cannot do it, in any framework.
3. *What the user loses if we tried:* IS-456/IS-875 single-source-of-truth, the pinned-solver receipts, the pt2 golden baselines — the entire audit chain from patches 002–008.

So "100% React" = **100% UI + 100% of what a browser can physically do, with Python behind the API for everything it cannot.** Every surface the user touches is React; every number they trust is computed once, in Python. That is the strongest form of the request that survives engineering scrutiny.

## C1 — Complete route map: all ten HTML files → routes

| Legacy HTML | Route | API consumed | Notes |
|---|---|---|---|
| `structcalc_landing.html` | `/` | — | Home/landing |
| `index.html` + `src/main.jsx` | `/calculator` | *(none — pure client)* | Existing React page, moved into router |
| `new_project.html` | `/projects/new` | `/api/workflow` (POST) | Intake wizard step 1 |
| `new_building.html` | `/projects/:id/building` | `/api/workflow`, `/api/basis` | Intake wizard step 2 |
| `components.html` | `/components` | `/components` (GET) | Module index |
| `footing_calculator.html` | `/components/footing` | `/component/footing` (POST) | Server-computed |
| `ecc_console.html` | `/console` | `/api/automation/diagnostics`, receipts | Console |
| `automation.html` | `/automation` | `/api/automation/state`, `/api/automation/diagnostics`, `/api/pipeline/run` | Patch 009 R4 |
| `peb_drawings.html` | `/peb/drawings` | `/download/…` (artifacts) | Viewer, see C3 |
| `pdf_drafting.html` | `/drafting/pdf` | generated artifacts | Viewer |
| `deploy_pack.html` | `/deploy` | pack manifest endpoint | See C4 |

Routes missing a backing endpoint today are **added to Flask as thin reads** (e.g. a pack-manifest listing) — never computed client-side.

## C2 — Artifact viewing without a DXF parser in the browser

The browser never parses DXF — the repo already contains the converter. `scripts/collect_struds_binders.py` uses `ezdxf.addons.drawing` (Frontend/RenderContext) to render DXF → PDF/PNG. Formalize it:

```python
# app_server.py — preview endpoint
@app.get("/preview/<path:artifact>")
def preview_artifact(artifact: str):
    """DXF/PDF artifact → SVG/PNG for the SPA viewer. Server-side render;
    the browser never parses DXF. Cached by artifact mtime."""
    src = _resolve_artifact(artifact)                 # ADAPT: your artifact root policy
    svg = _render_cache(src, mtime=src.stat().st_mtime)
    if svg is None:
        import ezdxf
        from ezdxf.addons.drawing import Frontend, RenderContext
        doc = ezdxf.readfile(src)
        msp = doc.modelspace()
        front = Frontend(RenderContext(doc), _SvgBackend())   # ADAPT: backend of choice
        front.draw_layout(msp)
        svg = front.backend.get_string(doc.dxftype())          # per ezdxf docs
        _render_cache_put(src, svg)
    return Response(svg, mimetype="image/svg+xml")
```

The React viewer (`/peb/drawings`, `/drafting/pdf`) is then an `<img>`/`<object>` + zoom/pan — pure presentation. This keeps "100% React" true for the *surface* while the *rendering* stays in the one engine that owns DXF truth.

## C3 — Downloads: anchors, not fetch

`/download/<filename>` stays an `<a href>` (or `URL.createObjectURL` after a same-origin fetch) — the browser's download manager, not an XHR, so large PDF binders stream natively. React component:

```jsx
export const DownloadLink = ({ name, children }) => (
  <a className="download-link" href={api.download(name)} download>{children}</a>
)
```

## C4 — Deploy pack: the last HTML page is a build target

`deploy_pack.html` exists to assemble offline deliverables. Under 100% React it becomes a route over the same API; if `make_pack.py` needs a UI at all it gets `/deploy` + a POST endpoint. **Decision required (the one open question from 009 R7):** offline distribution must be Flask-served (`app_server` on the machine) — `file://` breaks same-origin fetch and is not supported by this design. Confirm that before cutover; if a truly serverless distribution is required, that is a different architecture conversation (Electron/Tauri wrapper), not a patch.

> **Resolved 2027-01-01 (ADR 0009): Flask-served confirmed.** `app_server` serves
> `dist/` and the API on one origin; no serverless wrapper for the tool (static
> Netlify hosting stays for the public front door only). A no-terminal install,
> if ever needed, is an Electron/Tauri wrapper around the same Flask server.
> Closes DUE-TASKS S8 and clears the way for the C5 cutover (S6).

## C5 — Cutover protocol: parity, then delete

1. **Parity checklist per page** (the discipline that prevents silent feature loss): for each legacy HTML, list every input, every endpoint call, every link. The React route is "done" only when every line is checked off. Template goes in `docs/migration-parity.md`; the application record links it.
2. **Route-coverage gate** (new, in the gate suite):
   ```python
   def test_no_legacy_html_served(app_client):
       for page in ("structcalc_landing.html", "automation.html", "components.html",
                    "new_project.html", "new_building.html", "ecc_console.html",
                    "footing_calculator.html", "peb_drawings.html",
                    "pdf_drafting.html", "deploy_pack.html"):
           r = app_client.get(f"/{page}")
           assert r.status_code == 200 and b"id=\"root\"" in r.data, (
               f"{page} still served as legacy HTML — cutover incomplete")
   ```
   This test *is* the definition of "100% React": the SPA fallback answers for every legacy filename, and it fails while any legacy page is still reachable directly.
3. **Delete the legacy files in one final commit** (`git rm` of the ten HTML files plus any orphaned JS/CSS they referenced), after the gate is green. Git history keeps them; nothing else does. Do not keep "just in case" copies in-tree — that is how legacy grows back.
4. **Sweep for references:** `grep -rn "structcalc_landing\|automation\.html\|new_project\.html\|…" --include='*.py' --include='*.md' --include='Makefile'` — `app_server.py` fallback (C5.2 removes it), `make_pack.py`, `scripts/`, `Makefile`, `docs/` all updated in the same commit so no dead link survives.

## C6 — Testing posture after cutover

- **pytest (Python)** — untouched, still the correctness gate; gains the C5.2 route test and preview-endpoint tests (render a known DXF fixture → assert non-empty SVG, deterministic bytes per patch-009's `write_fixed_meta_data_for_testing` note in `drawings.py`).
- **Vitest (new, minimal)** — component smoke for the four stateful pages (Automation polling, Intake wizard steps, calculator field validation, console receipt rendering). Keep it under ~10 files; this is a UI smoke, not a second correctness engine.
- **No Playwright/E2E yet** — single-user desktop app; add it only if regressions across pages start appearing that unit smoke misses.

## C7 — Effort and sequencing (revised from 009's table now that cutover is total)

| Step | Scope | Effort |
|---|---|---|
| 1 | R1–R3 of 009 (shell, api.js, proxy, Flask fallback) + Automation + calculator move | 2–3 days |
| 2 | Calculators + components pages over `/component/<name>` | 2–3 days |
| 3 | Intake wizard (biggest state machine; `/api/workflow`) | 3–5 days |
| 4 | Console + viewers + `/preview` endpoint | 2 days |
| 5 | Deploy-pack route + pack endpoint | 1 day |
| 6 | Parity audit + route gate + legacy deletion commit | 1 day |
| | **Total** | **~2–3 focused weeks** |

Steps 1–2 are shippable independently (the fallback keeps everything working between commits); step 6 is the point of no return and should not be rushed.

## C8 — What stays true afterwards

- The audit chain from patches 002–008 is untouched: receipts, pins, preflight, lane flags, session locks all keep working behind the SPA.
- The one architectural invariant to defend in review forever: **the client renders; the server computes.** Any future PR that puts a code-clause constant or a design formula in a `.jsx` file gets rejected on that single rule — it's the whole ballgame.

---

## Application record — patch-010 (applied with patch-009, 2026-12-28)

Honest headline: **patch 010 was NOT applied.** This round applied the
patch-009 foundation (see that file's record). "100% React" is a stated ~2–3
week cutover (C7) whose point of no return is the legacy-deletion commit (C5.3);
none of it landed. What follows is a requirement-by-requirement grade of 010.

| Req | Status | Note |
|---|---|---|
| C1 full route map (10 HTML files) | **PARTIAL** | 6 routes scaffolded under `/app/`: Home `/`, `/calculator`, `/components`, `/automation`, `/intake`, `/console`. **Only `/calculator` and `/automation` are real ports.** `/components`, `/intake`, `/console` are explicit **"NOT YET PORTED" placeholders** that link to the live legacy pages — not fake ports. The 010-specific routes (`/projects/new`, `/projects/:id/building`, `/components/footing`, `/peb/drawings`, `/drafting/pdf`, `/deploy`) are **not** scaffolded. Route paths do **not** match C1's table (ADAPT). |
| C2 server-side DXF→SVG `/preview` endpoint | **NOT DONE** | No `/preview/<artifact>` route, no `_render_cache`. The browser still has no artifact viewer. |
| C3 downloads as anchors | **DONE** | `api.download(name)` returns a URL string (never fetched); the automation diagnostics link is an `<a>` to the zip endpoint. Matches C3/C8. |
| C4 deploy-pack route + offline decision | **NOT DONE** | No `/deploy` route/endpoint. **The C4 decision is still open:** offline distribution must be Flask-served (`file://` breaks same-origin fetch). Unresolved — carried forward. |
| C5 cutover protocol (parity → gate → delete) | **NOT DONE** | No `docs/migration-parity.md`. No `test_no_legacy_html_served` gate (correctly **not** added — it must only land with C5.3, otherwise it fails while legacy pages are still intentionally served). Legacy HTML **not** deleted; `app_server.py` still serves `automation.html`, `components.html`, etc. directly. |
| C6 testing posture (Vitest ≤10 files) | **NOT DONE** | No Vitest, no component smoke. pytest unchanged. |
| C7 effort/sequencing | n/a | Informational; step 1 is the part that landed. |
| C8 invariant "client renders; server computes" | **HONOURED** | No code-clause constant or design formula in any `.jsx`; `api.js` carries the rule as a comment; every value on the ported pages arrives from a Flask endpoint. |

### Verification run for this round

- `python tools/verify.py --phase lint / nav / design / prose` → rc0 each.
- `python tools/verify.py --phase test` (full `pytest tests/ -q`) → **rc0** (735.9 s); `test-slow` → **rc0** (16.1 s); `test-struds` (live desktop, OPTIONAL) not run — it needs the STRUDS machine and never completes off it (unchanged from the 008 record).
- `python tools/gate_repo.py` 22/22 rc0; `python tools/run_tests.py` 38 passed rc0.

### Why 010 is legitimately deferred (not dodged)

C5.3 deletes the ten legacy HTML files in one commit; doing that now would break
`tests/test_nav_contract.py` (`PAGES`/`test_page_itself_loads`) and the ~11
still-working Flask routes that other layers (`site/`, Netlify, the console)
depend on. 010 explicitly gates that deletion behind a green route-coverage
gate (C5.2) **and** a per-page parity checklist (C5.1) — neither exists yet, so
the honest move is to stop at the foundation rather than delete surfaces the
repo still uses.

### Gaps carried to the next patch

1. Port `/components`, `/intake`, `/console`. — **DONE** (2027-01-01); see `docs/migration-parity.md`.
2. Add the `/preview/<artifact>` DXF→SVG endpoint (C2) and the React viewers. — endpoint **DONE** (S5); React viewers still pending.
3. Produce `docs/migration-parity.md`; add the C5.2 route gate **only** in the C5.3 deletion commit. — parity doc **DONE**; route gate pending with S6.
4. Resolve the C4 offline-distribution decision (Flask-served vs serverless wrapper). — **DONE** (2027-01-01): **Flask-served**, ADR 0009.
5. Vitest smoke for the four stateful pages. — OPEN (S7).
