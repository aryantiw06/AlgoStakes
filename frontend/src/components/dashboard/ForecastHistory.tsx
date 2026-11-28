import { TrendingUp, TrendingDown, Minus, ShieldCheck } from 'lucide-react'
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
      return { label: 'Confirmed', className: 'text-emerald-400' }
    case 'PENDING':
      return { label: 'Pending confirmation', className: 'text-amber-400' }
    case 'PENDING_CONFIG':
      return { label: 'Hash only · chain not configured', className: 'text-amber-400', title: reason ?? undefined }
    case 'FAILED':
      return { label: 'Anchor failed', className: 'text-red-400', title: reason ?? 'On-chain anchoring failed' }
    default:
      return { label: 'Hash computed', className: 'text-gray-400' }
  }
}

export function ForecastHistory({ history, onSelectForecast }: ForecastHistoryProps) {
  if (history.length === 0) return null

  return (
    <div className="bg-[#111827] border border-gray-800 rounded-2xl p-6 shadow-xl space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-white tracking-tight">Audit Trail & History</h3>
          <p className="text-xs text-gray-400">
            Immutable chronological record of generated multi-agent forecasts
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs text-gray-300">
          <thead className="bg-gray-900/80 text-gray-400 uppercase tracking-wider font-mono border-b border-gray-800">
            <tr>
              <th className="py-3 px-4">Created</th>
              <th className="py-3 px-4">Asset</th>
              <th className="py-3 px-4">Direction</th>
              <th className="py-3 px-4">Baseline</th>
              <th className="py-3 px-4">Predicted Target</th>
              <th className="py-3 px-4">Confidence</th>
              <th className="py-3 px-4">On-Chain Audit</th>
              <th className="py-3 px-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800/60 font-sans">
            {history.map((f) => {
              const isBull = f.direction.includes('BULLISH')
              const isBear = f.direction.includes('BEARISH')
              const audit = auditStatus(f)

              return (
                <tr key={f.forecast_id} className="hover:bg-gray-800/30 transition">
                  <td className="py-3 px-4 font-mono text-gray-400">
                    {new Date(f.created_at).toLocaleDateString([], {
                      month: 'short',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </td>
                  <td className="py-3 px-4 font-semibold text-white uppercase">
                    {f.symbol}
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded-md font-semibold text-[11px] ${
                        isBull
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                          : isBear
                          ? 'bg-red-500/10 text-red-400 border border-red-500/20'
                          : 'bg-gray-800 text-gray-400 border border-gray-700'
                      }`}
                    >
                      {isBull ? <TrendingUp className="w-3 h-3" /> : isBear ? <TrendingDown className="w-3 h-3" /> : <Minus className="w-3 h-3" />}
                      <span>{f.direction.replace('_', ' ')}</span>
                    </span>
                  </td>
                  <td className="py-3 px-4 font-mono text-gray-300">
                    ${f.baseline_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                  </td>
                  <td className="py-3 px-4 font-mono font-bold text-white">
                    ${f.predicted_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    <span className="text-[10px] text-gray-400 ml-1">
                      {f.direction === 'NEUTRAL' && f.expected_move_pct > 0
                        ? `(±${f.expected_move_pct}%)`
                        : `(${f.predicted_delta_pct > 0 ? '+' : ''}${f.predicted_delta_pct}%)`}
                    </span>
                  </td>
                  <td className="py-3 px-4 font-mono font-semibold text-blue-400">
                    {(f.confidence_score * 100).toFixed(0)}%
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`inline-flex items-center space-x-1 text-[11px] font-mono ${audit.className}`}
                      title={audit.title}
                    >
                      <ShieldCheck className="w-3.5 h-3.5" />
                      <span>{audit.label}</span>
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => onSelectForecast(f)}
                      className="px-2.5 py-1 rounded-lg bg-gray-800 hover:bg-gray-700 text-white font-medium text-[11px] transition"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
