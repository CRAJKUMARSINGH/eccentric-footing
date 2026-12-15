# Deploy — auto-struct.netlify.app

Static site. No build step, no Node required on the deploy target —
`site/` is plain HTML/CSS/JS and works fully offline once loaded.

## What is in the pack

```
auto-struct-pack/
  netlify.toml            — publish dir = site/, /calculator aliases, headers
  site/
    index.html            — eccentric footing calculator (fully client-side)
    landing.html          — Auto Struct project overview page
    _headers              — security headers (also covered by netlify.toml)
  DEPLOY-NETLIFY.md       — this file
  COMPONENT-ADDITION.md   — spec: "Add to project" binder accumulation
```

## Option A — Netlify Drop (fastest, no account CLI needed)

1. Extract this pack anywhere.
2. Go to <https://app.netlify.com/drop>
3. Drag the `auto-struct-pack/site` folder onto the page.
4. When asked for a site name, enter: **auto-struct**
   → live at <https://auto-struct.netlify.app>

## Option B — Netlify CLI (this machine has portable Node)

Portable Node lives at `C:\Users\Rajkumar\ll-node\node.exe`
(with `pnpm.cmd` beside it). From the repo root:

```bat
:: one-time: authenticate (opens browser)
C:\Users\Rajkumar\ll-node\node.exe C:\Users\Rajkumar\ll-node\pnpm.cmd dlx netlify-cli login

:: deploy the static site
C:\Users\Rajkumar\ll-node\node.exe C:\Users\Rajkumar\ll-node\pnpm.cmd dlx netlify-cli deploy --dir=site --prod

:: first deploy prompts for a site name — enter: auto-struct
:: subsequent deploys:  netlify deploy --dir=site --prod
```

If `pnpm dlx` is unavailable, install the CLI once via npm inside the
ll-node runtime or use any Node 18+ installation:

```bat
npm install -g netlify-cli
netlify login
netlify deploy --dir=site --prod
```

The repo's `netlify.toml` declares the publish directory:

```toml
[build]
publish = site
```

## Option C — Git-backed deploy (auto-deploys on every push)

1. <https://app.netlify.com/start> → **Import an existing project**.
2. Connect GitHub, pick `CRAJKUMARSINGH/eccentric-footing`.
3. Build settings:
   - Base directory: *(empty)*
   - Build command: *(empty)*
   - Publish directory: `site`
4. Site name: **auto-struct**.

Every push to `master`/`main` then redeploys automatically.

## Verify after deploy

- <https://auto-struct.netlify.app/> — calculator loads, plan SVG draws.
- <https://auto-struct.netlify.app/calculator/> — same page (alias).
- <https://auto-struct.netlify.app/landing.html> — project overview.

## Notes / limits

- The Flask backend (`app_server.py`, port 5000) is NOT part of this
  static deploy — the calculator needs no backend; the landing page is
  informational only.
- The STRUDS binder generator stays local:
  `cd struds-design-automation && python -m struds.web.app` → :8000.
