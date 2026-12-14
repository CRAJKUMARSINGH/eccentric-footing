# Component addition — "Add to project" accumulation and strap auto-suggest

**Spec.** This closes the open question raised during the component-designer work:
*should the "Add to project" action accumulate designed components into a
schedule / binder entry?* **Answer: yes.** This document specifies the data
shape, the endpoints, the binder integration and the tests to add. It is a spec
— the endpoints below are not yet coded.

Designers live in `src/struds/components/` and dispatch through `REGISTRY`
(`staircase`, `lift_well`, `shear_wall`, `eccentric_footing`,
`combined_footing_screen`, `strap_footing_screen`, `combined_footing`,
`strap_footing`). Each designer is a pure
`design(**inputs) -> dict` returning geometry, reinforcement and a
`checks` / `feasible` verdict — the exact payload "Add to project" accumulates.

## 1. Project state

One JSON file per project, written atomically beside the binder outputs:

```
RAJAT VILLA/project_state.json
```

```jsonc
{
  "project": "P-1042",
  "rev": "R1",
  "updated_utc": "2026-12-13T09:15:00Z",
  "components": [
    {
      "id": "CMP-0007",              // server-issued, stable
      "kind": "eccentric_footing",   // REGISTRY key
      "mark": "FG4",                 // user mark, unique per kind
      "added_utc": "2026-12-13T09:14:02Z",
      "inputs": { "...": "..." },    // the designer kwargs
      "result": { "...": "..." },    // the designer's return dict
      "feasible": false,
      "checks": [ { "name": "punching", "demand": 612.0, "capacity": 540.0,
                    "ratio": 1.13, "status": "FAIL" } ],
      "sheet": { "schedule": "FOOTING_SCHEDULE", "detail": "FOOTING_DETAIL" },
      "binder": ["A", "B"],          // which binders carry it
      "strap_required": true         // §2
    }
  ]
}
```

`mark` must be unique per `kind`; a duplicate returns `409`. `result` is stored
verbatim so the schedule can be regenerated without re-running the designer.

## 2. Strap auto-suggest (`strap_required`)

When a boundary pad reports **infeasible bearing** — the cover-only overhang
leaves the kern, so partial contact has no stable solution — set
`strap_required: true` and raise a banner on the component page:

> **Strap beam required** — this pad's resultant falls outside the kern
> (partial contact). Open the strap designer with FG4 pre-filled.

Clicking the banner opens `strap_footing_screen` with the failing pad's
`inputs` already loaded, so the engineer completes rather than re-enters the
geometry. The flag is advisory and never auto-changes the pad.

## 3. Endpoints (Flask, `app_server.py`)

| Method | Path | Body / query | Returns |
| --- | --- | --- | --- |
| `GET` | `/project` | — | full `project_state.json` |
| `GET` | `/project/components` | — | `{components: [...]}` |
| `POST` | `/project/components` | `{kind, mark, inputs}` | `201 {component}` · `400` bad payload · `404` unknown kind · `409` duplicate mark · `422` designer raised |
| `DELETE` | `/project/components/<id>` | — | `204` · `404` |
| `POST` | `/project/components/<id>/binder` | `{binders: ["A","B"]}` | `200 {file, size}` |

`kind` must exist in `REGISTRY`; the route dispatches
`REGISTRY[kind][0](**inputs)` and stores both `inputs` and `result`. All writes
go through a temp-file + `os.replace` so a crash never leaves a half-written
state file.

## 4. Binder integration

- The `FOOTING_SCHEDULE` / `FOOTING_DETAIL` sheet types (see
  `docs/instruction-spec.md`) render one row and one detail block per component,
  grouped by `mark` and sorted by `sheet.schedule`.
- Binder **A** (Design & Detailing Set) includes the calculation page for each
  component; Binder **B** (Construction Issue Set) includes only the schedule /
  detail sheets. Both obey `docs/BINDER-SPEC.md` (A4 landscape, 15 mm, B&W, ≥ 70 %).
- A component whose `result` is missing or whose `feasible` is `false` still
  appears in the schedule but is flagged, never silently dropped.

## 5. Tests to add

- `POST /project/components` with a valid `eccentric_footing` payload → `201`,
  state file grows by one.
- Duplicate `mark` for the same `kind` → `409`.
- Unknown `kind` → `404`; malformed `inputs` → `422` (designer raised).
- Infeasible boundary pad → `strap_required: true` in the stored component and
  the banner payload.
- `POST .../binder` builds a binder whose schedule row count equals the number
  of components with a schedule sheet.
- Atomic write: interrupting before `os.replace` leaves the previous state
  intact.

## Related inputs

Registry: `src/struds/components/__init__.py` · Designer page: `components.html`
(`/design/`) · Sheets/binder verbs: `docs/instruction-spec.md`,
`docs/BINDER-SPEC.md` · Strap system: `docs/5-WEEK-PLAN.md`.
