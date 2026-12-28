// Patch 009 R5 / patch 010 C1 — the footing resultant calculator, moved verbatim
// out of main.jsx into the router as /calculator. "Move, don't rewrite" (009 R7):
// the canvas drawing and the compute functions are unchanged; only the module
// boundary and the import paths differ.
import React, { useEffect, useRef, useState } from 'react'
import { calculate } from '../calculate.js'
import { blankLoad, examples } from '../examples.js'

const fmt = (n, digits = 3) => Number.isFinite(n) ? new Intl.NumberFormat('en', { maximumFractionDigits: digits }).format(n === 0 ? 0 : n) : '—'
const cornerNames = ['−X / −Y', '+X / −Y', '+X / +Y', '−X / +Y']
const u = { d: 'm', f: 'kN', m: 'kN·m', q: 'kPa' }

function Field({ label, unit, value, set, min }) {
  return <label className="field"><span>{label}</span><span className="entry"><input type="number" step="any" min={min} value={value} onChange={e => set(e.target.value)} /><small>{unit}</small></span></label>
}

function Plan({ length, width, result, unit }) {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current, ctx = canvas.getContext('2d')
    const w = canvas.width, h = canvas.height
    ctx.clearRect(0, 0, w, h)
    if (!(length > 0 && width > 0)) return
    const scale = Math.min(530 / length, 300 / width)
    const px = x => w / 2 + x * length * scale / 2, py = y => h / 2 - y * width * scale / 2
    const path = points => {
      ctx.beginPath()
      points.forEach(([x, y], i) => i ? ctx.lineTo(px(x), py(y)) : ctx.moveTo(px(x), py(y)))
      ctx.closePath()
    }
    const rect = [[-1, -1], [1, -1], [1, 1], [-1, 1]]
    path(rect)
    ctx.fillStyle = '#ebebeb'
    ctx.fill()
    if (result?.contact) {
      path(result.contact)
      ctx.fillStyle = '#ddf2ff'
      ctx.fill()
    }
    path(rect)
    ctx.strokeStyle = '#000000'; ctx.lineWidth = 2; ctx.stroke()
    ctx.strokeStyle = '#c1c1c1'; ctx.setLineDash([6, 5])
    ctx.beginPath(); ctx.moveTo(px(-1), py(0)); ctx.lineTo(px(1), py(0)); ctx.moveTo(px(0), py(-1)); ctx.lineTo(px(0), py(1)); ctx.stroke()
    path([[-1 / 3, 0], [0, 1 / 3], [1 / 3, 0], [0, -1 / 3]]); ctx.stroke(); ctx.setLineDash([])
    ctx.font = '16px ui-monospace,Consolas,monospace'; ctx.fillStyle = '#414141'
    ctx.fillText('+X', px(1) + 9, py(0) - 6); ctx.fillText('+Y', px(0) + 9, py(1) - 12)
    ctx.textAlign = 'center'
    ctx.fillText(fmt(length) + ' ' + unit, px(0), py(-1) + 30)
    ctx.save(); ctx.translate(px(-1) - 22, py(0)); ctx.rotate(-Math.PI / 2); ctx.fillText(fmt(width) + ' ' + unit, 0, 0); ctx.restore()
    ctx.textAlign = 'start'
    if (Number.isFinite(result?.ex) && Number.isFinite(result?.ey)) {
      const x = 2 * result.ex / length, y = 2 * result.ey / width
      const cx = px(x), cy = py(y)
      if (cx > 10 && cx < w - 10 && cy > 10 && cy < h - 10) {
        ctx.beginPath(); ctx.arc(cx, cy, 7, 0, 2 * Math.PI); ctx.fillStyle = '#f35815'; ctx.fill()
        ctx.strokeStyle = 'white'; ctx.stroke()
      }
    }
  }, [length, width, result, unit])
  return <canvas ref={ref} width="700" height="410" role="img" aria-label="Plan showing the rectangular footing, kern diamond, compression area and resultant location" />
}

export default function FootingResultant() {
  const [model, setModel] = useState(examples.biaxial)
  const [preset, setPreset] = useState('biaxial')
  const update = changes => { setModel({ ...model, ...changes }); setPreset('') }
  const setLoad = (index, key, value) => update({ loads: model.loads.map((load, i) => i === index ? { ...load, [key]: value } : load) })
  const values = [model.length, model.width, model.weight, ...model.loads.flatMap(load => Object.values(load))]
  const valid = values.every(v => v !== '' && Number.isFinite(Number(v))) && +model.length > 0 && +model.width > 0 && +model.weight >= 0 && model.loads.every(l => +l.h >= 0)
  const result = valid ? calculate({
    length: +model.length, width: +model.width, weight: +model.weight,
    loads: model.loads.map(load => Object.fromEntries(Object.entries(load).map(([k, v]) => [k, Number(v)])))
  }) : null
  const fields = [['p', 'Vertical force P', u.f], ['x', 'Offset X', u.d], ['y', 'Offset Y', u.d], ['h', 'Height above base', u.d],
  ['hx', 'Horizontal force Hx', u.f], ['hy', 'Horizontal force Hy', u.f], ['mx', 'Applied moment Mx', u.m], ['my', 'Applied moment My', u.m]]
  return <>
    <main>
      <div className="intro"><div><h1>Eccentric footing analysis</h1><p>Locate the load resultant and calculate gross soil contact pressure.</p></div>
        <label className="preset">Worked example<select value={preset} onChange={e => { setPreset(e.target.value); setModel(examples[e.target.value]) }}>
          <option value="" disabled>Custom inputs</option>{Object.entries(examples).map(([key, e]) => <option value={key} key={key}>{e.label}</option>)}</select></label>
      </div>
      <div className="layout">
        <div className="stack">
          <section><div className="sectionHead"><h2>Footing geometry</h2></div>
            <div className="fields">
              <Field label="Length along X" unit={u.d} value={model.length} set={length => update({ length })} min="0" />
              <Field label="Width along Y" unit={u.d} value={model.width} set={width => update({ width })} min="0" />
              <Field label="Centered weight" unit={u.f} value={model.weight} set={weight => update({ weight })} min="0" />
            </div>
            <p className="note">Include centered footing, cover and surcharge weights here.</p>
          </section>
          <section><div className="sectionHead"><h2>Applied loads</h2><button onClick={() => update({ loads: [...model.loads, { ...blankLoad }] })}>+ Add load</button></div>
            <p className="note">Use downward-positive vertical forces, signed offsets from the footing center, and right-hand-rule moments with Z upward.</p><p className="note edgeNote">For a column face flush with an edge, use the signed offset to the column centerline. Along X, the offset magnitude is (footing length − column size along X) / 2. Along Y, use the footing width and column size along Y. For a corner column, enter both offsets on the same load row. Add each other column on its own row.</p>
            {model.loads.map((load, i) => <fieldset key={i}><legend>Load {i + 1}</legend>
              {model.loads.length > 1 && <button className="remove" aria-label={`Remove load ${i + 1}`} onClick={() => update({ loads: model.loads.filter((_, j) => j !== i) })}>Remove</button>}
              <div className="fields">{fields.map(([key, label, unit]) => <Field key={key} label={label} unit={unit} value={load[key]} set={v => setLoad(i, key, v)} min={key === 'h' ? 0 : undefined} />)}</div>
            </fieldset>)}
          </section>
        </div>
        <div className="stack">
          <section><div className="sectionHead"><h2>Resultant</h2><span role="status" className={result?.status === 'Full contact' ? 'pill good' : 'pill'}>{result?.status ?? 'Check inputs'}</span></div>
            {!result && <p className="note">Enter finite loads, positive plan dimensions, and nonnegative height and centered weight.</p>}
            <div className="metrics">
              {[[result?.P, 'Vertical resultant', u.f], [result?.ex, 'Offset along X', u.d], [result?.ey, 'Offset along Y', u.d]].map(([value, label, unit]) => <div key={label}><span>{label}</span><strong>{fmt(value)} <small>{unit}</small></strong></div>)}
            </div>
            <div className="plan"><Plan length={Number(model.length)} width={Number(model.width)} result={result} unit={u.d} /></div>
            <div className="legend"><span><i className="dot" />Resultant</span><span><i className="swatch" />Compression</span><span><i className="dash" />Kern boundary</span></div>
          </section>
          <section><div className="sectionHead"><h2>Gross contact pressure</h2><span className="note">{result?.fraction == null ? '—' : fmt(result.fraction * 100, 1) + '% contact'}</span></div>
            <div className="metrics two"><div><span>Maximum pressure</span><strong>{fmt(result?.qmax)} <small>{u.q}</small></strong></div><div><span>Minimum pressure</span><strong>{fmt(result?.qmin)} <small>{u.q}</small></strong></div></div>
            <table><thead><tr><th>Corner</th><th>Pressure ({u.q})</th></tr></thead><tbody>{cornerNames.map((name, i) => <tr key={name}><td>{name}</td><td>{fmt(result?.pressures?.[i])}</td></tr>)}</tbody></table>
          </section>
        </div>
      </div>
      <section className="derivation"><h2>Calculation derivation</h2>
        <div className="equations"><div><h3>Reduce loads to the base</h3><code>P = W + ΣPᵢ<br />Mx = Σ(Mxᵢ − yᵢPᵢ − hᵢHyᵢ)<br />My = Σ(Myᵢ + xᵢPᵢ + hᵢHxᵢ)</code><p>Mx = {fmt(result?.Mx)} {u.m} · My = {fmt(result?.My)} {u.m}</p></div>
          <div><h3>Locate the resultant</h3><code>eₓ = My / P<br />eᵧ = −Mx / P<br />K = 6|eₓ|/L + 6|eᵧ|/B</code><p>K = {fmt(result?.kern)} · Full contact for K ≤ 1</p></div>
          <div><h3>Balance soil pressure</h3><code>q = max(0, a + bx + cy)<br />∫q dA = P<br />∫xq dA = My, ∫yq dA = −Mx</code><p>Rigid base with compression-only linear soil pressure. Scope covers resultant and bearing pressure analysis.</p></div></div>
      </section>
    </main>
  </>
}
