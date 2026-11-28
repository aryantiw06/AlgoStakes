import { TrendingUp, TrendingDown, Minus, ShieldCheck, ArrowRight, ExternalLink } from 'lucide-react'
import { Forecast } from '../../types/forecast'

interface ConsensusCardProps {
  forecast: Forecast
  onOpenVerification: () => void
}

function Meter({ value, tone }: { value: number; tone: 'accent' | 'annotation' }) {
  const pct = Math.max(0, Math.min(1, value)) * 100
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-brand-canvas">
      <div
        className={`h-full rounded-full ${tone === 'accent' ? 'bg-brand-accent' : 'bg-brand-annotation'}`}
        style={{ width: `${pct}%` }}
      />
    </div>
  )
}

export function ConsensusCard({ forecast, onOpenVerification }: ConsensusCardProps) {
  const isBull = forecast.direction.includes('BULLISH')
  const isBear = forecast.direction.includes('BEARISH')
  const directionTone = isBull ? 'positive' : isBear ? 'negative' : 'neutral'
  const Icon = isBull ? TrendingUp : isBear ? TrendingDown : Minus

  const directionClass =
    directionTone === 'positive'
      ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive'
      : directionTone === 'negative'
        ? 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative'
        : 'border-brand-lineStrong bg-brand-raised text-brand-chalk'

  return (
    <section className="panel">
      <div className="panel-head">
        <div className="flex min-w-0 items-start gap-3">
          <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border ${directionClass}`}>
            <Icon className="h-[18px] w-[18px]" strokeWidth={2} />
          </div>
          <div className="min-w-0">
            <h2 className="num text-base font-semibold tracking-tight text-brand-chalk">
              {forecast.direction.replace('_', ' ')}
            </h2>
            <p className="mt-1 text-[11px] text-brand-muted">
              {forecast.horizon_hours}H horizon · target{' '}
              {new Date(forecast.target_timestamp).toLocaleString([], {
                month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
              })}
            </p>
          </div>
        </div>
        <button type="button" onClick={onOpenVerification} className="btn-quiet shrink-0">
          <ShieldCheck className="h-3.5 w-3.5 text-brand-accent" />
          Verify on Algorand
          <ExternalLink className="h-3 w-3 text-brand-muted" />
        </button>
      </div>

      <div className="grid gap-6 p-5 lg:grid-cols-[1.15fr_1fr]">
        <div>
          <div className="data-label">Baseline → predicted target</div>
          <div className="mt-3 flex flex-wrap items-end gap-x-5 gap-y-3">
            <div>
              <div className="text-[11px] text-brand-muted">Spot at forecast</div>
              <div className="num mt-1 text-lg text-brand-muted">
                ${forecast.baseline_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
              </div>
            </div>
            <ArrowRight className="mb-2 h-4 w-4 shrink-0 text-brand-lineStrong" aria-hidden="true" />
            <div>
              <div className="text-[11px] text-brand-muted">Predicted price</div>
              <div className="num mt-0.5 text-[28px] font-semibold leading-none text-brand-chalk">
                ${forecast.predicted_price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
              </div>
            </div>
          </div>
          <div
            className={`num mt-4 text-xs font-semibold ${
              forecast.direction === 'NEUTRAL'
                ? 'text-brand-muted'
                : forecast.predicted_delta_pct >= 0
                  ? 'text-brand-positive'
                  : 'text-brand-negative'
            }`}
          >
            {forecast.direction === 'NEUTRAL' && forecast.expected_move_pct > 0
              ? `±${forecast.expected_move_pct.toFixed(2)}% expected range · no directional bias`
              : `${forecast.predicted_delta_pct >= 0 ? '+' : ''}${forecast.predicted_delta_pct.toFixed(2)}% vs baseline`}
          </div>

          <div className="mt-5 rounded-lg border border-brand-line bg-brand-canvas p-4">
            <div className="flex items-baseline justify-between gap-3">
              <span className="text-xs font-semibold text-brand-chalk">Consensus synthesis</span>
              <span className="data-label">MODEL · {forecast.model_version}</span>
            </div>
            <p className="mt-2 text-[13px] leading-relaxed text-brand-chalk/80">{forecast.summary_thesis}</p>
          </div>
        </div>

        <div className="space-y-5">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="data-label">Calibrated confidence</div>
              <div className="num mt-1.5 text-xl font-semibold text-brand-accent">{(forecast.confidence_score * 100).toFixed(0)}%</div>
              <div className="mt-2"><Meter value={forecast.confidence_score} tone="accent" /></div>
            </div>
            <div>
              <div className="data-label">Disagreement index</div>
              <div className="num mt-1.5 text-xl font-semibold text-brand-annotation">{forecast.agent_disagreement_index.toFixed(2)}</div>
              <div className="mt-2"><Meter value={forecast.agent_disagreement_index} tone="annotation" /></div>
            </div>
          </div>

          <div>
            <div className="flex items-baseline justify-between gap-3">
              <span className="data-label">Three-class ensemble</span>
              <span className="num text-[11px] text-brand-muted">ML 40% · AGENTS 60%</span>
            </div>
            <div className="mt-2 flex h-2.5 w-full overflow-hidden rounded-full bg-brand-canvas">
              <div className="bg-brand-positive transition-all duration-500" style={{ width: `${forecast.probabilities.bullish * 100}%` }} title={`Bullish ${(forecast.probabilities.bullish * 100).toFixed(1)}%`} />
              <div className="bg-brand-lineStrong transition-all duration-500" style={{ width: `${forecast.probabilities.neutral * 100}%` }} title={`Neutral ${(forecast.probabilities.neutral * 100).toFixed(1)}%`} />
              <div className="bg-brand-negative transition-all duration-500" style={{ width: `${forecast.probabilities.bearish * 100}%` }} title={`Bearish ${(forecast.probabilities.bearish * 100).toFixed(1)}%`} />
            </div>
            <div className="num mt-2 grid grid-cols-3 gap-2 text-[11px]">
              <span className="text-brand-positive">Bull {(forecast.probabilities.bullish * 100).toFixed(1)}%</span>
              <span className="text-center text-brand-muted">Neutral {(forecast.probabilities.neutral * 100).toFixed(1)}%</span>
              <span className="text-right text-brand-negative">Bear {(forecast.probabilities.bearish * 100).toFixed(1)}%</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
