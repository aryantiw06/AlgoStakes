import { ArrowUpRight, ArrowDownRight, Minus } from 'lucide-react'
import { Asset } from '../../types/market'

interface MarketWatchlistProps {
  assets: Asset[]
  selectedAssetId: string
  onSelect: (assetId: string) => void
}

function formatPrice(value?: number | null) {
  if (value === null || value === undefined) return '—'
  return `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })}`
}

export function MarketWatchlist({ assets, selectedAssetId, onSelect }: MarketWatchlistProps) {
  return (
    <section id="markets" className="panel scroll-mt-24">
      <div className="panel-head">
        <div>
          <h2 className="text-sm font-semibold text-brand-chalk">Market overview</h2>
          <p className="mt-1 text-xs text-brand-muted">Spot prices from the active market feed</p>
        </div>
        <span className="chip border-brand-line bg-brand-canvas text-brand-muted">
          <span className="h-1.5 w-1.5 rounded-full bg-brand-positive" aria-hidden="true" />
          LIVE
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
            const change = asset.change_24h_pct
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
                    <span className="num block text-[13px] font-semibold text-brand-chalk">{formatPrice(asset.current_price)}</span>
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
