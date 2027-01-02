// Patch 009 R2 — the single enumerated API client for the SPA.
//
// Rule (patch 010 C8, enforced in review): the client renders; the server
// computes. No design formula or code-clause constant lives in a .jsx file;
// anything governed by an IS code is fetched from a Flask endpoint.
//
// Same-origin only (enterprise/offline); no CDNs, everything bundled. Every
// endpoint listed here is one that app_server.py already serves.
const j = (r) => {
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json()
}

// Like j(), but a failed response still carries {error} that is worth showing
// (the multipart upload routes answer 400/413/422/503 with a reason).
const replyJson = async (r) => {
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
  return body
}

// Server-provided download name from Content-Disposition, else undefined.
const filenameOf = (r) => {
  const cd = r.headers.get('content-disposition') || ''
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd)
  return m ? decodeURIComponent(m[1]) : undefined
}

const json = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  basis: () => fetch('/api/basis').then(j),
  strudsSections: () => fetch('/api/struds/sections').then(j),
  parse: (payload) => fetch('/parse', { method: 'POST', body: payload }).then(j),
  workflow: (body) =>
    fetch('/api/workflow', body ? json(body) : undefined).then(replyJson),
  beamGroups: (body) =>
    fetch('/project/beam-groups', body ? json(body) : undefined).then(j),
  component: (name, payload) =>
    fetch(`/component/${name}`, json(payload)).then(replyJson),
  automationState: () => fetch('/api/automation/state', { cache: 'no-store' }).then(j),
  // diagnostics is a zip file, not JSON: it is an anchor target, like download.
  automationDiag: () => '/api/automation/diagnostics',
  // Patch 011 E5 — the read-only solver verdict (READY / BUSY / UNPINNED /
  // UNAVAILABLE). Read by the Shell so it is visible on every route, not only
  // inside the automation dashboard, and again by the lane trigger.
  solver: () => fetch('/api/solver', { cache: 'no-store' }).then(j),
  // Patch 011: a refusal (409 busy / not ready, 400 no intake) carries the
  // server's reason in its JSON body; surface that, not just "409 CONFLICT".
  pipelineRun: (chain, intake) =>
    fetch('/api/pipeline/run', json(intake ? { chain, intake } : { chain }))
      .then(async (r) => {
        const body = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
        return body
      }),
  // downloads are anchors, not XHR: the browser's download manager streams
  // large PDF binders natively (patch 010 C3).
  download: (name) => `/download/${encodeURIComponent(name)}`,

  // ── patch 012: the remaining legacy surfaces, now JSON-backed ───────────────
  // Component designer (/design/) — the list, one run, and the project register.
  components: () => fetch('/components').then(j),
  saveComponent: (body) => fetch('/project/components', json(body)).then(j),
  projectComponents: () => fetch('/project/components').then(j),
  buildBinder: (id, binders) =>
    fetch(`/project/components/${encodeURIComponent(id)}/binder`,
          json({ binders })).then(j),
  // Intake (/new-project): multipart upload of the floor workbook. The server
  // answers JSON; a 4xx/5xx still carries {error}, so surface that text.
  newProject: (form) =>
    fetch('/new-project', { method: 'POST', body: form }).then(replyJson),
  // Drafting (/drafting): multipart; `preview` returns JSON, `export`/`handoff`
  // return a file — the caller branches on the resolved content type.
  drafting: (form) =>
    fetch('/drafting', { method: 'POST', body: form }).then(async (r) => {
      if (r.ok && (r.headers.get('content-type') || '').includes('json')) {
        return { kind: 'json', data: await r.json() }
      }
      if (r.ok) {
        return { kind: 'file', blob: await r.blob(),
                 name: filenameOf(r) || 'pdf-drafting-review.dxf' }
      }
      const body = await r.json().catch(() => ({}))
      throw new Error(body.error || `${r.status} ${r.statusText}`)
    }),
  draftingSample: () => fetch('/drafting/sample').then((r) => r.text()),
  // PEB drawings (peb_drawings.html).
  pebExamples: () => fetch('/api/peb/examples').then(j),
  pebDrawings: (name) =>
    fetch(`/api/peb/drawings/${encodeURIComponent(name)}`).then(j),
  pebExport: (name, fmt) =>
    `/api/peb/drawings/${encodeURIComponent(name)}.${fmt}`,
  // Deploy pack (deploy_pack.html).
  deployPack: () => fetch('/api/deploy-pack').then(j),
  // Console (ecc_console.html).
  review: () => fetch('/api/review').then(j),
  runs: () => fetch('/api/runs').then(j),
  // Artifact preview (patch 012 C2) — an <img src>, not XHR.
  preview: (artifact) =>
    `/preview/${String(artifact).split('/').map(encodeURIComponent).join('/')}`,
  // The STAAD input for a bundled frame lives on the examples endpoint.
  pebInput: (name, fmt = 'std') =>
    `/api/peb/examples/${encodeURIComponent(name)}.${fmt}`,
  // One-click optimisation (patch 010 C8): the server searches the section /
  // haunch / bay catalogue and returns the ranked candidates. The page only
  // renders the table; no utilisation or clause is computed here.
  pebOptimize: (name) =>
    fetch(`/api/peb/optimize/${encodeURIComponent(name)}`, { cache: 'no-store' })
      .then(async (r) => {
        const body = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
        return body
      }),
  // The ranked candidate sheet is a CSV anchor, like the drawing exports.
  pebOptimizeCsv: (name) =>
    `/api/peb/optimize/${encodeURIComponent(name)}.csv`,
  // Purlin / girt screening (patch 010 C8): the server sizes hot-rolled SHS
  // (IS 800) against cold-formed Z (IS 801) for a given span / spacing / roof
  // load and returns the ranked rows plus the verdict. The page only renders.
  pebPurlins: (params) => {
    const q = new URLSearchParams()
    Object.entries(params || {}).forEach(([k, v]) => {
      if (v !== '' && v !== null && v !== undefined) q.set(k, v)
    })
    return fetch(`/api/peb/purlins?${q}`, { cache: 'no-store' }).then(async (r) => {
      const body = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
      return body
    })
  },
}
