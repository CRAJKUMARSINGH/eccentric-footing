# 0009 — Offline distribution is Flask-served, not serverless

- **Status:** Accepted
- **Date:** 2027-01-01
- **Reviewer:** Rajkumar
- **Supersedes:** —
- **Superseded-by:** —

## Context
Patch 009 R7 / patch-010 C4 left one open question: how the React SPA (`dist/`) is
distributed offline. The compute layer — STRUDWIN 2009 GUI automation, STAAD and
the IS 456 / IS 875 engines — runs as Windows desktop processes and cannot run in
a browser, an edge function or any serverless host. The SPA calls same-origin
endpoints (`/api/*`, `/preview/*`, `/component/*`), and `file://` breaks
same-origin fetch. The product is used offline from a site office, started with
one command (`python app_server.py`).

## Decision
Offline distribution is Flask-served: `app_server` serves both `dist/` (the SPA)
and the API on one origin. No serverless wrapper for the tool.

- The SPA is served by Flask from the same origin as every `/api/*` call.
- Static / serverless hosting is reserved for the public front door (the Netlify
  `site/` deploy, D-10), which never computes.
- The invariant "the client renders; the server computes" (patch-010 C8) holds:
  no design formula or code-clause constant leaves Python.
- If a no-terminal, single-installer distribution is later required, the path is
  an Electron/Tauri (or PyInstaller) wrapper around the same Flask server — a
  packaging change, not a serverless rewrite.

## Alternatives
- **Serverless wrapper (static host plus functions).** Cannot run STRUDWIN/STAAD
  automation, needs network access, and forces compute into JavaScript — the
  correctness fork forbidden on a structural-safety product. Lost on physical
  feasibility.
- **`file://` static bundle.** Breaks same-origin fetch; explicitly unsupported
  by patch-010 C4. Lost on feasibility.
- **Electron/Tauri now.** Correct long term for a no-terminal install but out of
  scope before the cutover point of no return; recorded as the future path, not
  adopted now.

## Consequences
- One process, one origin, zero cloud credentials for the design workflow.
- The offline pack must bundle Python and its dependencies; "just open
  `index.html`" is not a supported distribution.
- The public landing may still be static / serverless; the two surfaces stay
  separate and must not be conflated.
- Closes DUE-TASKS S8 and unblocks the patch-010 C5 cutover (S6).
