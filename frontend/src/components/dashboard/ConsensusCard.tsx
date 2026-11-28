import { TrendingUp, TrendingDown, Minus, ShieldCheck, ExternalLink } from 'lucide-react'
import { Forecast } from '../../types/forecast'

interface ConsensusCardProps {
  forecast: Forecast
  onOpenVerification: () => void
}

export function ConsensusCard({ forecast, onOpenVerification }: ConsensusCardProps) {
  const isBull = forecast.direction.includes('BULLISH')
  const isBear = forecast.direction.includes('BEARISH')

  return (
    <div className="bg-[#111827] border border-gray-800 rounded-2xl p-6 shadow-xl space-y-6">
      {/* Header: Direction Badge + Confidence Score */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-gray-800/80 gap-4">
        <div className="flex items-center space-x-3">
          <div
            className={`w-12 h-12 rounded-xl flex items-center justify-center ${
              isBull
                ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                : isBear
                ? 'bg-red-500/10 text-red-400 border border-red-500/20'
                : 'bg-gray-800 text-gray-300'
            }`}
          >
            {isBull ? (
              <TrendingUp className="w-6 h-6" />
            ) : isBear ? (
              <TrendingDown className="w-6 h-6" />
            ) : (
              <Minus className="w-6 h-6" />
            )}
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-xl font-extrabold text-white">
                {forecast.direction.replace('_', ' ')}
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20 font-mono">
                {forecast.horizon_hours}H HORIZON
              </span>
            </div>
            <p className="text-xs text-gray-400 mt-0.5">
              Target Time: {new Date(forecast.target_timestamp).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
            </p>
          </div>
        </div>

        {/* Verification Link Button */}
        <button
          onClick={onOpenVerification}
          className="inline-flex items-center space-x-2 px-3.5 py-2 rounded-xl bg-purple-500/10 hover:bg-purple-500/20 text-purple-300 border border-purple-500/30 text-xs font-semibold transition self-start sm:self-auto shadow-sm"
        >
          <ShieldCheck className="w-4 h-4 text-purple-400" />
          <span>Verify on Algorand</span>
          <ExternalLink className="w-3 h-3 text-purple-400 ml-1" />
        </button>
      </div>

      {/* Target Price & Calibrated Confidence Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-gray-900/80 p-4 rounded-xl border border-gray-800">
          <div className="text-xs text-gray-400 font-medium">Predicted Price Target</div>
          <div className="text-2xl font-black text-white mt-1">
            ${forecast.predicted_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <div
            className={`text-xs font-semibold mt-1 ${
              forecast.direction === 'NEUTRAL'
                ? 'text-gray-400'
                : forecast.predicted_delta_pct >= 0
                ? 'text-emerald-400'
                : 'text-red-400'
            }`}
          >
            {forecast.direction === 'NEUTRAL' && forecast.expected_move_pct > 0
              ? `±${forecast.expected_move_pct.toFixed(2)}% expected range (no directional bias)`
              : `${forecast.predicted_delta_pct >= 0 ? '+' : ''}${forecast.predicted_delta_pct.toFixed(2)}% vs baseline`}
          </div>
        </div>

        <div className="bg-gray-900/80 p-4 rounded-xl border border-gray-800">
          <div className="text-xs text-gray-400 font-medium">Calibrated Confidence</div>
          <div className="text-2xl font-black text-blue-400 mt-1">
            {(forecast.confidence_score * 100).toFixed(0)}%
          </div>
          <div className="text-xs text-gray-500 mt-1">Damped by Disagreement & Risk</div>
        </div>

        <div className="bg-gray-900/80 p-4 rounded-xl border border-gray-800">
          <div className="text-xs text-gray-400 font-medium">Disagreement Index</div>
          <div className="text-2xl font-black text-amber-400 mt-1">
            {forecast.agent_disagreement_index.toFixed(2)}
          </div>
          <div className="text-xs text-gray-500 mt-1">Specialist Stance Variance</div>
        </div>
      </div>

      {/* 3-Class Probability Bar */}
      <div>
        <div className="flex justify-between text-xs text-gray-400 font-semibold mb-2">
          <span>Three-Class Probability Ensemble</span>
          <span className="font-mono text-gray-500">ML (40%) + 4 Specialists (60%)</span>
        </div>
        <div className="w-full h-4 bg-gray-900 rounded-full overflow-hidden flex shadow-inner">
          <div
            style={{ width: `${forecast.probabilities.bullish * 100}%` }}
            className="bg-emerald-500 h-full transition-all duration-500"
            title={`Bullish: ${(forecast.probabilities.bullish * 100).toFixed(1)}%`}
          />
          <div
            style={{ width: `${forecast.probabilities.neutral * 100}%` }}
            className="bg-gray-600 h-full transition-all duration-500"
            title={`Neutral: ${(forecast.probabilities.neutral * 100).toFixed(1)}%`}
          />
          <div
            style={{ width: `${forecast.probabilities.bearish * 100}%` }}
            className="bg-red-500 h-full transition-all duration-500"
            title={`Bearish: ${(forecast.probabilities.bearish * 100).toFixed(1)}%`}
          />
        </div>
        <div className="flex justify-between text-xs font-mono mt-2 text-gray-400">
          <span className="text-emerald-400 font-semibold">
            Bullish: {(forecast.probabilities.bullish * 100).toFixed(1)}%
          </span>
          <span className="text-gray-300">
            Neutral: {(forecast.probabilities.neutral * 100).toFixed(1)}%
          </span>
          <span className="text-red-400 font-semibold">
            Bearish: {(forecast.probabilities.bearish * 100).toFixed(1)}%
          </span>
        </div>
      </div>

      {/* Summary Thesis */}
      <div className="p-4 bg-blue-950/20 border border-blue-900/40 rounded-xl">
        <div className="text-xs font-bold uppercase tracking-wider text-blue-400 mb-1">
          Consensus Synthesis Thesis
        </div>
        <p className="text-sm text-gray-200 leading-relaxed font-sans">{forecast.summary_thesis}</p>
      </div>
    </div>
  )
}
