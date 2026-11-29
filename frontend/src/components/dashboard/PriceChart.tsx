import { useEffect, useState } from 'react'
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
  Customized,
} from 'recharts'
import { Sparkles, RefreshCw, ArrowUpRight, ArrowDownRight } from 'lucide-react'
import { MarketBar } from '../../types/market'
import { LiveQuote, liveFlashClass } from '../../hooks/useLiveMarketStream'

type Overlay = 'NONE' | 'BB' | 'EMA' | 'RSI'
type Range = '24H' | '7D' | '14D'
type ChartMode = 'LINE' | 'CANDLES'

interface PriceChartProps {
  bars: MarketBar[]
  symbol: string
  currentPrice: number
  change24h: number
  onRunForecast?: () => void
  generating?: boolean
  liveQuote?: LiveQuote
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

const CHART_MODES: { id: ChartMode; label: string }[] = [
  { id: 'LINE', label: 'Line' },
  { id: 'CANDLES', label: 'Candles' },
]

const CHART_MODE_STORAGE_KEY = 'algostakes.chartMode'

function readInitialChartMode(): ChartMode {
  if (typeof window === 'undefined') return 'LINE'

  try {
    const stored = window.localStorage.getItem(CHART_MODE_STORAGE_KEY)?.toUpperCase()
    if (stored === 'LINE' || stored === 'CANDLES') return stored
  } catch {
    // Storage may be unavailable; the default chart mode is still safe.
  }

  return 'LINE'
}

function persistChartMode(mode: ChartMode): void {
  try {
    window.localStorage.setItem(CHART_MODE_STORAGE_KEY, mode)
  } catch {
    // Keep the in-memory chart mode even when persistence is blocked.
  }
}

function TooltipRows({ entries }: { entries: any[] }) {
  if (entries.length === 0) return null
  return (
    <div className="space-y-1">
      {entries.map((entry: any) => (
        <div key={String(entry.dataKey ?? entry.name)} className="flex items-center justify-between gap-5 text-[11px]">
          <span className="flex items-center gap-1.5 text-brand-muted">
            <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: entry.color }} />
            {String(entry.name).toUpperCase()}
          </span>
          <span className="num font-semibold text-brand-chalk">
            {entry.dataKey === 'rsi_14'
              ? Number(entry.value).toFixed(1)
              : `$${Number(entry.value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
          </span>
        </div>
      ))}
    </div>
  )
}

function OhlcRow({ label, value }: { label: string; value: unknown }) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null
  return (
    <div className="flex items-center justify-between gap-5 text-[11px]">
      <span className="text-brand-muted">{label}</span>
      <span className="num font-semibold text-brand-chalk">
        ${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}
      </span>
    </div>
  )
}

function ChartTooltip({ active, payload, label, mode = 'LINE' }: any) {
  if (!active || !payload?.length) return null
  const point = payload[0]?.payload ?? {}
  const showOhlc = mode === 'CANDLES' && typeof point.open === 'number'
  const overlayEntries = showOhlc ? payload.filter((entry: any) => entry.dataKey !== 'close') : []

  return (
    <div className="min-w-[184px] rounded-lg border border-brand-lineStrong bg-[#0B121D] px-3 py-2.5 shadow-lift">
      <div className="num mb-2 text-[11px] uppercase tracking-wider text-brand-muted">{label}</div>
      {showOhlc ? (
        <div className="space-y-1">
          <OhlcRow label="Open" value={point.open} />
          <OhlcRow label="High" value={point.high} />
          <OhlcRow label="Low" value={point.low} />
          <OhlcRow label="Close" value={point.close} />
        </div>
      ) : (
        <TooltipRows entries={payload} />
      )}
      {showOhlc && overlayEntries.length > 0 && (
        <div className="mt-2 border-t border-brand-line pt-2">
          <TooltipRows entries={overlayEntries} />
        </div>
      )}
      {point.volume !== undefined && (
        <div className="mt-2 border-t border-brand-line pt-2 text-[11px] text-brand-muted">
          Volume <span className="num ml-1 text-brand-chalk">{Number(point.volume).toLocaleString(undefined, { maximumFractionDigits: 0 })}</span>
        </div>
      )}
    </div>
  )
}

/** Draws OHLC candles on Recharts' existing scales so overlays stay aligned. */
function CandleLayer({ xAxisMap, yAxisMap, offset, data }: any) {
  const xAxis = xAxisMap && Object.values(xAxisMap)[0]
  const yAxis = yAxisMap && Object.values(yAxisMap)[0]
  if (!xAxis?.scale || !yAxis?.scale || !offset || !Array.isArray(data)) return null

  const band =
    typeof xAxis.scale.bandwidth === 'function' && xAxis.scale.bandwidth() > 0
      ? xAxis.scale.bandwidth()
      : typeof xAxis.scale.step === 'function'
        ? xAxis.scale.step()
        : offset.width / Math.max(data.length, 1)
  const bodyWidth = Math.max(2, Math.min(14, band * 0.58))

  return (
    <g>
      {data.map((bar: any, index: number) => {
        const center = Number(xAxis.scale(bar.displayTime))
        const highY = Number(yAxis.scale(bar.high))
        const lowY = Number(yAxis.scale(bar.low))
        const openY = Number(yAxis.scale(bar.open))
        const closeY = Number(yAxis.scale(bar.close))
        if (![center, highY, lowY, openY, closeY].every(Number.isFinite)) return null

        const bullish = bar.close >= bar.open
        const color = bullish ? '#2FD39B' : '#FF6B72'
        const bodyTop = Math.min(openY, closeY)
        const bodyHeight = Math.max(Math.abs(closeY - openY), 1.25)

        return (
          <g key={`${bar.timestamp ?? bar.displayTime}-${index}`}>
            <line
              x1={center}
              x2={center}
              y1={highY}
              y2={lowY}
              stroke={color}
              strokeWidth={1}
              shapeRendering="crispEdges"
            />
            <rect
              x={center - bodyWidth / 2}
              y={bodyTop}
              width={bodyWidth}
              height={bodyHeight}
              fill={color}
              stroke={color}
              strokeWidth={1}
              shapeRendering="crispEdges"
            />
          </g>
        )
      })}
    </g>
  )
}

export function PriceChart({ bars, symbol, currentPrice, change24h, onRunForecast, generating = false, liveQuote }: PriceChartProps) {
  const [activeOverlay, setActiveOverlay] = useState<Overlay>('BB')
  const [range, setRange] = useState<Range>('14D')
  const [chartMode, setChartMode] = useState<ChartMode>(readInitialChartMode)

  useEffect(() => {
    persistChartMode(chartMode)
  }, [chartMode])

  const visibleBars = (() => {
    if (bars.length === 0) return []
    const hours = RANGES.find((r) => r.id === range)?.hours ?? 24 * 14
    const latest = new Date(bars[bars.length - 1].timestamp).getTime()
    const cutoff = latest - hours * 3_600_000
    const filtered = bars.filter((bar) => new Date(bar.timestamp).getTime() >= cutoff)
    return filtered.length > 1 ? filtered : bars.slice(-24)
  })()

  // The rightmost bar carries the live stream close. Mini-ticker OHLC is a
  // rolling 24h range, so it only replaces the bar when that bar is itself a
  // session/daily candle; otherwise the current bar's open is preserved and
  // its wick extends to the live close.
  const chartBars = (() => {
    if (visibleBars.length === 0 || !liveQuote || !Number.isFinite(liveQuote.close)) return visibleBars

    const updated = [...visibleBars]
    const index = updated.length - 1
    const current = updated[index]
    const previous = updated[index - 1]
    const spanMs = previous
      ? new Date(current.timestamp).getTime() - new Date(previous.timestamp).getTime()
      : 0
    const sessionCandle = spanMs >= 12 * 3_600_000
    const close = liveQuote.close

    updated[index] = sessionCandle
      ? {
          ...current,
          open: Number.isFinite(liveQuote.open) ? liveQuote.open : current.open,
          high: Number.isFinite(liveQuote.high) ? liveQuote.high : Math.max(current.high, close),
          low: Number.isFinite(liveQuote.low) ? liveQuote.low : Math.min(current.low, close),
          close,
        }
      : {
          ...current,
          high: Math.max(current.high, close),
          low: Math.min(current.low, close),
          close,
        }

    return updated
  })()

  const formattedData = chartBars.map((bar) => ({
    ...bar,
    displayTime: new Date(bar.timestamp).toLocaleDateString([], {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
    }),
  }))

  const displayPrice = liveQuote && Number.isFinite(liveQuote.close) ? liveQuote.close : currentPrice
  const displayChange = liveQuote?.change24hPct ?? change24h
  const isPositive = displayChange >= 0
  const first = chartBars[0]?.close
  const last = chartBars[chartBars.length - 1]?.close
  const rangeChange = first && last ? ((last - first) / first) * 100 : null

  // Legacy payloads used a truncated `ETHE` symbol for Ethereum.
  const displaySymbol = symbol === 'ETHE' ? 'ETH' : symbol

  // Include wick and overlay extremes so candles and indicators share one
  // price axis without clipping at the top or bottom of the plot.
  const priceDomain = (() => {
    const values: number[] = []
    chartBars.forEach((bar) => {
      values.push(bar.low, bar.high, bar.close)
      if (activeOverlay === 'BB') {
        if (bar.bb_upper != null) values.push(bar.bb_upper)
        if (bar.bb_middle != null) values.push(bar.bb_middle)
        if (bar.bb_lower != null) values.push(bar.bb_lower)
      }
      if (activeOverlay === 'EMA') {
        if (bar.ema_20 != null) values.push(bar.ema_20)
        if (bar.ema_50 != null) values.push(bar.ema_50)
      }
    })
    const finite = values.filter((value) => Number.isFinite(value))
    if (finite.length === 0) return ['auto', 'auto'] as [string, string]
    const min = Math.min(...finite)
    const max = Math.max(...finite)
    const pad = Math.max((max - min) * 0.08, max * 0.002)
    return [Math.max(0, min - pad), max + pad] as [number, number]
  })()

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
      <div className="flex flex-col gap-4 border-b border-brand-line px-5 py-5">
        {/* Row 1 — identity + chart controls. */}
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="num text-lg font-semibold tracking-tight text-brand-chalk">{displaySymbol}/USD</span>
            <span className={`chip ${isPositive ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive' : 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative'}`}>
              {isPositive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
              <span className="num">{isPositive ? '+' : ''}{displayChange.toFixed(2)}%</span>
            </span>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <div className="segmented" role="group" aria-label="Chart style">
              {CHART_MODES.map((mode) => (
                <button
                  key={mode.id}
                  type="button"
                  onClick={() => setChartMode(mode.id)}
                  aria-pressed={chartMode === mode.id}
                  className={`segment ${chartMode === mode.id ? 'segment-active' : ''}`}
                >
                  {mode.label}
                </button>
              ))}
            </div>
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
          </div>
        </div>

        {/* Row 2 — price readout + primary action. */}
        <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="data-label shrink-0">24H</span>
              <span
                key={`hero-price-${liveQuote?.sequence ?? 0}`}
                className={`num shrink-0 text-[34px] font-semibold leading-none text-brand-chalk ${liveFlashClass(liveQuote?.direction)}`}
              >
                ${displayPrice.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })}
              </span>
              <span className="chip shrink-0 border-brand-positive/25 bg-brand-positive/10 text-brand-positive">
                <span className="h-1.5 w-1.5 rounded-full bg-brand-positive" aria-hidden="true" />
                LIVE SPOT
              </span>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-brand-muted">
              <span>{range} window</span>
              {rangeChange !== null && (
                <span className={`num ${rangeChange >= 0 ? 'text-brand-positive' : 'text-brand-negative'}`}>
                  {rangeChange >= 0 ? '+' : ''}{rangeChange.toFixed(2)}% over {chartBars.length} bars
                </span>
              )}
            </div>
          </div>

          {onRunForecast && (
            <div className="ml-auto shrink-0">
              <button id="generate-forecast-btn" type="button" onClick={onRunForecast} disabled={generating} className="btn-primary">
                {generating ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {generating ? 'Running' : 'Run forecast'}
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 border-b border-brand-line/70 bg-[#0B121D] px-5 py-2.5 text-[11px] text-brand-muted">
        {chartMode === 'LINE' ? (
          <span className="flex items-center gap-1.5"><span className="h-1.5 w-4 rounded-full bg-brand-accent" />Close</span>
        ) : (
          <>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-1.5 bg-brand-positive" />Bullish</span>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-1.5 bg-brand-negative" />Bearish</span>
          </>
        )}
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
              domain={priceDomain}
              stroke="#6E8298"
              tick={{ fontSize: 10, fontFamily: 'ui-monospace, monospace' }}
              tickLine={false}
              axisLine={false}
              width={72}
              tickFormatter={(value: number) => `$${value.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
              orientation="right"
            />
            <Tooltip
              content={<ChartTooltip mode={chartMode} />}
              cursor={{ stroke: '#4C6077', strokeDasharray: '3 3' }}
            />
            {first !== undefined && <ReferenceLine y={first} stroke="#4C6077" strokeDasharray="3 5" />}

            {chartMode === 'LINE' ? (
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
            ) : (
              <>
                <Customized component={CandleLayer} />
                {/* Keeps close in the tooltip payload without drawing a second line. */}
                <Line
                  type="monotone"
                  dataKey="close"
                  name="Close"
                  stroke="transparent"
                  strokeWidth={0}
                  dot={false}
                  activeDot={false}
                  isAnimationActive={false}
                />
              </>
            )}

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
