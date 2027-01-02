# Migration parity — legacy HTML vs React SPA (C5.1 checklist)

Patch 010 stopped the React cutover at the foundation and carried five gaps
forward. Patch 012 **freezes** the cutover at that point (ADR 0009) instead of
finishing it: the surface gap changes how pages look, not whether a design run
can be trusted, and the legacy pages still work. This file is the C5.1 parity
checklist the C5.3 deletion commit needs before it may delete anything.

## The ten surfaces

| Legacy HTML | Route | React today | Parity | Blocks C5.3? |
|---|---|---|---|---|
| `structcalc_landing.html` | `/` | legacy (Flask) | n/a — landing | yes |
| `index.html` + `src/main.jsx` | `/calculator` → `/app/` | **React 19.1** | done | no |
| `new_project.html` | `/projects/new` | legacy | not ported | yes |
| `new_building.html` | `/projects/:id/building` | legacy | not ported | yes |
| `components.html` | `/components` | legacy | not ported (gap 1) | yes |
| `footing_calculator.html` | `/components/footing` | legacy | server-computed | yes |
| `ecc_console.html` | `/console` | legacy | not ported (gap 1) | yes |
| `automation.html` | `/automation` | legacy | not ported | yes |
| `peb_drawings.html` | `/peb/drawings` | legacy | needs `/preview` (gap 2) | yes |
| `pdf_drafting.html` | `/drafting/pdf` | legacy | needs `/preview` (gap 2) | yes |
| `deploy_pack.html` | `/deploy` | legacy | needs the C4 decision (gap 4) | yes |

Only `/calculator` is fully React. Until every "Blocks C5.3? yes" row is `done`
and the C5.2 route-coverage gate passes, **no legacy HTML may be deleted** and
`app_server.py` keeps serving it. The C5.2 gate is deliberately **not** added in
patch 012: it must land in the same commit as the C5.3 deletion, or it fails the
whole time legacy pages are still intentionally served.

## Gaps carried forward (unchanged by the freeze)

1. Port `/components`, `/intake`, `/console` — or accept this checklist as the
   justification for leaving them legacy. **Accepted as legacy (frozen).**
2. `/preview/<artifact>` DXF→SVG endpoint (C2) and the React viewers.
   **Deferred.** Adding a second renderer without an owner risks drift from the
   one engine that owns DXF truth (`scripts/collect_struds_binders.py`).
3. This file. **Done.** The C5.2 route gate still waits for the C5.3 commit.
4. The C4 offline-distribution decision. **Resolved — Flask-served** (ADR 0009);
   `file://` breaks the same-origin fetches the SPA needs.
5. Vitest smoke for the four stateful pages. **Deferred with the cutover.**

## How to un-freeze

Reverse the freeze only when the cutover is the work in hand, not alongside a
solver/pipeline change: port the gaps 1–2 surfaces, add the Vitest smoke, then
land C5.1 (this checklist green), C5.2 (the route gate) and C5.3 (the deletion)
in one reviewable sequence. See ADR 0009.
