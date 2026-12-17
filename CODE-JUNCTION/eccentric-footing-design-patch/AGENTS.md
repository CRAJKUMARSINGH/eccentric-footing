# AGENTS.md — eccentric-footing

## Design system (mandatory for all UI work)

**Always read `DESIGN.md` before any UI, HTML, CSS, report-preview, calculator page, binder viewer, or landing-page work.**

Match its tokens, typography, spacing, components, and overall technical / plain-text-manual aesthetic.

### Project context (do not ignore)

This repo is a **technical civil / structural engineering tool**:
- RCC eccentric footing design (IS 456)
- STRUDS automation + pipeline
- Calculation binders (PDF A/B), schedules, drawings, DXF
- Web UI for uploading instruction files, running checks, generating binders
- Dense tables, precise numbers, engineering deliverables

It is **not** a consumer SaaS, marketing site, or playful product.

### Design rules for this domain

1. Prefer light / neutral backgrounds (`canvas: #fafafa`) with strong hierarchy and high contrast for tables, schedules, and calculation sheets.
2. Use the single 16 px monospace voice for body, labels, numbers, and table cells — this is intentional and matches engineering manuals.
3. Keep hairline 1 px borders, square (or near-square) corners, dotted rules, and ASCII-style diagrams where useful.
4. Reserve orange (`primary: #f35815`) only for primary actions (“Generate binder”, “Run check”, “Submit”).
5. Use blue (`link: #0b6ec5`) for navigational / secondary links and selected states.
6. Avoid heavy gradients, playful illustrations, neon accents, large display serifs, or marketing-style hero imagery — they clash with professional structural-engineering deliverables.
7. Keep the design system simple so generated PDFs, HTML summaries, and the web UI stay visually consistent.

### How to apply

- Landing / tool pages → follow PlanetScale page rhythm (yellow strip → nav → barred title → sections divided by dotted rules).
- Calculator / form UIs → use the form-panel, text-input, select-input, and button primitives.
- Report / binder previews → treat as dense tables + mono body; prefer `resource-table` / `feature-table` patterns.
- Any new component must be composed from existing tokens in `DESIGN.md`; do not invent new colors or type scales.

Source of design system: https://github.com/VoltAgent/awesome-design-md (PlanetScale entry)
Reference: https://getdesign.md/planetscale/design-md
