// Patch 012 C1 — Deploy pack, ported from deploy_pack.html.
//
// Lists the offline archive members (GET /api/deploy-pack) with a copy button,
// so the pack can be rebuilt without the archive file itself.
import { useEffect, useState } from 'react'
import { api } from '../api.js'

const bytes = (n) => (n < 1024 ? `${n} B` : `${(n / 1024).toFixed(1)} KB`)

export default function Deploy() {
  const [data, setData] = useState(null)
  const [open, setOpen] = useState({})
  const [copied, setCopied] = useState('')
  const [err, setErr] = useState(null)

  useEffect(() => {
    api.deployPack().then((d) => setData(d)).catch((e) => setErr(String(e)))
  }, [])

  const copy = (name, text) => {
    const done = () => { setCopied(name); setTimeout(() => setCopied(''), 1200) }
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => {})
    }
  }

  const files = data?.files || []

  return (
    <main>
      <h1>Offline deploy pack</h1>
      <p className="lede">
        Every file in <code>{data?.zip_name || 'the deploy archive'}</code> ({data?.count ?? 0}{' '}
        files, {bytes(data?.total_bytes || 0)}), with the scripts to rebuild it on a
        disconnected machine.
      </p>
      <hr className="rule" />

      {err && <p className="crash">{err}</p>}

      {files.map((f, i) => (
        <div className="panel" key={f.name}>
          <div className="row">
            <button className="btn-outline"
                    onClick={() => setOpen((o) => ({ ...o, [f.name]: !o[f.name] }))}
                    aria-expanded={Boolean(open[f.name])}>
              {open[f.name] ? '▾' : '▸'} {f.name}
            </button>
            <span className="muted">{bytes(f.bytes)}</span>
            {i === 0 && <span className="tag">start here</span>}
            <button className="btn-outline" onClick={() => copy(f.name, f.text)}>
              {copied === f.name ? 'Copied' : 'Copy'}
            </button>
          </div>
          {open[f.name] && <pre>{f.text}</pre>}
        </div>
      ))}
      {data && !files.length && <p className="muted">The deploy manifest is empty.</p>}
    </main>
  )
}
