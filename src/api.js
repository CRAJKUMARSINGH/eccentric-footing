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

const json = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  basis: () => fetch('/api/basis').then(j),
  strudsSections: () => fetch('/api/struds/sections').then(j),
  parse: (payload) => fetch('/parse', { method: 'POST', body: payload }).then(j),
  // register() answers 409 with the server's validation reason in its body;
  // surface that, not just "409 CONFLICT" (same shape as pipelineRun below).
  workflow: (body) =>
    fetch('/api/workflow', body ? json(body) : undefined).then(async (r) => {
      const payload = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(payload.error || `${r.status} ${r.statusText}`)
      return payload
    }),
  beamGroups: (body) =>
    fetch('/project/beam-groups', body ? json(body) : undefined).then(j),
  // REGISTRY module index: name -> one-line description.
  components: () => fetch('/components').then(j),
  // A refused pad answers 422 with its reason (and last attempt) in the body.
  component: (name, payload) =>
    fetch(`/component/${name}`, json(payload)).then(async (r) => {
      const body = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
      return body
    }),
  runs: () => fetch('/api/runs').then(j),
  review: () => fetch('/api/review').then(j),
  automationState: () => fetch('/api/automation/state', { cache: 'no-store' }).then(j),
  // diagnostics is a zip file, not JSON: it is an anchor target, like download.
  automationDiag: () => '/api/automation/diagnostics',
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

  // PEB (patch 010 C1, legacy peb_drawings.html): the bundled portal-frame
  // portfolio and its screening drawing sheets. The component renders only;
  // every sheet, dimension and section comes from peb/drawings.py.
  pebExamples: () => fetch('/api/peb/examples', { cache: 'no-store' }).then(j),
  pebDrawings: (name) =>
    fetch(`/api/peb/drawings/${encodeURIComponent(name)}`, { cache: 'no-store' })
      .then(async (r) => {
        const body = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
        return body
      }),
  // PDF / DXF exports stay anchors, like download() above.
  pebExport: (name, ext) =>
    `/api/peb/drawings/${encodeURIComponent(name)}.${ext}`,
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
