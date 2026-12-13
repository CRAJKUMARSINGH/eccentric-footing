import { fmt } from '../../utils/footing/design'
import type { DesignResult } from '../../utils/footing/types'

interface Props {
  result: DesignResult
}

/** Plan schematic: footing outline, column, resultant and critical sections. */
export function FootingSchematic({ result }: Props) {
  const { inputs, service, dL, factored } = result
  const L = inputs.footingL
  const B = inputs.footingB
  const dLm = dL / 1000

  // Resultant position (from centre, on the compressed-corner side of each axis).
  const signL = service.compressedCorner.includes('−L') ? -1 : 1
  const signB = service.compressedCorner.includes('−B') ? -1 : 1
  const xR = signL * service.eL
  const yR = signB * service.eB

  const W = 420
  const H = 300
  const pad = 46
  const scale = Math.min((W - 2 * pad) / L, (H - 2 * pad) / B)
  const px = (x: number) => W / 2 + x * scale
  const py = (y: number) => H / 2 - y * scale

  const colCx = inputs.colOffsetL / 1000
  const colCy = inputs.colOffsetB / 1000
  const colW = (inputs.colL / 1000) * scale
  const colH = (inputs.colB / 1000) * scale

  const faceHi = colCx + inputs.colL / 2000
  const faceLo = colCx - inputs.colL / 2000
  const shearHi = Math.min(faceHi + dLm, L / 2)
  const shearLo = Math.max(faceLo - dLm, -L / 2)
  const half = dLm / 2
  const punchX0 = Math.max(faceLo - half, -L / 2)
  const punchX1 = Math.min(faceHi + half, L / 2)
  const punchY0 = Math.max(colCy - inputs.colB / 2000 - half, -B / 2)
  const punchY1 = Math.min(colCy + inputs.colB / 2000 + half, B / 2)

  // Contact region: full span on axes without eccentricity; otherwise anchored
  // at the compressed corner reported by the contact evidence.
  const contactX0 = service.eL === 0 ? -L / 2 : signL > 0 ? L / 2 - service.effectiveL : -L / 2
  const contactX1 = service.eL === 0 ? L / 2 : signL > 0 ? L / 2 : -L / 2 + service.effectiveL
  const contactY0 = service.eB === 0 ? -B / 2 : signB > 0 ? B / 2 - service.effectiveB : -B / 2
  const contactY1 = service.eB === 0 ? B / 2 : signB > 0 ? B / 2 : -B / 2 + service.effectiveB

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Footing plan schematic">
      {/* Contact region shading */}
      <rect
        x={px(contactX0)}
        y={py(contactY1)}
        width={Math.max(contactX1 - contactX0, 0) * scale}
        height={Math.max(contactY1 - contactY0, 0) * scale}
        className="fill-accent"
        opacity={0.7}
      />
      {/* Footing outline */}
      <rect x={px(-L / 2)} y={py(B / 2)} width={L * scale} height={B * scale} className="fill-card stroke-foreground" strokeWidth={1.6} />
      {/* Critical sections: flexure faces */}
      <line x1={px(faceHi)} y1={py(B / 2)} x2={px(faceHi)} y2={py(-B / 2)} className="stroke-primary" strokeWidth={1.4} strokeDasharray="5 3" />
      <line x1={px(faceLo)} y1={py(B / 2)} x2={px(faceLo)} y2={py(-B / 2)} className="stroke-primary" strokeWidth={1.4} strokeDasharray="5 3" />
      {/* One-way shear sections at d */}
      <line x1={px(shearHi)} y1={py(B / 2)} x2={px(shearHi)} y2={py(-B / 2)} className="stroke-warning" strokeWidth={1.4} strokeDasharray="2 3" />
      <line x1={px(shearLo)} y1={py(B / 2)} x2={px(shearLo)} y2={py(-B / 2)} className="stroke-warning" strokeWidth={1.4} strokeDasharray="2 3" />
      {/* Punching perimeter */}
      <rect
        x={px(punchX0)}
        y={py(punchY1)}
        width={(punchX1 - punchX0) * scale}
        height={(punchY1 - punchY0) * scale}
        fill="none"
        className="stroke-destructive"
        strokeWidth={1.4}
        strokeDasharray="4 2"
      />
      {/* Column */}
      <rect
        x={px(colCx) - colW / 2}
        y={py(colCy) - colH / 2}
        width={colW}
        height={colH}
        className="fill-foreground stroke-foreground"
        fillOpacity={0.85}
      />
      {/* Resultant */}
      <g>
        <line x1={px(xR)} y1={py(yR)} x2={px(xR)} y2={py(yR) - 22} className="stroke-destructive" strokeWidth={2} />
        <polygon points={`${px(xR)},${py(yR) - 30} ${px(xR) - 4},${py(yR) - 20} ${px(xR) + 4},${py(yR) - 20}`} className="fill-destructive" />
      </g>
      {/* Labels */}
      <text x={px(-L / 2)} y={py(-B / 2) + 16} className="fill-current text-muted-foreground" style={{ fontSize: 10 }}>
        L = {fmt(L, 2)} m
      </text>
      <text x={px(L / 2) + 5} y={py(0) + 3} className="fill-current text-muted-foreground" style={{ fontSize: 10 }}>
        B = {fmt(B, 2)} m
      </text>
      <text x={px(xR) + 6} y={py(yR) - 26} className="fill-current text-muted-foreground" style={{ fontSize: 10 }}>
        P @ e = {fmt(xR, 3)} m · corner {service.compressedCorner}
      </text>
      {/* Legend */}
      <g style={{ fontSize: 9.5 }}>
        <line x1={12} y1={12} x2={30} y2={12} className="stroke-primary" strokeWidth={1.4} strokeDasharray="5 3" />
        <text x={34} y={15} className="fill-current text-muted-foreground">column face (flexure)</text>
        <line x1={12} y1={26} x2={30} y2={26} className="stroke-warning" strokeWidth={1.4} strokeDasharray="2 3" />
        <text x={34} y={29} className="fill-current text-muted-foreground">one-way shear @ d = {fmt(dL, 0)} mm</text>
        <line x1={12} y1={40} x2={30} y2={40} className="stroke-destructive" strokeWidth={1.4} strokeDasharray="4 2" />
        <text x={34} y={43} className="fill-current text-muted-foreground">punching perimeter @ d/2</text>
      </g>
      <text x={W - pad} y={H - 6} textAnchor="end" className="fill-current text-muted-foreground" style={{ fontSize: 10 }}>
        Factored peak {fmt(factored.qMax, 1)} kPa · regime: {service.regime.split(' (')[0]?.toLowerCase() ?? ''}
      </text>
    </svg>
  )
}
