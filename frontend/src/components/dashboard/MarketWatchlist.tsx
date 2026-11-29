import { ArrowUpRight, ArrowDownRight, Minus } from 'lucide-react'
import { Asset } from '../../types/market'
import { liveFlashClass, LiveQuote, LiveStreamStatus } from '../../hooks/useLiveMarketStream'

interface MarketWatchlistProps {
  assets: Asset[]
  selectedAssetId: string
  onSelect: (assetId: string) => void
  compact?: boolean
  liveQuotes?: Record<string, LiveQuote>
  streamStatus?: LiveStreamStatus
}

function streamLabel(status?: LiveStreamStatus) {
  if (status === 'live') return 'LIVE'
  if (status === 'polling') return 'POLLING'
  return 'CONNECTING'
}

function streamDotClass(status?: LiveStreamStatus) {
  if (status === 'live') return 'bg-brand-positive'
  if (status === 'polling') return 'bg-brand-annotation'
  return 'bg-brand-muted'
}

function formatPrice(value?: number | null) {
  if (value === null || value === undefined) return '—'
  return `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })}`
}

export function MarketWatchlist({ assets, selectedAssetId, onSelect, compact = false, liveQuotes, streamStatus }: MarketWatchlistProps) {
  if (compact) {
    return (
      <section id="markets" className="panel scroll-mt-24">
        <div className="panel-head px-4 py-2">
          <div>
            <h2 className="text-[13px] font-semibold text-brand-chalk">Market overview</h2>
            <p className="mt-0 text-[10px] text-brand-muted">Spot prices from the active market feed</p>
          </div>
          <span className="chip border-brand-line bg-brand-canvas text-brand-muted">
            <span className={`h-1.5 w-1.5 rounded-full ${streamDotClass(streamStatus)}`} aria-hidden="true" />
            {streamLabel(streamStatus)}
          </span>
        </div>

        {assets.length === 0 ? (
          <div className="grid grid-cols-2 gap-2 p-4 sm:grid-cols-4">
            <div className="skeleton h-14 w-full" />
            <div className="skeleton h-14 w-full" />
            <div className="skeleton h-14 w-full" />
            <div className="skeleton h-14 w-full" />
          </div>
        ) : (
          <ul className="grid grid-cols-2 divide-x divide-y divide-brand-line/70 sm:grid-cols-4">
            {assets.map((asset) => {
              const quote = liveQuotes?.[asset.id]
              const change = quote?.change24hPct ?? asset.change_24h_pct
              const selected = asset.id === selectedAssetId
              const hasChange = change !== null && change !== undefined
              const positive = hasChange && change >= 0
              return (
                <li key={asset.id} className="min-w-0">
                  <button
                    type="button"
                    onClick={() => onSelect(asset.id)}
                    aria-pressed={selected}
                    className={`flex h-full min-w-0 flex-col gap-0 px-3 py-2 text-left transition-colors duration-150 ${
                      selected ? 'bg-brand-raised/70' : 'hover:bg-brand-raised/40'
                    }`}
                  >
                    <span className="flex w-full min-w-0 items-center justify-between gap-2">
                      <span className={`truncate text-[11px] font-semibold ${selected ? 'text-brand-annotation' : 'text-brand-chalk'}`}>
                        {asset.symbol}
                      </span>
                      <span
                        className={`num flex shrink-0 items-center gap-0.5 text-[10px] ${
                          !hasChange ? 'text-brand-muted' : positive ? 'text-brand-positive' : 'text-brand-negative'
                        }`}
                      >
                        {!hasChange ? <Minus className="h-2.5 w-2.5" /> : positive ? <ArrowUpRight className="h-2.5 w-2.5" /> : <ArrowDownRight className="h-2.5 w-2.5" />}
                        {hasChange ? `${positive ? '+' : ''}${change.toFixed(2)}%` : '—'}
                      </span>
                    </span>
                    <span
                      key={`${asset.id}-${quote?.sequence ?? 0}`}
                      className={`num block truncate text-[13px] font-semibold text-brand-chalk ${liveFlashClass(quote?.direction)}`}
                    >
                      {formatPrice(quote?.price ?? asset.current_price)}
                    </span>
                    <span className="block truncate text-[10px] text-brand-muted">{asset.name}</span>
                  </button>
                </li>
              )
            })}
          </ul>
        )}
      </section>
    )
  }

  return (
    <section id="markets" className="panel scroll-mt-24">
      <div className="panel-head">
        <div>
          <h2 className="text-sm font-semibold text-brand-chalk">Market overview</h2>
          <p className="mt-1 text-xs text-brand-muted">Spot prices from the active market feed</p>
        </div>
        <span className="chip border-brand-line bg-brand-canvas text-brand-muted">
          <span className={`h-1.5 w-1.5 rounded-full ${streamDotClass(streamStatus)}`} aria-hidden="true" />
          {streamLabel(streamStatus)}
        </span>
      </div>

      {assets.length === 0 ? (
        <div className="space-y-2 p-5">
          <div className="skeleton h-12 w-full" />
          <div className="skeleton h-12 w-full" />
          <div className="skeleton h-12 w-full" />
        </div>
      ) : (
        <ul className="divide-y divide-brand-line/70">
          {assets.map((asset) => {
            const quote = liveQuotes?.[asset.id]
            const change = quote?.change24hPct ?? asset.change_24h_pct
            const selected = asset.id === selectedAssetId
            const positive = change !== null && change !== undefined && change >= 0
            const hasChange = change !== null && change !== undefined
            return (
              <li key={asset.id}>
                <button
                  type="button"
                  onClick={() => onSelect(asset.id)}
                  aria-pressed={selected}
                  className={`flex w-full items-center gap-3 px-5 py-3 text-left transition-colors duration-150 ${
                    selected ? 'bg-brand-raised/70' : 'hover:bg-brand-raised/40'
                  }`}
                >
                  <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${selected ? 'bg-brand-annotation' : 'bg-transparent'}`} aria-hidden="true" />
                  <span className="min-w-0 flex-1">
                    <span className={`block truncate text-[13px] font-semibold ${selected ? 'text-brand-annotation' : 'text-brand-chalk'}`}>{asset.symbol}</span>
                    <span className="block truncate text-[11px] text-brand-muted">{asset.name}</span>
                  </span>
                  <span className="text-right">
                    <span
                      key={`${asset.id}-${quote?.sequence ?? 0}`}
                      className={`num block text-[13px] font-semibold text-brand-chalk ${liveFlashClass(quote?.direction)}`}
                    >
                      {formatPrice(quote?.price ?? asset.current_price)}
                    </span>
                    <span
                      className={`num flex items-center justify-end gap-1 text-[11px] ${
                        !hasChange ? 'text-brand-muted' : positive ? 'text-brand-positive' : 'text-brand-negative'
                      }`}
                    >
                      {!hasChange ? (
                        <Minus className="h-3 w-3" />
                      ) : positive ? (
                        <ArrowUpRight className="h-3 w-3" />
                      ) : (
                        <ArrowDownRight className="h-3 w-3" />
                      )}
                      {hasChange ? `${positive ? '+' : ''}${change.toFixed(2)}%` : 'no quote'}
                    </span>
                  </span>
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
