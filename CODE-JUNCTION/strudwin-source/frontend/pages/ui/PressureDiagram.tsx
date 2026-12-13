import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, ReferenceLine } from 'recharts'
import { fmt } from '../../utils/footing/design'
import type { DesignResult } from '../../utils/footing/types'

interface Props {
  result: DesignResult
}

/** Pressure distribution along the eccentricity axis (L), sampled on the
 *  high-pressure edge line, service vs factored. */
export function PressureDiagram({ result }: Props) {
  const { service, factored, inputs } = result
  const L = inputs.footingL
  // Sample along the compressed-corner edge (the high-pressure side).
  const signB = service.compressedCorner.includes('−B') ? -1 : 1
  const n = 48
  const ySample = service.eB > 0 ? (signB * inputs.footingB) / 2 : 0

  const data = Array.from({ length: n + 1 }, (_, i) => {
    const x = -L / 2 + (L * i) / n
    return {
      pos: Math.round(x * 1000) / 1000,
      service: Math.round(service.qAt(x, ySample) * 10) / 10,
      factored: Math.round(factored.qAt(x, ySample) * 10) / 10,
    }
  })

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
          <XAxis
            dataKey="pos"
            type="number"
            domain={[-L / 2, L / 2]}
            tickFormatter={(v: number) => v.toFixed(1)}
            tick={{ fontSize: 11 }}
            stroke="hsl(var(--muted-foreground))"
            label={{ value: 'along L (m)', position: 'insideBottomRight', offset: -2, style: { fontSize: 11 } }}
          />
          <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" tickFormatter={(v: number) => v.toFixed(0)} />
          <Tooltip
            contentStyle={{ fontSize: 12, background: 'hsl(var(--popover))', border: '1px solid hsl(var(--border))', borderRadius: 8 }}
            formatter={(value) => `${Number(value).toFixed(1)} kPa`}
            labelFormatter={(l) => `x = ${Number(l).toFixed(2)} m`}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <ReferenceLine y={inputs.sbc} stroke="hsl(var(--warning))" strokeDasharray="6 4" label={{ value: `SBC ${inputs.sbc} kPa`, position: 'insideTopRight', style: { fontSize: 10 } }} />
          <Area type="monotone" dataKey="service" name="Service pressure" stroke="hsl(var(--chart-1))" fill="hsl(var(--chart-1))" fillOpacity={0.15} strokeWidth={2} isAnimationActive={false} />
          <Area type="monotone" dataKey="factored" name="Factored pressure" stroke="hsl(var(--chart-3))" fill="hsl(var(--chart-3))" fillOpacity={0.1} strokeWidth={2} strokeDasharray="5 3" isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
      <p className="text-[11px] text-muted-foreground mt-1">
        Sampled along the high-pressure edge (y = {fmt(ySample, 2)} m). Service peak {fmt(service.qMax, 1)} kPa vs SBC {fmt(inputs.sbc, 1)} kPa.
      </p>
    </div>
  )
}
