import { TrendingUp, TrendingDown, Minus, ShieldCheck, History } from 'lucide-react'
import { Forecast } from '../../types/forecast'

interface ForecastHistoryProps {
  history: Forecast[]
  onSelectForecast: (f: Forecast) => void
}

function auditStatus(forecast: Forecast): { label: string; className: string; title?: string } {
  const status = forecast.blockchain?.status
  const reason = forecast.blockchain?.failure_reason
  switch (status) {
    case 'CONFIRMED':
      return { label: 'Confirmed', className: 'text-brand-positive' }
    case 'PENDING':
      return { label: 'Pending', className: 'text-brand-annotation' }
    case 'PENDING_CONFIG':
      return { label: 'Hash only', className: 'text-brand-annotation', title: reason ?? undefined }
    case 'FAILED':
      return { label: 'Anchor failed', className: 'text-brand-negative', title: reason ?? 'On-chain anchoring failed' }
    default:
      return { label: 'Hash computed', className: 'text-brand-muted' }
  }
}

export function ForecastHistory({ history, onSelectForecast }: ForecastHistoryProps) {
  return (
    <section id="audit" className="panel scroll-mt-24">
      <div className="panel-head">
        <div>
          <h2 className="text-sm font-semibold text-brand-chalk">Forecast audit trail</h2>
          <p className="mt-1 text-xs text-brand-muted">Chronological record for the selected asset</p>
        </div>
        <span className="num chip border-brand-line bg-brand-canvas text-brand-muted">{history.length} RECORDS</span>
      </div>

      {history.length === 0 ? (
        <div className="flex flex-col items-center gap-2 px-5 py-12 text-center">
          <History className="h-5 w-5 text-brand-muted" strokeWidth={1.6} />
          <p className="text-xs text-brand-chalk">No forecasts recorded for this asset yet.</p>
          <p className="max-w-sm text-xs text-brand-muted">Run the pipeline to create a forecast and its verifiable on-chain commitment.</p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[880px] border-collapse text-left text-[11px]">
            <thead className="bg-brand-canvas text-brand-muted">
              <tr className="border-b border-brand-line">
                {['Created', 'Asset', 'Direction', 'Baseline', 'Target', 'Confidence', 'Audit', ''].map((heading, index) => (
                  <th key={heading || index} className={`data-label whitespace-nowrap px-4 py-3 ${index === 7 ? 'text-right' : ''}`}>
                    {heading || 'Action'}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-brand-line/70">
              {history.map((forecast) => {
                const isBull = forecast.direction.includes('BULLISH')
                const isBear = forecast.direction.includes('BEARISH')
                const audit = auditStatus(forecast)
                return (
                  <tr key={forecast.forecast_id} className="transition-colors duration-150 hover:bg-brand-raised/40">
                    <td className="num whitespace-nowrap px-4 py-3 text-brand-muted">
                      {new Date(forecast.created_at).toLocaleDateString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    </td>
                    <td className="num whitespace-nowrap px-4 py-3 font-semibold uppercase text-brand-chalk">{forecast.symbol}</td>
                    <td className="px-4 py-3">
                      <span className={`chip whitespace-nowrap ${isBull ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive' : isBear ? 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative' : 'border-brand-lineStrong bg-brand-raised text-brand-chalk'}`}>
                        {isBull ? <TrendingUp className="h-3 w-3" /> : isBear ? <TrendingDown className="h-3 w-3" /> : <Minus className="h-3 w-3" />}
                        {forecast.direction.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="num whitespace-nowrap px-4 py-3 text-brand-muted">
                      ${forecast.baseline_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="num whitespace-nowrap px-4 py-3 font-semibold text-brand-chalk">
                      ${forecast.predicted_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      <span className="ml-1.5 text-[11px] font-normal text-brand-muted">
                        {forecast.direction === 'NEUTRAL' && forecast.expected_move_pct > 0
                          ? `(±${forecast.expected_move_pct}%)`
                          : `(${forecast.predicted_delta_pct > 0 ? '+' : ''}${forecast.predicted_delta_pct}%)`}
                      </span>
                    </td>
                    <td className="num whitespace-nowrap px-4 py-3 font-semibold text-brand-accent">{(forecast.confidence_score * 100).toFixed(0)}%</td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span className={`inline-flex items-center gap-1.5 ${audit.className}`} title={audit.title}>
                        <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.8} />
                        {audit.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button type="button" onClick={() => onSelectForecast(forecast)} className="btn-quiet !px-2.5 !py-1">
                        Inspect
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
