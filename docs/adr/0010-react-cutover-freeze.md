# 0010 — Freeze the React cutover at the foundation

- **Status:** Accepted
- **Date:** 2027-01-02
- **Reviewer:** CODE-JUNCTION patch-012
- **Supersedes:** —
- **Superseded-by:** —

## Context

Patch 009 moved the footing calculator to React 19.1; patch 010 planned a total
cutover (`CODE-JUNCTION/patch-010-full-react.md` C1–C8) but stopped at the
foundation and carried five gaps forward (its §"Gaps carried to the next patch").
Two of those gaps are decisions, not code:

- **C4 — offline distribution.** The SPA needs same-origin fetches for
  `/api/*`; a static `file://` copy cannot make them.
- **C5 — cutover protocol.** Deleting the ten legacy HTML files breaks
  `tests/test_nav_contract.py` and the ~11 still-working Flask routes other
  layers (`site/`, Netlify, the console) depend on, unless the C5.1 parity
  checklist and the C5.2 route-coverage gate both exist first.

The cutover changes how pages look. Every other item in the patch-011 §9 list
changes whether a design run can be trusted. Re-litigating the cutover alongside
solver work is how half-migrated surfaces ship.

## Decision

**Freeze the React cutover at the foundation.** The legacy HTML pages stay
served by Flask and stay authoritative. `docs/migration-parity.md` is the C5.1
parity checklist and records the freeze. Un-freezing is its own reviewed
sequence (port gaps 1–2, add Vitest, then land C5.1 → C5.2 → C5.3).

ADR 0009 remains unchanged. **Offline distribution stays Flask-served** (`python app_server.py` → `:5000`).
No serverless wrapper: the SPA's fetches must be same-origin, and a `file://`
bundle cannot provide that.

## Alternatives

- **Finish the cutover now.** Lost: it breaks the nav-contract tests and the
  still-used Flask routes until parity + route gate land, and it competes with
  the solver-state work that actually gates trust.
- **Delete the legacy HTML and regenerate all routes in React.** Lost: no
  parity checklist, so behaviour silently diverges page by page.
- **Serverless/`file://` distribution (C4).** Lost: breaks same-origin fetches;
  the API layer is Python.

## Consequences

- The repo keeps two UI stacks (React at `/app/`, legacy elsewhere). That is the
  accepted cost; it is stable, not half-built.
- `tests/test_nav_contract.py` and the Flask routes stay green — the freeze is
  what keeps them green.
- The C5.2 route gate is **not** added until the C5.3 deletion commit, so it
  never fails while legacy pages are intentionally served.
- Reversing the freeze is an explicit, reviewable sequence, not an ambient task.
