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
  workflow: (body) =>
    fetch('/api/workflow', body ? json(body) : undefined).then(j),
  beamGroups: (body) =>
    fetch('/project/beam-groups', body ? json(body) : undefined).then(j),
  component: (name, payload) =>
    fetch(`/component/${name}`, json(payload)).then(j),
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
}
