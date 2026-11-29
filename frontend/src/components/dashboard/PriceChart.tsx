import { useState } from 'react'
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from 'recharts'
import { Sparkles, RefreshCw, ArrowUpRight, ArrowDownRight } from 'lucide-react'
import { MarketBar } from '../../types/market'

type Overlay = 'NONE' | 'BB' | 'EMA' | 'RSI'
type Range = '24H' | '7D' | '14D'

interface PriceChartProps {
  bars: MarketBar[]
  symbol: string
  currentPrice: number
  change24h: number
  onRunForecast?: () => void
  generating?: boolean
}

const OVERLAYS: { id: Overlay; label: string }[] = [
  { id: 'BB', label: 'Bollinger' },
  { id: 'EMA', label: 'EMA 20/50' },
  { id: 'RSI', label: 'RSI 14' },
  { id: 'NONE', label: 'Clean' },
]

const RANGES: { id: Range; label: string; hours: number }[] = [
  { id: '24H', label: '24H', hours: 24 },
  { id: '7D', label: '7D', hours: 24 * 7 },
  { id: '14D', label: '14D', hours: 24 * 14 },
]

function ChartTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null
  const point = payload[0]?.payload ?? {}
  return (
    <div className="min-w-[184px] rounded-lg border border-brand-lineStrong bg-[#0B121D] px-3 py-2.5 shadow-lift">
      <div className="num mb-2 text-[11px] uppercase tracking-wider text-brand-muted">{label}</div>
      <div className="space-y-1">
        {payload.map((entry: any) => (
          <div key={entry.dataKey} className="flex items-center justify-between gap-5 text-[11px]">
            <span className="flex items-center gap-1.5 text-brand-muted">
              <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: entry.color }} />
              {String(entry.name).toUpperCase()}
            </span>
            <span className="num font-semibold text-brand-chalk">
              {entry.dataKey === 'rsi_14' ? Number(entry.value).toFixed(1) : `$${Number(entry.value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
            </span>
          </div>
        ))}
      </div>
      {point.volume !== undefined && (
        <div className="mt-2 border-t border-brand-line pt-2 text-[11px] text-brand-muted">
          Volume <span className="num ml-1 text-brand-chalk">{Number(point.volume).toLocaleString(undefined, { maximumFractionDigits: 0 })}</span>
        </div>
      )}
    </div>
  )
}

export function PriceChart({ bars, symbol, currentPrice, change24h, onRunForecast, generating = false }: PriceChartProps) {
  const [activeOverlay, setActiveOverlay] = useState<Overlay>('BB')
  const [range, setRange] = useState<Range>('14D')

  const visibleBars = (() => {
    if (bars.length === 0) return []
    const hours = RANGES.find((r) => r.id === range)?.hours ?? 24 * 14
    const latest = new Date(bars[bars.length - 1].timestamp).getTime()
    const cutoff = latest - hours * 3_600_000
    const filtered = bars.filter((bar) => new Date(bar.timestamp).getTime() >= cutoff)
    return filtered.length > 1 ? filtered : bars.slice(-24)
  })()

  const formattedData = visibleBars.map((bar) => ({
    ...bar,
    displayTime: new Date(bar.timestamp).toLocaleDateString([], {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
    }),
  }))

  const isPositive = change24h >= 0
  const first = visibleBars[0]?.close
  const last = visibleBars[visibleBars.length - 1]?.close
  const rangeChange = first && last ? ((last - first) / first) * 100 : null

  if (bars.length === 0) {
    return (
      <section className="panel flex h-[420px] flex-col items-center justify-center gap-3 text-center">
        <div className="rounded-lg border border-brand-line bg-brand-raised p-3 text-brand-muted">No verified price history returned for this asset.</div>
        <p className="max-w-sm text-xs text-brand-muted">The chart will populate when the market feed supplies bars. Nothing is estimated or substituted.</p>
      </section>
    )
  }

  return (
    <section className="panel overflow-hidden">
      <div className="flex flex-col gap-5 border-b border-brand-line px-5 py-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="num text-lg font-semibold tracking-tight text-brand-chalk">{symbol}/USD</span>
            <span className={`chip ${isPositive ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive' : 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative'}`}>
              {isPositive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
              <span className="num">{isPositive ? '+' : ''}{change24h.toFixed(2)}%</span>
            </span>
            <span className="data-label">24H</span>
          </div>
          <div className="num mt-2 text-[34px] font-semibold leading-none text-brand-chalk">
            ${currentPrice.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })}
          </div>
          <div className="mt-2 flex items-center gap-3 text-[11px] text-brand-muted">
            <span>{range} window</span>
            {rangeChange !== null && (
              <span className={`num ${rangeChange >= 0 ? 'text-brand-positive' : 'text-brand-negative'}`}>
                {rangeChange >= 0 ? '+' : ''}{rangeChange.toFixed(2)}% over {visibleBars.length} bars
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="segmented" role="group" aria-label="Chart range">
            {RANGES.map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => setRange(r.id)}
                aria-pressed={range === r.id}
                className={`segment ${range === r.id ? 'segment-active' : ''}`}
              >
                {r.label}
              </button>
            ))}
          </div>
          <div className="segmented" role="group" aria-label="Technical overlay">
            {OVERLAYS.map((overlay) => (
              <button
                key={overlay.id}
                type="button"
                onClick={() => setActiveOverlay(overlay.id)}
                aria-pressed={activeOverlay === overlay.id}
                className={`segment ${activeOverlay === overlay.id ? 'segment-active' : ''}`}
              >
                {overlay.label}
              </button>
            ))}
          </div>
          {onRunForecast && (
            <button id="generate-forecast-btn" type="button" onClick={onRunForecast} disabled={generating} className="btn-primary">
              {generating ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {generating ? 'Running' : 'Run forecast'}
            </button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 border-b border-brand-line/70 bg-[#0B121D] px-5 py-2.5 text-[11px] text-brand-muted">
        <span className="flex items-center gap-1.5"><span className="h-1.5 w-4 rounded-full bg-brand-accent" />Close</span>
        {activeOverlay === 'BB' && (
          <>
            <span className="flex items-center gap-1.5"><span className="h-px w-4 border-t border-dashed border-indigo-400" />Bollinger band</span>
            <span className="flex items-center gap-1.5"><span className="h-px w-4 bg-brand-muted" />Basis</span>
          </>
        )}
        {activeOverlay === 'EMA' && (
          <>
            <span className="flex items-center gap-1.5"><span className="h-px w-4 bg-brand-positive" />EMA 20</span>
            <span className="flex items-center gap-1.5"><span className="h-px w-4 bg-brand-annotation" />EMA 50</span>
          </>
        )}
        {activeOverlay === 'RSI' && <span className="flex items-center gap-1.5"><span className="h-px w-4 bg-purple-400" />RSI 14 · 30/70</span>}
      </div>

      <div className="h-[290px] w-full px-2 py-5 sm:px-4">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={formattedData} margin={{ top: 6, right: 12, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="algostakesPrice" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#6E8CFF" stopOpacity={0.26} />
                <stop offset="100%" stopColor="#6E8CFF" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#1E2B3A" strokeDasharray="2 5" vertical={false} />
            <XAxis
              dataKey="displayTime"
              stroke="#6E8298"
              tick={{ fontSize: 10, fontFamily: 'ui-monospace, monospace' }}
              tickLine={false}
              axisLine={false}
              minTickGap={48}
              dy={8}
            />
            <YAxis
              domain={['auto', 'auto']}
              stroke="#6E8298"
              tick={{ fontSize: 10, fontFamily: 'ui-monospace, monospace' }}
              tickLine={false}
              axisLine={false}
              width={72}
              tickFormatter={(value: number) => `$${value.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
              orientation="right"
            />
            <Tooltip content={<ChartTooltip />} cursor={{ stroke: '#4C6077', strokeDasharray: '3 3' }} />
            {first !== undefined && <ReferenceLine y={first} stroke="#4C6077" strokeDasharray="3 5" />}

            <Area
              type="monotone"
              dataKey="close"
              name="Close"
              stroke="#6E8CFF"
              strokeWidth={2}
              fill="url(#algostakesPrice)"
              isAnimationActive={false}
              activeDot={{ r: 3, fill: '#6E8CFF', stroke: '#070B12', strokeWidth: 2 }}
            />

            {activeOverlay === 'BB' && (
              <>
                <Line type="monotone" dataKey="bb_upper" name="BB upper" stroke="#A08CFF" strokeWidth={1} strokeDasharray="4 4" dot={false} isAnimationActive={false} connectNulls />
                <Line type="monotone" dataKey="bb_middle" name="BB basis" stroke="#8FA1B5" strokeWidth={1} dot={false} isAnimationActive={false} connectNulls />
                <Line type="monotone" dataKey="bb_lower" name="BB lower" stroke="#A08CFF" strokeWidth={1} strokeDasharray="4 4" dot={false} isAnimationActive={false} connectNulls />
              </>
            )}
            {activeOverlay === 'EMA' && (
              <>
                <Line type="monotone" dataKey="ema_20" name="EMA 20" stroke="#2FD39B" strokeWidth={1.4} dot={false} isAnimationActive={false} connectNulls />
                <Line type="monotone" dataKey="ema_50" name="EMA 50" stroke="#F2B65A" strokeWidth={1.4} dot={false} isAnimationActive={false} connectNulls />
              </>
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {activeOverlay === 'RSI' && (
        <div className="border-t border-brand-line px-5 py-4">
          <div className="mb-2 flex items-center justify-between text-[11px] text-brand-muted">
            <span>RSI (14) momentum · 30 / 70 thresholds</span>
            <span className="num text-purple-300">Latest {visibleBars[visibleBars.length - 1]?.rsi_14?.toFixed(1) ?? 'N/A'}</span>
          </div>
          <div className="h-24 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={formattedData} margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#1E2B3A" strokeDasharray="2 5" vertical={false} />
                <XAxis dataKey="displayTime" stroke="#6E8298" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={48} />
                <YAxis domain={[0, 100]} ticks={[30, 50, 70]} stroke="#6E8298" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} width={30} />
                <Tooltip content={<ChartTooltip />} cursor={{ stroke: '#4C6077', strokeDasharray: '3 3' }} />
                <ReferenceLine y={70} stroke="#FF6B72" strokeDasharray="3 4" />
                <ReferenceLine y={30} stroke="#2FD39B" strokeDasharray="3 4" />
                <Line type="monotone" dataKey="rsi_14" name="RSI 14" stroke="#A08CFF" strokeWidth={1.5} dot={false} isAnimationActive={false} connectNulls />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </section>
  )
}
