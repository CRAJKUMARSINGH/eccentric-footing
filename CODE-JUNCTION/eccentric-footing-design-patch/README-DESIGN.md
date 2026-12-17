# Design system for eccentric-footing

## Recommendation

**Adopt PlanetScale** from [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md).

### Why PlanetScale (instead of the Together AI suggestion in the previous guide)

| Criterion | PlanetScale | Together AI | Linear | Retool |
|-----------|-------------|-------------|--------|--------|
| Dense tables / calculation sheets | Excellent (mono 16 px, hairline grids) | Good | Fair (dark) | Good |
| Engineering-manual feel | Best | Strong (blueprint) | Minimal / product | Internal-tool |
| Printable PDF / binder consistency | High (light canvas) | Medium (dark+light bands) | Low (near-black) | Medium |
| Precise numbers readability | Highest | High | High | High |
| Avoids marketing chrome | Yes | Some gradient chrome | Yes | Some glass art |

PlanetScale’s plain-text manual aesthetic (single 16 px monospace, 1 px boxes, dotted rules, ASCII diagrams, orange-only actions) maps directly onto:

- IS 456 calculation sheets
- Footing schedules
- STRUDS input / output review tables
- Binder A/B HTML previews
- Instruction-file validators

## How to install this patch

1. Copy `DESIGN.md` into the **root** of `https://github.com/CRAJKUMARSINGH/eccentric-footing`.
2. Copy (or merge) `AGENTS.md` into the repo root (or your existing agents instruction file).
3. Tell every coding agent (Cursor, Claude Code, Codex, etc.):

   > Always read DESIGN.md before any UI work. Match its tokens, typography, spacing, components, and overall technical / plain-text-manual aesthetic.

4. Optional: run `npx getdesign@latest add planetscale` if you prefer the getdesign.md CLI flow.

## Files in this zip

```
DESIGN.md          ← full PlanetScale design system (drop into repo root)
AGENTS.md          ← agent instructions tailored to eccentric-footing
README-DESIGN.md   ← this file
```

## Quick visual keywords for agents

- Off-white canvas `#fafafa`
- Monospace 16 px everywhere
- 1 px square borders, shared edges
- Orange `#f35815` for primary actions only
- Blue `#0b6ec5` for links / selected
- Yellow strip for announcements
- Dotted rules and box-drawing characters welcome
- No large display headlines, no gradients, no illustrations

## Source

- Collection: https://github.com/VoltAgent/awesome-design-md
- PlanetScale DESIGN.md: https://github.com/VoltAgent/awesome-design-md/tree/main/design-md/planetscale
- Live reference: https://getdesign.md/planetscale/design-md
