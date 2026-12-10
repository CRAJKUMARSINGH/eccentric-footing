# _archive

Dead / superseded scaffolds, kept for reference only. Nothing here is wired
into the running application.

## `web/` — Astro + Tailwind landing scaffold (ARCHIVED)

- Origin: generated from `ATTACHED ASSETS/1.txt` (the 7-week automation build pack).
- Why archived: this is a **content-site** scaffold (`.astro` pages, islands of
  interactivity), the opposite shape to this tool. Every real screen here is an
  interactive form, so Astro would need a framework island anyway — a build step
  without removing the need for a framework.

### Decision (2026-12-10)

The interactive stack for this project stays **Flask + plain HTML/CSS/JS**:

- The intelligence (footing design, eccentricity checks, pressure distribution)
  lives in Python, not the DOM — so React's client-state value proposition does
  not apply.
- No build step, no `node_modules`, works offline, and does not rot the way
  churning JS frameworks do.
- The `web/` Astro scaffold is self-contained (only internal `.astro` imports);
  no Python/Flask code references it.

Do not revive this scaffold. If richer interactivity is ever needed, prefer
vanilla JS + inline SVG, or htmx/Alpine (no build step), and keep Python
authoritative.
