// Dimensioned plan and section drawing (SVG) for Strudwin modules.

export interface PlanFooting {
  x0: number // m, from the drawing's left datum
  x1: number
  y0: number
  y1: number
  label?: string
}

export interface PlanColumn {
  cx: number // m centre
  cy: number
  w: number // m along x
  h: number // m along y
  label?: string
}

export interface PlanDim {
  from: number // m
  to: number
  label: string
  atY: number // m position of the dimension line (below/above plan)
  side?: 'below' | 'above'
}

export interface PlanSpec {
  footings: PlanFooting[]
  columns: PlanColumn[]
  beam?: { x0: number; x1: number; cy: number; w: number } | undefined
  contact?: { x0: number; x1: number; y0: number; y1: number } | undefined
  dims: PlanDim[]
}

export interface SectionSpec {
  width: number // m (footing width in section)
  h: number // mm thickness
  colWidth: number // mm (column/stem width at top)
  cover: number // mm
  barDia: number // mm
  barCount: number // bars shown along the width
  colHeightAbove: number // mm of column stub shown
  label?: string | undefined
}

const DIM_EXT = 10 // px extension of dimension lines beyond points

function DimLine({ x1, x2, y, y2: yEnd, label, flip = false, vertical = false }: { x1: number; x2: number; y: number; y2?: number; label: string; flip?: boolean; vertical?: boolean }) {
  const mid = vertical ? (y + (yEnd ?? y)) / 2 : (x1 + x2) / 2
  if (vertical) {
    const ye = yEnd ?? y
    return (
      <g>
        <line x1={x1} y1={y} x2={x1} y2={ye} stroke="hsl(var(--muted-foreground))" strokeWidth={0.8} />
        <line x1={x1 - DIM_EXT} y1={y} x2={x1 + DIM_EXT} y2={y} stroke="hsl(var(--muted-foreground))" strokeWidth={0.8} />
        <line x1={x1 - DIM_EXT} y1={ye} x2={x1 + DIM_EXT} y2={ye} stroke="hsl(var(--muted-foreground))" strokeWidth={0.8} />
        <text x={x1 - 4} y={(y + ye) / 2} textAnchor="end" style={{ fontSize: 9.5 }} fill="hsl(var(--foreground))" transform={`rotate(-90 ${x1 - 4} ${(y + ye) / 2})`}>
          {label}
        </text>
      </g>
    )
  }
  return (
    <g>
      <line x1={x1} y1={y} x2={x2} y2={y} stroke="hsl(var(--muted-foreground))" strokeWidth={0.8} />
      <line x1={x1} y1={y - (flip ? -DIM_EXT : DIM_EXT)} x2={x1} y2={y + (flip ? DIM_EXT : -DIM_EXT)} stroke="hsl(var(--muted-foreground))" strokeWidth={0.8} />
      <line x1={x2} y1={y - (flip ? -DIM_EXT : DIM_EXT)} x2={x2} y2={y + (flip ? DIM_EXT : -DIM_EXT)} stroke="hsl(var(--muted-foreground))" strokeWidth={0.8} />
      <text x={mid} y={y + (flip ? 10 : -4)} textAnchor="middle" style={{ fontSize: 9.5 }} fill="hsl(var(--foreground))">
        {label}
      </text>
    </g>
  )
}

export function PlanView({ spec, height = 260 }: { spec: PlanSpec; height?: number }) {
  const allX = [...spec.footings.flatMap((f) => [f.x0, f.x1]), ...(spec.dims.flatMap((d) => [d.from, d.to]))]
  const allY = spec.footings.flatMap((f) => [f.y0, f.y1])
  const minX = Math.min(...allX)
  const maxX = Math.max(...allX)
  const minY = Math.min(...allY)
  const maxY = Math.max(...allY)
  const W = 560
  const pad = 56
  const spanX = Math.max(maxX - minX, 0.001)
  const spanY = Math.max(maxY - minY, 0.001)
  const scale = Math.min((W - 2 * pad) / spanX, (height - 2 * pad) / spanY)
  const px = (x: number) => pad + (x - minX) * scale
  const py = (y: number) => height / 2 - ((y - (minY + maxY) / 2) * scale)

  const dimY = (d: PlanDim) => py(d.atY)

  return (
    <svg viewBox={`0 0 ${W} ${height}`} className="w-full" role="img" aria-label="Footing plan with dimensions">
      {spec.contact && (
        <rect
          x={px(spec.contact.x0)}
          y={py(spec.contact.y1)}
          width={Math.max(spec.contact.x1 - spec.contact.x0, 0) * scale}
          height={Math.max(spec.contact.y1 - spec.contact.y0, 0) * scale}
          className="fill-accent"
          opacity={0.7}
        />
      )}
      {spec.beam && (
        <rect
          x={px(spec.beam.x0)}
          y={py(spec.beam.cy + spec.beam.w / 2)}
          width={(spec.beam.x1 - spec.beam.x0) * scale}
          height={spec.beam.w * scale}
          className="fill-secondary stroke-foreground"
          strokeWidth={1}
        />
      )}
      {spec.footings.map((f, i) => (
        <g key={i}>
          <rect x={px(f.x0)} y={py(f.y1)} width={(f.x1 - f.x0) * scale} height={(f.y1 - f.y0) * scale} className="fill-card stroke-foreground" strokeWidth={1.6} />
          {f.label && (
            <text x={px((f.x0 + f.x1) / 2)} y={py(f.y0) - 4} textAnchor="middle" style={{ fontSize: 10 }} fill="hsl(var(--muted-foreground))">
              {f.label}
            </text>
          )}
        </g>
      ))}
      {spec.columns.map((c, i) => (
        <g key={i}>
          <rect x={px(c.cx) - (c.w * scale) / 2} y={py(c.cy) - (c.h * scale) / 2} width={c.w * scale} height={c.h * scale} className="fill-foreground" fillOpacity={0.85} />
          {c.label && (
            <text x={px(c.cx)} y={py(c.cy) + 3} textAnchor="middle" style={{ fontSize: 8.5 }} fill="hsl(var(--primary-foreground))">
              {c.label}
            </text>
          )}
        </g>
      ))}
      {spec.dims.map((d, i) => (
        <DimLine key={i} x1={px(d.from)} x2={px(d.to)} y={dimY(d)} label={d.label} flip={d.side === 'above'} />
      ))}
    </svg>
  )
}

export function SectionView({ spec, height = 220 }: { spec: SectionSpec; height?: number }) {
  const W = 560
  const pad = 56
  const widthM = spec.width
  const totalHM = (spec.h + spec.colHeightAbove) / 1000
  const scale = Math.min((W - 2 * pad) / widthM, (height - 2 * pad) / totalHM)
  const cx = W / 2
  const groundY = height - pad // top of footing
  const bottomY = groundY - (spec.h / 1000) * scale
  const colTopY = bottomY - (spec.colHeightAbove / 1000) * scale
  const px = (xFrac: number) => cx + (xFrac - 0.5) * widthM * scale

  const coverY = groundY - (spec.cover / 1000) * scale
  const barR = Math.max((spec.barDia / 1000) * scale * 2.5, 2)
  const colHalfPx = (spec.colWidth / 1000 / 2) * scale

  return (
    <svg viewBox={`0 0 ${W} ${height}`} className="w-full" role="img" aria-label="Footing section with dimensions">
      {/* Ground / soil line */}
      <line x1={pad - 16} y1={groundY - (spec.h / 1000) * scale - 2} x2={W - pad + 16} y2={groundY - (spec.h / 1000) * scale - 2} stroke="hsl(var(--muted-foreground))" strokeWidth={0.7} strokeDasharray="4 3" />
      {/* Footing slab */}
      <rect x={px(0)} y={bottomY} width={widthM * scale} height={(spec.h / 1000) * scale} className="fill-card stroke-foreground" strokeWidth={1.6} />
      {/* Column stub */}
      <rect x={cx - colHalfPx} y={colTopY} width={colHalfPx * 2} height={groundY - colTopY} className="fill-secondary stroke-foreground" strokeWidth={1.2} />
      {/* Bottom bars */}
      {Array.from({ length: spec.barCount }, (_, i) => {
        const x = px((i + 1) / (spec.barCount + 1))
        return <circle key={i} cx={x} cy={coverY - barR} r={barR} fill="none" stroke="hsl(var(--foreground))" strokeWidth={1.1} />
      })}
      {/* Bar line connecting */}
      <line x1={px(0) + 4} y1={coverY - barR} x2={px(1) - 4} y2={coverY - barR} stroke="hsl(var(--foreground))" strokeWidth={0.9} />
      {/* Dimensions */}
      <DimLine x1={px(0)} x2={px(1)} y={bottomY + 18} label={`${spec.width.toFixed(2)} m`} />
      <DimLine x1={cx - colHalfPx} x2={cx + colHalfPx} y={colTopY - 12} label={`${spec.colWidth} mm`} />
      <DimLine x1={px(1) + 16} x2={px(1) + 16} y={bottomY} y2={groundY} label={`${spec.h} mm`} vertical />
      {/* Labels */}
      <text x={px(0)} y={coverY + 14} style={{ fontSize: 9 }} fill="hsl(var(--muted-foreground))">
        cover {spec.cover} mm · {spec.barCount}–{spec.barDia} mm Ø bottom
      </text>
      {spec.label && (
        <text x={pad} y={pad - 6} style={{ fontSize: 10 }} fill="hsl(var(--muted-foreground))">
          {spec.label}
        </text>
      )}
    </svg>
  )
}
